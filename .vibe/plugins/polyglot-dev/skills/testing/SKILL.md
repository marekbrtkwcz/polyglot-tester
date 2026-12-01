---
name: testing
description: Load this skill when writing or running tests in JavaScript, TypeScript, Python, or Go: fast isolated unit tests, mocks/doubles, framework choice, structure across layers, deterministic test data, single-test runs, and coverage. Once the language is known, also read the matching references/ file (go.md, python.md, ts.md) for per-language depth.
---
# Testing

## Choose the runner the repo already has

Detect before creating: look for config files — `vitest.config.ts` /
`playwright.config.ts` (JS/TS), `pyproject.toml` with pytest config (Python),
`*_test.go` files (Go). Never introduce a second framework alongside an
existing one.

Keep the **unit layer** fast and isolated (no network, no DB, no filesystem,
no real clock — milliseconds per test); put slow integration in its own layer.

## JavaScript / TypeScript

- Default runner: **Vitest** for units, **Playwright** for E2E/API.
- Mock modules with `vi.mock('./api')` only at boundaries; prefer dependency
  injection over mocks. Use `vi.useFakeTimers()` for time and restore in
  `afterEach`.
- Run one test: `vitest -t 'adds two numbers'`; coverage: `vitest run --coverage`.
- Async assertions: always `await`; never `setTimeout` sleeps — use fake
  timers or auto-waiting assertions.

```ts
import { describe, it, expect } from "vitest";

describe("sum()", () => {
  it("adds two numbers", () => {
    expect(sum(2, 3)).toBe(5);
  });
});
```

## Python

- **pytest** with plain `assert`, `@pytest.fixture`, `parametrize`, and
  `tmp_path` / `monkeypatch` / `capsys` built-ins over hand-rolled fixtures.
- `pytest -q` to run; `-k name` to filter; `-x` to stop at first failure;
  `--lf` for last-failed.
- Type hints in test code; dataclasses for fixtures.
- Coverage: `pytest --cov=mypackage --cov-report=term-missing`.

```python
def test_sum():
    assert sum([2, 3]) == 5
```

## Go

- Table-driven subtests with `t.Run`, `t.Parallel` for independent cases,
  `httptest.NewServer` for HTTP handlers.
- `go test ./...` runs everything; `-run TestName` filters; `-race` and
  `-count=1` belong in CI.
- Use `t.Cleanup` for teardown, `t.TempDir` for files, `t.Setenv` for env.

```go
func TestSum(t *testing.T) {
    tests := []struct{ name string; a, b, want int }{
        {"positive", 2, 3, 5},
        {"zero", 0, 0, 0},
    }
    for _, tt := range tests {
        t.Run(tt.name, func(t *testing.T) {
            t.Parallel()
            if got := Sum(tt.a, tt.b); got != tt.want {
                t.Errorf("Sum(%d, %d) = %d, want %d", tt.a, tt.b, got, tt.want)
            }
        })
    }
}
```

## Cross-language rules

- Test through public interfaces, not implementation details.
- Deterministic data: fixed seeds, no `Date.now()`/`time.Now()` in assertions
  — inject the clock.
- Each test cleans up its own state; no shared mutable fixtures.
- Boundary cases: empty, one, many, zero/negative, unicode, max sizes.
- A test that cannot fail proves nothing: every test must assert a real
  observable outcome.

## Per-language deep dives

The rules above apply in every language. For tool-specific depth, read the
file for the language in use (relative to this skill's directory):

| Language | File | Covers |
| --- | --- | --- |
| Go | `references/go.md` | table-driven tests, testify, mocks, fuzzing, benchmarks, race/leak checks, organization |
| Python | `references/python.md` | pytest fixtures and scopes, parametrize, monkeypatch, mocking, hypothesis, coverage |
| JavaScript/TypeScript | `references/ts.md` | Vitest/Jest setup, mocking boundaries, fake timers, fast-check, meaningful coverage |

## Related skills in other plugins

- `test-automation:writing-playwright-tests-best-practices`, `test-automation:api-playwright-test-developer` — Playwright UI/API test writing when the repo uses Playwright.
- `test-automation:diagnosing-test-failures`, `test-automation:stabilizing-flaky-tests` — failure classification and flake fixing.
- `qa-mcp` — Playwright MCP + Chrome DevTools MCP for live browser debugging, k6 MCP for load tests.
- Knowledge `testing` — strategy detail plus the run-one-test, coverage, and shuffle command reference.
