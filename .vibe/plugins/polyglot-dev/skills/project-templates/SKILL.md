---
name: project-templates
description: Load this skill when starting a new project from scratch — pick the template matching the project type (API service, CLI tool, web app, or library/package) and get the recommended structure, skills to load, and first commands per language (Go, Python, TypeScript).
---

# Project Templates

Pick the template matching what you're building. Each template lists the
folder structure, the polyglot-dev skills to load in order, and the first
commands per language.

---

## 1. API service (REST / gRPC)

**Skills to load**: `web-and-apis` → `api-design` → `database` → `auth` → `testing` → `observability` → `ci-cd`

**Structure** (per language):

```
api-service/
├── cmd/server/main.go          # Go entrypoint
├── internal/                   # handlers, service, store (unexported)
├── api/                        # OpenAPI spec / proto files
├── migrations/                 # SQL migrations
└── docker-compose.yml          # local deps (db, redis)
```

```python
# Python (FastAPI)
api_service/
├── app/
│   ├── main.py                 # FastAPI app factory
│   ├── routers/                # one module per resource
│   ├── services/               # business logic
│   ├── models.py               # pydantic schemas
│   └── db.py                   # engine + session
├── migrations/                 # alembic
├── pyproject.toml
└── docker-compose.yml
```

```typescript
// TypeScript (Hono/Fastify)
api-service/
├── src/
│   ├── index.ts                # entrypoint
│   ├── routes/                 # one file per resource
│   ├── services/
│   ├── db/                     # drizzle / prisma schema
│   └── schemas/                # zod validators
├── openapi.yaml
├── package.json
└── docker-compose.yml
```

**First commands**:
- Go: `go mod init`, `air` for hot reload, `sqlc generate`
- Python: `uv init`, `uv add fastapi uvicorn alembic`, `uv run alembic init migrations`
- TS: `npm init`, `npm i hono @hono/zod-validator drizzle-orm`, `npx drizzle-kit init`

---

## 2. CLI tool

**Skills to load**: `project-structure` → language `-core` skill → `testing` → `ci-cd`

**Structure**:

```
cli-tool/
├── cmd/ (Go) | cli/ (Python) | src/cli/ (TS)
├── internal/ | mytool/ | src/commands/
├── main.go | __main__.py | index.ts
└── go.mod | pyproject.toml | package.json
```

**First commands**:
- Go: `go mod init`, `cobra init` (or stdlib `flag` for simple tools)
- Python: `uv init --bare`, `uv add typer`, entry point in `pyproject.toml` `[project.scripts]`
- TS: `npm init`, `npm i commander` (or `node:util parseArgs`), `bin` field in package.json

**Checklist**: exit codes (0/1/2), stdout vs stderr separation, `--help` output, test exit codes + stdout.

---

## 3. Web app (frontend + backend)

**Skills to load**: `web-and-apis` → `api-design` → `testing` → `accessibility` → `i18n` → `ci-cd`

**Structure** (typical full-stack):

```
web-app/
├── frontend/                   # Vite + React/Vue/Svelte
│   ├── src/
│   │   ├── pages/
│   │   ├── components/
│   │   ├── api/                # typed API client
│   │   └── i18n/
│   └── package.json
├── backend/                    # see API service template
└── docker-compose.yml
```

**First commands**:
- Frontend: `npm create vite@latest`, `npm i @tanstack/react-query zod`, `npm i -D vitest @testing-library/react`
- Backend: see API service template

**Checklist**: auth flow end-to-end, CORS config, env validation on both sides, a11y baseline (axe), Lighthouse CI.

---

## 4. Library / package (published)

**Skills to load**: language `-core` + `-ecosystem`/`-toolchain` → `testing` → `docs` → `release-and-changelog` → `ci-cd`

**Structure**:

```
my-lib/
├── src/                        # source
│   └── index.ts                # public exports only
├── tests/                      # co-located or separate
├── dist/                       # build output (gitignored)
├── README.md
├── CHANGELOG.md
├── LICENSE
└── package.json | pyproject.toml | go.mod
```

**First commands**:
- TS: `npm init`, `npm i -D tsup typescript`, `tsup` for ESM+CJS+d.ts, `arethetypeswrong` check
- Python: `uv init --lib`, `uv add --dev pytest`, `hatchling` build backend
- Go: `go mod init`, exported API in package root, `pkg.go.dev` docs via godoc comments

**Checklist**: semver from day one, `prepublishOnly` gate, provenance publishing, `files` whitelist, no internal types in public API.

---

## Cross-cutting (all templates)

| Concern | Skill |
| --- | --- |
| Git workflow, PRs | `git-workflow` |
| CI pipeline | `ci-cd` |
| Docker / deploy | `docker` |
| Security baseline | `security` |
| Observability | `observability` |
| Docs for users | `docs` |
| Release | `release-and-changelog` |

## Related

- `project-structure` — layout and toolchain per stack
- `feature-workflow` — delivery loop once the project exists
- Language skills: `golang-core`, `golang-ecosystem`, `python-core`, `typescript-core`, `typescript-toolchain`
