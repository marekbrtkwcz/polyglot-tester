"""Tests for the detect_language.py session_start hook script."""

import importlib.util
import io
import json
import sys
from pathlib import Path


PLUGIN_DIR = Path(__file__).resolve().parents[1]
SCRIPT = PLUGIN_DIR / "detect_language.py"

spec = importlib.util.spec_from_file_location("detect_language", SCRIPT)
dl = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(PLUGIN_DIR))
spec.loader.exec_module(dl)


def _make_payload(cwd, event="session_start", source="startup"):
    return json.dumps(
        {
            "hook_event_name": event,
            "session_id": "test-session",
            "cwd": cwd,
            "source": source,
            "agent_name": "default",
        }
    )


def _run_main(monkeypatch, tmp_path, files=None, event="session_start"):
    """Create marker files in tmp_path, run main(), return (exit_code, stdout)."""
    for f in files or []:
        p = tmp_path / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("dummy")
    monkeypatch.setattr(
        "sys.stdin", io.StringIO(_make_payload(str(tmp_path), event=event))
    )
    out = io.StringIO()
    monkeypatch.setattr("sys.stdout", out)
    code = dl.main()
    return code, out.getvalue()


class TestFindMarkers:
    def test_detects_go(self, tmp_path):
        (tmp_path / "go.mod").write_text("module example.com/test")
        found = dl.find_markers(str(tmp_path))
        assert "go.mod" in found
        assert found["go.mod"][0] == "Go"

    def test_detects_python_pyproject(self, tmp_path):
        (tmp_path / "pyproject.toml").write_text("[project]")
        found = dl.find_markers(str(tmp_path))
        assert "pyproject.toml" in found

    def test_detects_python_requirements(self, tmp_path):
        (tmp_path / "requirements.txt").write_text("pytest")
        found = dl.find_markers(str(tmp_path))
        assert "requirements.txt" in found

    def test_detects_js_ts(self, tmp_path):
        (tmp_path / "package.json").write_text("{}")
        found = dl.find_markers(str(tmp_path))
        assert "package.json" in found

    def test_detects_multiple_languages(self, tmp_path):
        (tmp_path / "go.mod").write_text("module x")
        (tmp_path / "pyproject.toml").write_text("[project]")
        (tmp_path / "package.json").write_text("{}")
        found = dl.find_markers(str(tmp_path))
        assert len(found) == 3

    def test_empty_dir(self, tmp_path):
        assert dl.find_markers(str(tmp_path)) == {}

    def test_monorepo_subdir(self, tmp_path):
        sub = tmp_path / "backend"
        sub.mkdir()
        (sub / "go.mod").write_text("module x")
        found = dl.find_markers(str(tmp_path))
        assert any("backend/go.mod" in k for k in found)

    def test_ignores_hidden_dirs(self, tmp_path):
        hidden = tmp_path / ".git"
        hidden.mkdir()
        (hidden / "go.mod").write_text("module x")
        assert dl.find_markers(str(tmp_path)) == {}


class TestBuildContext:
    def test_go_context(self):
        ctx = dl.build_context({"go.mod": ("Go", ["golang-core", "golang-ecosystem"])})
        assert "Go" in ctx
        assert "golang-core" in ctx
        assert "golang-ecosystem" in ctx

    def test_multi_language_context(self):
        ctx = dl.build_context(
            {
                "go.mod": ("Go", ["golang-core"]),
                "package.json": ("JavaScript/TypeScript", ["typescript-core"]),
            }
        )
        assert "Go" in ctx
        assert "JavaScript/TypeScript" in ctx
        assert "stacks" in ctx  # plural

    def test_empty_context(self):
        assert dl.build_context({}) == ""

    def test_unsupported_language(self):
        ctx = dl.build_context({"Cargo.toml": ("Rust", [])})
        assert "Rust" in ctx
        assert "no polyglot-dev skill" in ctx


class TestMain:
    def test_returns_zero_with_go_project(self, monkeypatch, tmp_path):
        code, out = _run_main(monkeypatch, tmp_path, files=["go.mod"])
        assert code == 0
        data = json.loads(out)
        assert "additional_context" in data["hook_specific_output"]
        assert "Go" in data["hook_specific_output"]["additional_context"]
        assert "golang-core" in data["hook_specific_output"]["additional_context"]

    def test_system_message_names_language(self, monkeypatch, tmp_path):
        code, out = _run_main(monkeypatch, tmp_path, files=["pyproject.toml"])
        data = json.loads(out)
        assert "Python" in data["system_message"]

    def test_empty_project_no_output(self, monkeypatch, tmp_path):
        code, out = _run_main(monkeypatch, tmp_path, files=[])
        assert code == 0
        assert out == ""

    def test_wrong_event_ignored(self, monkeypatch, tmp_path):
        code, out = _run_main(monkeypatch, tmp_path, files=["go.mod"], event="pre_tool")
        assert code == 0
        assert out == ""

    def test_empty_stdin_fails_open(self, monkeypatch, tmp_path):
        monkeypatch.setattr("sys.stdin", io.StringIO(""))
        out = io.StringIO()
        monkeypatch.setattr("sys.stdout", out)
        assert dl.main() == 0
        assert out.getvalue() == ""

    def test_invalid_json_fails_open(self, monkeypatch, tmp_path):
        monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
        out = io.StringIO()
        monkeypatch.setattr("sys.stdout", out)
        assert dl.main() == 0
        assert out.getvalue() == ""

    def test_nonexistent_cwd_fails_open(self, monkeypatch):
        monkeypatch.setattr(
            "sys.stdin",
            io.StringIO(
                json.dumps(
                    {
                        "hook_event_name": "session_start",
                        "cwd": "/nonexistent/path/xyz",
                    }
                )
            ),
        )
        out = io.StringIO()
        monkeypatch.setattr("sys.stdout", out)
        assert dl.main() == 0
        assert out.getvalue() == ""

    def test_polyglot_project_all_three(self, monkeypatch, tmp_path):
        code, out = _run_main(
            monkeypatch,
            tmp_path,
            files=[
                "go.mod",
                "pyproject.toml",
                "package.json",
            ],
        )
        data = json.loads(out)
        ctx = data["hook_specific_output"]["additional_context"]
        assert "Go" in ctx
        assert "Python" in ctx
        assert "JavaScript/TypeScript" in ctx
        assert "golang-core" in ctx
        assert "python-core" in ctx
        assert "typescript-core" in ctx


class TestMonorepoMultiSubdir:
    def test_scans_all_sibling_subdirs(self, tmp_path):
        (tmp_path / "services").mkdir()
        api = tmp_path / "services" / "api"
        web = tmp_path / "services" / "web"
        api.mkdir(parents=True)
        web.mkdir(parents=True)
        (api / "go.mod").write_text("module api")
        (web / "package.json").write_text("{}")
        found = dl.find_markers(str(tmp_path))
        keys = list(found.keys())
        assert any("api/go.mod" in k for k in keys), f"missing api: {keys}"
        assert any("web/package.json" in k for k in keys), f"missing web: {keys}"

    def test_deep_nesting(self, tmp_path):
        deep = tmp_path / "a" / "b"
        deep.mkdir(parents=True)
        (deep / "pyproject.toml").write_text("[project]")
        found = dl.find_markers(str(tmp_path))
        assert any("pyproject.toml" in k for k in found)


class TestSkipDirs:
    def test_node_modules_skipped(self, tmp_path):
        nm = tmp_path / "node_modules" / "some-pkg"
        nm.mkdir(parents=True)
        (nm / "go.mod").write_text("module fake")
        found = dl.find_markers(str(tmp_path))
        assert not any("node_modules" in k for k in found)

    def test_vendor_skipped(self, tmp_path):
        v = tmp_path / "vendor"
        v.mkdir()
        (v / "package.json").write_text("{}")
        found = dl.find_markers(str(tmp_path))
        assert not any("vendor" in k for k in found)
