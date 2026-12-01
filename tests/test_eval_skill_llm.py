"""Tests for scripts/eval_skill_llm.py (optional LLM skill-selection evaluator)."""

import importlib.util
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "eval_skill_llm.py"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("eval_skill_llm", SCRIPT)
llm_eval = importlib.util.module_from_spec(spec)
spec.loader.exec_module(llm_eval)


def test_parse_model_pick_handles_json_fences_and_fallback():
    valid = {"database", "security", "error-handling"}
    assert (
        llm_eval.parse_model_pick('{"skill": "database", "reason": "N+1 query"}', valid)
        == "database"
    )
    assert (
        llm_eval.parse_model_pick(
            '```json\n{"skill": "error-handling", "reason": "wrap"}\n```', valid
        )
        == "error-handling"
    )
    assert llm_eval.parse_model_pick('{"skill": "none"}', valid) == "none"
    assert (
        llm_eval.parse_model_pick("I would pick security for this.", valid)
        == "security"
    )
    assert llm_eval.parse_model_pick("totally unknown", valid) == "unparsed"


def test_score_case_pass_flaky_and_fail():
    case = {"id": "A1", "winner": "feature-workflow", "must_not": "testing"}
    assert (
        llm_eval.score_case(
            case, ["feature-workflow", "feature-workflow", "feature-workflow"]
        )["verdict"]
        == "pass"
    )
    assert (
        llm_eval.score_case(
            case, ["feature-workflow", "feature-workflow", "debugging-polyglot"]
        )["verdict"]
        == "flaky"
    )
    assert (
        llm_eval.score_case(case, ["feature-workflow", "feature-workflow", "testing"])[
            "verdict"
        ]
        == "fail"
    )
    assert (
        llm_eval.score_case(
            case, ["debugging-polyglot", "debugging-polyglot", "debugging-polyglot"]
        )["verdict"]
        == "fail"
    )


def test_load_selected_cases_filters_by_suite_and_id():
    assert len(llm_eval.load_selected_cases("all")) == 61
    assert len(llm_eval.load_selected_cases("activation")) == 46
    assert len(llm_eval.load_selected_cases("collision")) == 15
    subset = llm_eval.load_selected_cases("all", ids=["A1", "C1"])
    assert [c["id"] for c in subset] == ["A1", "C1"]


def test_evaluate_cases_and_render_report():
    skills = {"database": "DB skill", "security": "Sec skill"}
    cases = [
        {
            "id": "A14",
            "prompt": "N+1 query",
            "winner": "database",
            "must_not": "security",
        }
    ]

    def fake_caller(_sys, _usr):
        return json.dumps({"skill": "database", "reason": "db"})

    results = llm_eval.evaluate_cases(cases, skills, fake_caller, trials=3)
    assert results[0]["verdict"] == "pass"
    report = llm_eval.render_markdown_report(
        results, model="test-model", trials=3, run_date="2026-12-01"
    )
    assert "# Run: LLM skill-selection eval (test-model)" in report
    assert "Gate: **GREEN**" in report
    assert "| A14 | `database` | `security` |" in report


def test_main_dry_run_and_missing_key(monkeypatch, capsys):
    assert llm_eval.main(["--dry-run", "--ids", "A1,A2"]) == 0
    out = capsys.readouterr().out
    assert "dry-run OK: 45 skills, 2 cases" in out

    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert llm_eval.main(["--ids", "A1"]) == 2
    assert "missing API key" in capsys.readouterr().err


def test_main_writes_report_with_mocked_api(monkeypatch, tmp_path):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")
    monkeypatch.setattr(
        llm_eval,
        "call_chat_api",
        lambda *_a, **_kw: json.dumps({"skill": "feature-workflow", "reason": "ok"}),
    )
    out = tmp_path / "run.md"
    code = llm_eval.main(["--ids", "A1", "--trials", "2", "--out", str(out)])
    assert code == 0
    text = out.read_text(encoding="utf-8")
    assert "Gate: **GREEN**" in text
    assert "| A1 | `feature-workflow` |" in text
