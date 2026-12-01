"""Optional LLM-based skill-selection evaluator for activation & collision cases.

Runs the prompts in evals/activation-cases.md and evals/collision-cases.md
against an OpenAI-compatible chat completions endpoint (default: Mistral API),
scores each case across N trials (default: 3, per the eval protocol), and
renders a Markdown run report suitable for evals/runs/YYYY-MM-DD-<slug>.md.

Uses the Python standard library only (no extra dependencies). Not wired into
required CI because it requires an API key and network access.

Usage:
  MISTRAL_API_KEY=... python scripts/eval_skill_llm.py --out .vibe/plugins/polyglot-dev/evals/runs/2026-12-01-llm.md
  python scripts/eval_skill_llm.py --dry-run
"""

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

try:
    from eval_skill_matching import EVALS, load_skills, parse_cases
except ImportError:  # pragma: no cover - invoked from repo root
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from eval_skill_matching import EVALS, load_skills, parse_cases

DEFAULT_BASE_URL = "https://api.mistral.ai/v1/chat/completions"
DEFAULT_MODEL = "mistral-small-latest"
DEFAULT_API_KEY_ENV = "MISTRAL_API_KEY"


def build_system_prompt(skills):
    """Build the system prompt listing every available skill and its trigger."""
    catalog = "\n".join(f"- {name}: {desc}" for name, desc in sorted(skills.items()))
    return (
        "You are a skill router for a coding assistant. Given a user request, "
        "pick the SINGLE most relevant skill from the catalog below, or 'none' "
        "if no skill applies.\n"
        'Respond with JSON only: {"skill": "<skill-name-or-none>", "reason": "<one sentence>"}.\n\n'
        f"Catalog:\n{catalog}"
    )


def parse_model_pick(text, valid_skills):
    """Extract the chosen skill name from a model response."""
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        brace = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if brace:
            cleaned = brace.group(0)
    try:
        obj = json.loads(cleaned)
        pick = str(obj.get("skill", "")).strip().strip("`")
        if pick in valid_skills or pick == "none":
            return pick
    except Exception:  # noqa: BLE001
        pass
    for name in sorted(valid_skills, key=len, reverse=True):
        if re.search(rf"\b{re.escape(name)}\b", text):
            return name
    return "unparsed"


def call_chat_api(
    system_prompt,
    user_prompt,
    *,
    base_url,
    model,
    api_key,
    temperature=0.0,
    timeout=60,
):
    """Call an OpenAI-compatible chat completions endpoint via stdlib urllib."""
    payload = json.dumps(
        {
            "model": model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        base_url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        body = json.loads(resp.read().decode("utf-8"))
    return body["choices"][0]["message"]["content"]


def score_case(case, picks):
    """Score a case across trials: pass, flaky, or fail."""
    winner = case["winner"]
    must_not = case.get("must_not", "")
    if must_not == "—":
        must_not = ""
    hits = sum(1 for p in picks if p == winner)
    leaks = sum(1 for p in picks if must_not and p == must_not)
    if hits == len(picks) and leaks == 0:
        verdict = "pass"
    elif hits > 0 and leaks == 0:
        verdict = "flaky"
    else:
        verdict = "fail"
    return {
        "id": case["id"],
        "winner": winner,
        "must_not": must_not or "—",
        "picks": picks,
        "hits": hits,
        "trials": len(picks),
        "verdict": verdict,
    }


def load_selected_cases(suite="all", ids=None):
    """Load activation and/or collision cases, optionally filtered by case ID."""
    cases = []
    if suite in ("all", "activation"):
        cases.extend(parse_cases(EVALS / "activation-cases.md"))
    if suite in ("all", "collision"):
        for case in parse_cases(EVALS / "collision-cases.md"):
            cases.append({**case, "id": f"C{case['id']}"})
    if ids:
        wanted = {i.strip() for i in ids if i.strip()}
        cases = [c for c in cases if c["id"] in wanted]
    return cases


def evaluate_cases(cases, skills, caller, *, trials=3):
    """Run all cases across `trials` using `caller(system_prompt, user_prompt)`."""
    system_prompt = build_system_prompt(skills)
    valid_skills = set(skills)
    results = []
    for case in cases:
        picks = []
        for _ in range(trials):
            raw = caller(system_prompt, case["prompt"])
            picks.append(parse_model_pick(raw, valid_skills))
        results.append(score_case(case, picks))
    return results


def render_markdown_report(results, *, model, trials, run_date=None):
    """Render a markdownlint-clean run report for evals/runs/."""
    date_str = run_date or dt.date.today().isoformat()
    passed = sum(1 for r in results if r["verdict"] == "pass")
    flaky = sum(1 for r in results if r["verdict"] == "flaky")
    failed = sum(1 for r in results if r["verdict"] == "fail")
    gate = "GREEN" if flaky == 0 and failed == 0 else "RED"

    lines = [
        f"# Run: LLM skill-selection eval ({model})",
        "",
        f"Date: {date_str}. Model: `{model}`. Trials per case: {trials}.",
        f"Cases: {len(results)} (pass: {passed}, flaky: {flaky}, fail: {failed}). "
        f"Gate: **{gate}**.",
        "",
        "## Per-case verdicts",
        "",
        "| Case | Expected | Must not | Picks | Verdict |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in results:
        picks_str = ", ".join(f"`{p}`" for p in r["picks"])
        must_not = f"`{r['must_not']}`" if r["must_not"] != "—" else "—"
        lines.append(
            f"| {r['id']} | `{r['winner']}` | {must_not} | {picks_str} | {r['verdict']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--api-key-env", default=DEFAULT_API_KEY_ENV)
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument(
        "--suite", choices=("all", "activation", "collision"), default="all"
    )
    parser.add_argument(
        "--ids", default="", help="Comma-separated case IDs (e.g. A1,A25,C1)"
    )
    parser.add_argument("--out", default="", help="Write Markdown report to this path")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate catalog and case loading without calling the API",
    )
    args = parser.parse_args(argv)

    skills = load_skills()
    id_filter = [x for x in args.ids.split(",") if x.strip()] if args.ids else None
    cases = load_selected_cases(suite=args.suite, ids=id_filter)

    if args.dry_run:
        print(
            f"dry-run OK: {len(skills)} skills, {len(cases)} cases, "
            f"{args.trials} trials/case ({len(cases) * args.trials} calls), "
            f"model={args.model}"
        )
        return 0

    api_key = os.environ.get(args.api_key_env) or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        sys.stderr.write(
            f"missing API key: set {args.api_key_env} (or OPENAI_API_KEY)\n"
        )
        return 2

    def caller(system_prompt, user_prompt):
        return call_chat_api(
            system_prompt,
            user_prompt,
            base_url=args.base_url,
            model=args.model,
            api_key=api_key,
            temperature=args.temperature,
        )

    results = evaluate_cases(cases, skills, caller, trials=args.trials)
    report = render_markdown_report(results, model=args.model, trials=args.trials)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(report, encoding="utf-8")
        print(f"wrote report to {out_path}")
    else:
        print(report)
    return 0 if all(r["verdict"] == "pass" for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
