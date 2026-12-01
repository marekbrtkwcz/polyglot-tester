"""Tests for scripts/mutation_gate.py."""

import importlib.util
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "mutation_gate.py"

spec = importlib.util.spec_from_file_location("mutation_gate", SCRIPT)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def make_cache(tmp_path: Path, statuses: list[str]) -> Path:
    db = tmp_path / ".mutmut-cache"
    conn = sqlite3.connect(db)
    try:
        conn.execute("CREATE TABLE Mutant (status TEXT)")
        conn.executemany(
            "INSERT INTO Mutant (status) VALUES (?)", [(s,) for s in statuses]
        )
        conn.commit()
    finally:
        conn.close()
    return db


def run_gate(monkeypatch, db: Path, *extra_args: str) -> int:
    monkeypatch.setattr(sys, "argv", ["mutation_gate.py", str(db), *extra_args])
    return gate.main()


def test_passes_when_score_meets_gate_and_excludes_skipped(
    tmp_path, monkeypatch, capsys
):
    # 3 caught (killed + timeout + suspicious), 1 survived -> 75%; skipped excluded
    db = make_cache(
        tmp_path,
        [
            "ok_killed",
            "bad_timeout",
            "ok_suspicious",
            "bad_survived",
            "skipped",
            "skipped",
        ],
    )
    assert run_gate(monkeypatch, db, "--min-score", "0.75") == 0
    out = capsys.readouterr().out
    assert "killed/timeout/suspicious 3, survived 1, skipped 2, untested 0" in out
    assert "3/4 = 75.0%" in out


def test_fails_when_score_below_gate(tmp_path, monkeypatch, capsys):
    db = make_cache(tmp_path, ["ok_killed", "bad_survived", "bad_survived"])
    assert run_gate(monkeypatch, db, "--min-score", "0.80") == 1
    err = capsys.readouterr().err
    assert "below gate (80%)" in err


def test_fails_when_run_is_incomplete(tmp_path, monkeypatch, capsys):
    # Even 100% caught on scored mutants must fail if any mutant is untested
    db = make_cache(tmp_path, ["ok_killed", "ok_killed", "untested"])
    assert run_gate(monkeypatch, db, "--min-score", "0.50") == 1
    err = capsys.readouterr().err
    assert "run incomplete: 1 mutants untested" in err


def test_fails_when_no_scored_mutants(tmp_path, monkeypatch, capsys):
    db = make_cache(tmp_path, ["skipped"])
    assert run_gate(monkeypatch, db) == 1
    err = capsys.readouterr().err
    assert "no scored mutants found" in err
