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
a comment. Fail-open on anything unreadable.

Environment override: POLYGLOT_CODE_PATTERNS_DISABLED=1 disables blocks.
"""

import json
import os
import re
import sys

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


def read_payload():
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            return None
        return json.loads(raw)
    except Exception:
        return None


def detect_lang(file_path):
    for ext, lang in FILE_LANG.items():
        if file_path.endswith(ext):
            return lang
    return None


def is_comment_or_string(line):
    stripped = line.strip()
    return any(stripped.startswith(p) for p in COMMENT_PREFIXES)


def looks_like_placeholder(value):
    v = value.lower().strip("'\"")
    return any(p in v for p in PLACEHOLDER_VALUES)


def scan_code(text, lang):
    """Return list of (line_number, label, line_text) findings."""
    findings = []
    if not text:
        return findings
    for i, line in enumerate(text.splitlines(), 1):
        if is_comment_or_string(line):
            continue
        for label, regex, langs in PATTERNS:
            if langs and lang and lang not in langs:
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


def main():
    if os.environ.get("POLYGLOT_CODE_PATTERNS_DISABLED") == "1":
        return 0

    payload = read_payload()
    if not payload:
        return 0

    file_path, text = extract_content(payload)
    if not text:
        return 0

    lang = detect_lang(file_path)
    findings = scan_code(text, lang)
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


if __name__ == "__main__":
    sys.exit(main())
