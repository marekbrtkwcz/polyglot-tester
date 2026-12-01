"""Single-process entrypoint for all write_file/edit pre-tool guards.

hooks.toml chains `python x || python3 x || py -3 x`; this module reads the
payload ONCE and runs both the secrets scan (guard_secrets) and the code-
pattern scan (guard_code_patterns) in one interpreter, so a block from the
first check cannot be bypassed by the fallback interpreter seeing empty stdin.

Fail-open on unparseable payload; EMPTY stdin fails closed.
"""

import sys

try:
    from guard_destructive import EMPTY, read_payload
    import guard_code_patterns
    import guard_secrets
except ImportError:  # pragma: no cover - hook always runs from the plugin dir
    import os

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from guard_destructive import EMPTY, read_payload
    import guard_code_patterns
    import guard_secrets

CHECKS = (
    guard_secrets.run_payload,
    guard_code_patterns.run_payload,
)


def main():
    payload = read_payload()
    if payload is EMPTY:
        sys.stderr.write(
            "blocked by polyglot-dev guard: empty stdin, no payload to inspect "
            "(fail-closed)\n"
        )
        return 1
    if payload is None:
        return 0  # never block on a payload we cannot read
    for run in CHECKS:
        if run(payload) != 0:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
