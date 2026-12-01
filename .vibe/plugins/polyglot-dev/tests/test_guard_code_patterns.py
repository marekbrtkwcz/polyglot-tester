"""Tests for guard_code_patterns.py pre-tool hook."""

import importlib.util
import io
import json
import sys
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parents[1]
SCRIPT = PLUGIN_DIR / "guard_code_patterns.py"

spec = importlib.util.spec_from_file_location("guard_code_patterns", SCRIPT)
gcp = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(PLUGIN_DIR))
spec.loader.exec_module(gcp)


def _payload(file_path, content, tool="file_system.write_file"):
    return json.dumps(
        {
            "hook_event_name": "pre_tool",
            "tool_name": tool,
            "tool_input": {"file_path": file_path, "content": content},
        }
    )


def _run(monkeypatch, payload_str):
    monkeypatch.setattr("sys.stdin", io.StringIO(payload_str))
    err = io.StringIO()
    monkeypatch.setattr("sys.stderr", err)
    out = io.StringIO()
    monkeypatch.setattr("sys.stdout", out)
    code = gcp.main()
    return code, err.getvalue()


class TestScanCode:
    def test_eval_in_python(self):
        f = gcp.scan_code("result = eval(user_input)", "python")
        assert len(f) == 1
        assert "eval" in f[0][1]

    def test_eval_in_ts(self):
        f = gcp.scan_code("const x = eval(code);", "typescript")
        assert len(f) == 1

    def test_exec_python(self):
        f = gcp.scan_code("exec(cmd)", "python")
        assert len(f) == 1

    def test_shell_true_ts(self):
        f = gcp.scan_code("exec(cmd, { shell: true })", "typescript")
        assert any("shell" in x[1] for x in f)

    def test_pickle_loads(self):
        f = gcp.scan_code("data = pickle.loads(blob)", "python")
        assert any("pickle" in x[1] for x in f)

    def test_yaml_unsafe_load(self):
        f = gcp.scan_code("cfg = yaml.load(text)", "python")
        assert any("yaml" in x[1] for x in f)

    def test_yaml_safe_load_ok(self):
        f = gcp.scan_code("cfg = yaml.load(text, Loader=yaml.SafeLoader)", "python")
        assert not any("yaml" in x[1] for x in f)

    def test_sql_concatenation(self):
        f = gcp.scan_code('query = "SELECT * FROM users WHERE id=" + user_id', "python")
        assert any("SQL" in x[1] for x in f)

    def test_hardcoded_password(self):
        f = gcp.scan_code('db_password = "s3cr3tP@ss"', "python")
        assert any("password" in x[1] for x in f)

    def test_placeholder_password_ok(self):
        f = gcp.scan_code('db_password = "changeme"', "python")
        assert not any("password" in x[1] for x in f)

    def test_hardcoded_api_key(self):
        f = gcp.scan_code('api_key = "abc12345"', "typescript")
        assert any("api" in x[1].lower() or "secret" in x[1].lower() for x in f)

    def test_ts_any_flagged(self):
        f = gcp.scan_code("function f(x: any) { return x; }", "typescript")
        assert any("any" in x[1] for x in f)

    def test_ts_any_with_comment_ok(self):
        f = gcp.scan_code(
            "function f(x: any) { return x; } // untyped third-party lib", "typescript"
        )
        assert not any("any" in x[1] for x in f)

    def test_comment_line_skipped(self):
        f = gcp.scan_code("# this uses eval() internally", "python")
        assert len(f) == 0

    def test_clean_code(self):
        f = gcp.scan_code("def hello():\n    return 'world'", "python")
        assert len(f) == 0

    def test_wrong_language_skipped(self):
        f = gcp.scan_code("x := eval(y)", "go")
        assert not any("eval" in x[1] for x in f)


class TestMain:
    def test_blocks_eval(self, monkeypatch):
        code, err = _run(monkeypatch, _payload("app.py", "eval(input())"))
        assert code == 1
        assert "eval" in err

    def test_passes_clean_code(self, monkeypatch):
        code, err = _run(monkeypatch, _payload("app.py", "print('hello')"))
        assert code == 0
        assert err == ""

    def test_empty_stdin_fails_closed(self, monkeypatch):
        code, err = _run(monkeypatch, "")
        assert code == 1  # fail-closed on empty stdin

    def test_invalid_json_fails_open(self, monkeypatch):
        code, err = _run(monkeypatch, "not json")
        assert code == 0

    def test_disabled_env(self, monkeypatch):
        monkeypatch.setenv("POLYGLOT_CODE_PATTERNS_DISABLED", "1")
        code, err = _run(monkeypatch, _payload("app.py", "eval(input())"))
        assert code == 0

    def test_edit_tool_new_string(self, monkeypatch):
        payload = json.dumps(
            {
                "hook_event_name": "pre_tool",
                "tool_name": "file_system.edit",
                "tool_input": {"file_path": "x.ts", "new_string": "const v = eval(s);"},
            }
        )
        code, err = _run(monkeypatch, payload)
        assert code == 1
        assert "eval" in err

    def test_multiple_findings(self, monkeypatch):
        content = "eval(a)\nexec(b)\npickle.loads(c)\n"
        code, err = _run(monkeypatch, _payload("x.py", content))
        assert code == 1
        assert "3 issue" in err


class TestFailClosed:
    def test_empty_stdin_fails_closed(self, monkeypatch):
        monkeypatch.setattr("sys.stdin", io.StringIO(""))
        err = io.StringIO()
        monkeypatch.setattr("sys.stderr", err)
        assert gcp.main() == 1
        assert "fail-closed" in err.getvalue()


class TestTestFileSkipping:
    def test_test_file_skips_sensitive_patterns(self):
        f = gcp.scan_code(
            'password = "abc12345"\napi_key = "xyz98765"\n',
            "python",
            "tests/test_auth.py",
        )
        assert not any("hardcoded" in x[1] for x in f)

    def test_non_test_file_flags_hardcoded(self):
        f = gcp.scan_code('password = "abc12345"', "python", "app/config.py")
        assert any("hardcoded" in x[1] for x in f)

    def test_test_file_still_flags_eval(self):
        f = gcp.scan_code("eval(x)", "python", "tests/test_bad.py")
        assert any("eval" in x[1] for x in f)

    def test_spec_file_skipped(self):
        f = gcp.scan_code(": any", "typescript", "src/foo.spec.ts")
        assert not any("any" in x[1] for x in f)


class TestWindowsPaths:
    def test_backslash_path_detected(self):
        bs = chr(92)
        assert gcp.is_test_file(f"tests{bs}test_auth.py")
        assert gcp.is_test_file(f"src{bs}test_auth.py")

    def test_go_test_file(self):
        assert gcp.is_test_file("foo_test.go")
        assert gcp.is_test_file("internal/bar_test.go")

    def test_root_test_file(self):
        assert gcp.is_test_file("test_auth.py")

    def test_non_test_backslash(self):
        bs = chr(92)
        assert not gcp.is_test_file(f"app{bs}config.py")
