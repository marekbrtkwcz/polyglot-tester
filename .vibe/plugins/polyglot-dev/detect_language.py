"""Session-start hook: detect project languages and suggest matching skills.

Reads the session_start payload from stdin, scans cwd for language marker
files (go.mod, pyproject.toml, package.json, Cargo.toml, etc.), and returns
additional_context naming the detected stacks with the polyglot-dev skills
that cover them. Runs once per session; output is injected into the model's
context invisibly.

Fail-open: any error or unreadable payload yields exit 0 with no output, so
a broken hook never blocks a session.
"""

import json
import os
import sys

# Marker file -> (language label, suggested polyglot-dev skills)
MARKERS = {
    "go.mod": ("Go", ["golang-core", "golang-ecosystem"]),
    "pyproject.toml": ("Python", ["python-core"]),
    "requirements.txt": ("Python", ["python-core"]),
    "package.json": (
        "JavaScript/TypeScript",
        ["typescript-core", "typescript-toolchain"],
    ),
    "Cargo.toml": ("Rust", []),
    "pom.xml": ("Java", []),
    "build.gradle": ("Java/Kotlin", []),
    "Gemfile": ("Ruby", []),
    "composer.json": ("PHP", []),
}

# Subdirectory markers (monorepo / multi-service layouts)
SUBDIR_MARKERS = {
    "go.mod": ("Go", ["golang-core", "golang-ecosystem"]),
    "pyproject.toml": ("Python", ["python-core"]),
    "package.json": (
        "JavaScript/TypeScript",
        ["typescript-core", "typescript-toolchain"],
    ),
}

MAX_SUBDIR_DEPTH = 2

# Directories never worth scanning for language markers
SKIP_DIRS = {
    "node_modules",
    "vendor",
    "venv",
    ".venv",
    "env",
    "dist",
    "build",
    "target",
    "__pycache__",
    ".git",
    ".hg",
    ".svn",
    "coverage",
    ".next",
    ".nuxt",
    "out",
    "bin",
    "obj",
}


def read_payload():
    """Read JSON from stdin; return None on any failure (fail-open)."""
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            return None
        return json.loads(raw)
    except Exception:
        return None


def find_markers(cwd):
    """Scan cwd (and shallow subdirs) for language marker files."""
    found = {}
    for name, info in MARKERS.items():
        path = os.path.join(cwd, name)
        if os.path.isfile(path):
            found[name] = info

    # Shallow subdir scan for monorepos — walk ALL subdirectories up to
    # MAX_SUBDIR_DEPTH levels deep, not just the first child at each level.
    try:

        def _scan_dir(base, rel, depth):
            if depth > MAX_SUBDIR_DEPTH:
                return
            try:
                entries = sorted(os.listdir(base))
            except OSError:
                return
            for name, info in SUBDIR_MARKERS.items():
                path = os.path.join(base, name)
                if os.path.isfile(path):
                    found[f"{rel}/{name}" if rel else name] = info
            if depth == MAX_SUBDIR_DEPTH:
                return
            for entry in entries:
                if entry.startswith(".") or entry in SKIP_DIRS:
                    continue
                sub = os.path.join(base, entry)
                if os.path.isdir(sub):
                    _scan_dir(sub, f"{rel}/{entry}" if rel else entry, depth + 1)

        _scan_dir(cwd, "", 0)
    except OSError:
        pass

    return found


def build_context(found):
    """Build the additional_context string from detected markers."""
    if not found:
        return ""

    languages = {}
    for marker, (lang, skills) in found.items():
        languages.setdefault(lang, set()).update(skills)

    lines = [
        "[polyglot-dev] Detected project stack"
        + ("s" if len(languages) > 1 else "")
        + ":"
    ]
    for lang in sorted(languages):
        skills = sorted(languages[lang])
        if skills:
            skill_str = ", ".join(f"`{s}`" for s in skills)
            lines.append(
                f"- **{lang}** (marker files found) — relevant skills: {skill_str}"
            )
        else:
            lines.append(
                f"- **{lang}** (marker files found) — no polyglot-dev skill covers this stack"
            )

    lines.append("")
    lines.append(
        "Load the matching language skill(s) when the task touches that stack. "
        "Cross-language skills (testing, security, database, ...) apply regardless."
    )
    return "\n".join(lines)


def main():
    payload = read_payload()
    if not payload or payload.get("hook_event_name") != "session_start":
        return 0

    cwd = payload.get("cwd") or os.getcwd()
    if not os.path.isdir(cwd):
        return 0

    found = find_markers(cwd)
    context = build_context(found)
    if not context:
        return 0

    response = {
        "hook_specific_output": {
            "additional_context": context,
        },
        "system_message": (
            f"polyglot-dev detected: {', '.join(sorted({v[0] for v in found.values()}))}"
        ),
    }
    sys.stdout.write(json.dumps(response))
    return 0


if __name__ == "__main__":
    sys.exit(main())
