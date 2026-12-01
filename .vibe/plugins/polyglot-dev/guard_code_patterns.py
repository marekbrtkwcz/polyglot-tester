"""Pre-tool guard: block writing dangerous code patterns to files.

Scans the text about to be written by write_file/edit (content/new_string
fields) for patterns that are almost always wrong or unsafe in committed
code:

- eval()/exec() in Python and JavaScript/TypeScript
- child_process exec with shell:true in Node
- hardcoded credentials in source (password=..., api_key=... with a
  literal value, not a placeholder)
- `any` type usage in TypeScript without an accompanying comment
- pickle.loads / yaml.load (unsafe deserialization)
- SQL string concatenation (potential injection)

Comments and string literals that merely mention these patterns (e.g. a
test asserting that eval is blocked) are skipped when the line is clearly
a comment. Test files are skipped for the more false-positive-prone rules.
Fail-open on anything unreadable.

One deliberate exception: an EMPTY stdin fails closed — the hook runner
always sends a JSON payload, so empty stdin means this process is the
fallback interpreter in a `python x || python3 x` chain whose first run
already consumed the payload.

Environment override: POLYGLOT_CODE_PATTERNS_DISABLED=1 disables blocks.
"""

import os
import re
import sys

try:
    from guard_destructive import EMPTY, read_payload as _read_payload
except ImportError:  # pragma: no cover - hook always runs from the plugin dir
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from guard_destructive import EMPTY, read_payload as _read_payload

# (label, regex, languages) — languages=None means all
PATTERNS = [
    (
        "eval() call",
        re.compile(r"\beval\s*\("),
        {"python", "javascript", "typescript"},
    ),
    (
        "exec() call",
        re.compile(r"\bexec\s*\("),
        {"python"},
    ),
    (
        "child_process with shell:true",
        re.compile(r"shell\s*:\s*true"),
        {"javascript", "typescript"},
    ),
    (
        "unsafe pickle.loads",
        re.compile(r"pickle\.loads?\s*\("),
        {"python"},
    ),
    (
        "unsafe yaml.load (use safe_load)",
        re.compile(r"yaml\.load\s*\((?![^)]*SafeLoader)"),
        {"python"},
    ),
    (
        "SQL string concatenation",
        re.compile(
            r'(?:SELECT|INSERT|UPDATE|DELETE)\s+.*\+\s*\w+|"\s*\+\s*\w+\s*\+\s*".*(?:SELECT|INSERT|UPDATE|DELETE)',
            re.IGNORECASE,
        ),
        {"python", "javascript", "typescript", "go"},
    ),
    (
        "hardcoded password",
        re.compile(
            r'(?:password|passwd|pwd)\s*=\s*["\'][^"\'\s]{4,}["\']',
            re.IGNORECASE,
        ),
        None,
    ),
    (
        "hardcoded api_key/secret with literal value",
        re.compile(
            r'(?:api[_-]?key|secret|token)\s*=\s*["\'][A-Za-z0-9_\-]{8,}["\']',
            re.IGNORECASE,
        ),
        None,
    ),
    (
        "TypeScript 'any' without justification comment",
        re.compile(r":\s*any\b|\bas\s+any\b"),
        {"typescript"},
    ),
]

# Patterns that are noisy in test files / fixtures — skipped there
TEST_SENSITIVE_LABELS = {
    "hardcoded password",
    "hardcoded api_key/secret with literal value",
    "TypeScript 'any' without justification comment",
    "SQL string concatenation",
}

# Placeholder values that are clearly not real secrets
PLACEHOLDER_VALUES = {
    "changeme",
    "change_me",
    "example",
    "placeholder",
    "dummy",
    "test",
    "xxx",
    "todo",
    "your_key_here",
    "your-key-here",
    "insert_here",
    "redacted",
    "secret",
    "password",
    "apikey",
    "api_key",
}

COMMENT_PREFIXES = ("#", "//", "/*", "*", "--", "<!--")

FILE_LANG = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".rb": "ruby",
    ".php": "php",
}

TEST_FILE_PATTERN = re.compile(
    r"(^|/)(test_|tests|__tests__|spec|fixtures?|conftest|mock)/"  # dir prefix: tests/, test_foo/
    r"|(^|/)test_[^/]*\.\w+$"  # root-level test_auth.py
    r"|\.(test|spec|fixture)\.\w+$"  # foo.test.ts, foo.spec.py
    r"|(^|/)tests?\.py$"  # tests.py / test.py
    r"|_test\.go$",  # Go: foo_test.go
    re.IGNORECASE,
)


def read_payload():
    """Read hook payload; EMPTY sentinel on empty stdin (fail-closed in main)."""
    return _read_payload()


def detect_lang(file_path):
    for ext, lang in FILE_LANG.items():
        if file_path.endswith(ext):
            return lang
    return None


def is_test_file(file_path):
    # Normalize Windows backslashes so the regex only needs to handle /
    normalized = (file_path or "").replace("\\", "/")
    return bool(TEST_FILE_PATTERN.search(normalized))


def is_comment_or_string(line):
    stripped = line.strip()
    return any(stripped.startswith(p) for p in COMMENT_PREFIXES)


def looks_like_placeholder(value):
    v = value.lower().strip("'\"")
    return any(p in v for p in PLACEHOLDER_VALUES)


def scan_code(text, lang, file_path=""):
    """Return list of (line_number, label, line_text) findings."""
    findings = []
    if not text:
        return findings
    skip_test_sensitive = is_test_file(file_path)
    for i, line in enumerate(text.splitlines(), 1):
        if is_comment_or_string(line):
            continue
        for label, regex, langs in PATTERNS:
            if langs and lang and lang not in langs:
                continue
            if skip_test_sensitive and label in TEST_SENSITIVE_LABELS:
                continue
            if regex.search(line):
                # Skip placeholder-looking credential assignments
                if "hardcoded" in label:
                    m = re.search(r'["\']([^"\']+)["\']', line)
                    if m and looks_like_placeholder(m.group(1)):
                        continue
                # Skip TS 'any' when the line has a justification comment
                if label.startswith("TypeScript 'any'"):
                    if re.search(
                        r"//.*(any|untyped|third.party|legacy)", line, re.IGNORECASE
                    ):
                        continue
                findings.append((i, label, line.strip()[:120]))
    return findings


def extract_content(payload):
    """Extract (file_path, text) from a write_file/edit payload."""
    tool = payload.get("tool_name", "")
    ti = payload.get("tool_input") or {}
    file_path = ti.get("file_path") or ti.get("path") or ""
    if "write_file" in tool or "edit" in tool:
        content = ti.get("content") or ti.get("new_string") or ""
        return file_path, content
    return file_path, ""


def run_payload(payload):
    """Run code-pattern checks against an already-read payload."""
    if os.environ.get("POLYGLOT_CODE_PATTERNS_DISABLED") == "1":
        return 0
    if not payload:
        return 0

    file_path, text = extract_content(payload)
    if not text:
        return 0

    lang = detect_lang(file_path)
    findings = scan_code(text, lang, file_path)
    if not findings:
        return 0

    lines = [
        f"blocked by polyglot-dev code-pattern guard: {len(findings)} issue(s) in {file_path or 'payload'}:"
    ]
    for lineno, label, snippet in findings[:10]:
        lines.append(f"  line {lineno}: [{label}] {snippet}")
    if len(findings) > 10:
        lines.append(f"  ... and {len(findings) - 10} more")
    sys.stderr.write("\n".join(lines) + "\n")
    return 1


def main():
    payload = read_payload()
    if payload is EMPTY:
        # Fail-closed: empty stdin means this is the fallback interpreter in
        # a `python x || python3 x` chain whose first run already consumed
        # the payload. Allowing it would bypass the guard.
        sys.stderr.write(
            "blocked by polyglot-dev code-pattern guard: empty stdin, no "
            "payload to inspect (fail-closed)\n"
        )
        return 1
    if payload is None:
        return 0  # unparseable non-empty input fails open
    return run_payload(payload)


if __name__ == "__main__":
    sys.exit(main())
