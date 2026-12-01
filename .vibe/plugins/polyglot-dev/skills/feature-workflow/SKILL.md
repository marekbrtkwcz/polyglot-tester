---
name: feature-workflow
description: Load this skill when implementing a new feature, bug fix, or refactor in JavaScript, TypeScript, Python, or Go. Covers the end-to-end delivery loop: understand, plan, test-first implement, verify, review, and hand off. For just the review step prefer code-review; for just the refactor mechanics prefer refactoring.
---

# Feature Workflow (Polyglot)

A language-agnostic delivery loop. Use the knowledge folders
`polyglot-dev:javascript-typescript`, `polyglot-dev:python`, and
`polyglot-dev:go` for language-specific commands and conventions.

## 1. Understand

- Read the relevant code and its callers before changing anything.
- Identify the language, runtime, package manager, and test runner actually
  used in this repo — do not assume.
- State the deliverable in one sentence: what behavior changes, what stays
  intact.

## 2. Plan

- List the files to touch and the behavior each change produces.
- Decide the test level: unit for logic, integration for boundaries, E2E only
  for user-visible flows.
- For a bug fix, write the failing test first (see the `testing`
  skill).

## 3. Implement

- Make the smallest coherent change; preserve public interfaces unless the
  task requires changing them.
- Match the repo's existing style: naming, imports, error handling, typing
  strictness (TS strict flags, Python type hints, Go idiom).
- No speculative abstractions, no defensive branches unrelated to the task.

## 4. Verify

Run the checks that can actually fail because of this change:

| Language | Format/Lint | Type check | Tests |
| --- | --- | --- | --- |
| JS/TS | `biome check .` (or repo linter) | `tsc --noEmit` | `npm test` / `bun test` |
| Python | `ruff check .` / `ruff format --check .` | `mypy --strict` (if configured) | `pytest` |
| Go | `gofmt -l .` | `go vet ./...` | `go test ./...` |

- Read the output; a green exit code with skipped tests is not verification.
- Distinguish your failure from a pre-existing or environmental one before
  fixing.

## 5. Review

Load the `code-review` skill and run its checklist on the diff before handing off.

## 6. Hand off

- Commit with a message describing the behavior change, not the activity.
- Summarize: what changed, what was verified (with the actual command and
  result), what remains unverified and why.

---

## Workflow chaining — load skills in this order

Each phase maps to a skill. Load them as you reach each phase; don't load
all upfront. If the user asked for only one phase, load only that skill.

| Phase | Skill to load | When |
| --- | --- | --- |
| 1–2. Understand & plan | *(this skill)* + `explorer` agent for large codebases | always |
| 3. Test-first | `testing` | before writing implementation |
| 3. Implement | language skill (`golang-core` / `python-core` / `typescript-core`) | when writing code |
| 4. Verify | `testing` + language skill | after implementation |
| 5. Review | `code-review` + `code-reviewer` agent | before commit |
| 6. Release | `release-and-changelog` | when cutting a release |
| Cross-cutting | `security`, `observability`, `database`, `api-design` | when the change touches that area |

### Chaining rules

- **Test before code**: load `testing` at phase 3 start, write the failing
  test, then implement.
- **Review before commit**: never skip phase 5 on a diff that touches auth,
  payments, persistence, or public APIs — load `code-review` and the
  `code-reviewer` agent.
- **Language skill at implement**: the auto-detected language (from the
  session-start hook) tells you which `-core` skill to load; if the project
  is multi-language, load the one matching the files you're editing.
- **One skill per phase**: don't re-load a skill you already have in context.
