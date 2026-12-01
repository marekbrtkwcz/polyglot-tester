---
name: golang-ecosystem
description: Load this skill when choosing Go libraries and patterns (CLI, config, HTTP/gRPC, logging, DI, testing), evaluating third-party packages on pkg.go.dev, or considering samber's utility libraries (lo, oops, do, mo, hot, ro) — with when-to-use guidance.
---

# Go Ecosystem: Libraries, Package Evaluation & samber's Libs

Choose by fit, not popularity. Default to stdlib; add a library when it saves real complexity.

## CLI apps

- **spf13/cobra** for multi-command CLIs (`myapp serve`, `myapp migrate`) with flags and help generation; stdlib `flag` for single-command tools.
- **spf13/viper** for layered config (flags > env > file > defaults) — or stdlib + `os.Getenv` when config is trivial.

## APIs

- REST: stdlib `net/http` (Go 1.22+ has method+path routing: `mux.HandleFunc("GET /users/{id}", h)`) for simple services; **gin/echo/chi** when you want middleware ecosystems.
- gRPC: `google.golang.org/grpc` + protobuf; generate with `protoc` (buf recommended); interceptors for auth/logging.
- OpenAPI: generate server stubs (oapi-codegen) or validate requests against the spec in CI.

## Logging & observability

- **log/slog** (stdlib, 1.21+): structured logging, levels, handlers — the default choice.
- Metrics/tracing: **OpenTelemetry** (`go.opentelemetry.io/otel`) — one standard for metrics, traces, logs.

## Dependency injection

- Small apps: explicit constructor functions (`NewServer(db, cfg)`) — idiomatic Go, no framework.
- Large apps: **google/wire** (compile-time, generated code) or **uber/fx** (runtime, app lifecycle). Don't hand-roll a container.

## Data access

- **database/sql** + driver for simple cases; **sqlx** for struct scanning convenience; **gorm/ent/sqlc** for larger apps — sqlc (generate Go from SQL) is the safest for complex queries.

## Testing companions

- **stretchr/testify** (require/assert/mock), **go.uber.org/goleak**, **httptest** (stdlib), **testcontainers-go** for real DB/queue in integration tests.

---

## Evaluating a package (pkg.go.dev)

Before importing, check on [pkg.go.dev](https://pkg.go.dev):

1. **Stability**: v1.x = stable API promise; v0.x = may break.
2. **Maintenance**: last commit date, open issues vs PRs, release cadence.
3. **Adoption**: importers list (who depends on it), GitHub stars as a weak signal.
4. **Dependencies**: `go mod why` / `go mod graph` after adding — a small dep tree is a feature.
5. **License**: visible on the repo; MIT/Apache/BSD are safe defaults.
6. **Security**: run `govulncheck ./...` after adding.

## Curated categories

- **Web**: `net/http` (1.22+ routing), gin, echo, chi, fiber (fasthttp-based).
- **CLI**: cobra, viper, urfave/cli.
- **Config**: viper, envconfig, koanf.
- **DB**: sqlc, sqlx, gorm, ent, pgx (Postgres driver + toolkit).
- **gRPC/RPC**: grpc-go, connectrpc (simpler HTTP-based), twirp.
- **GraphQL**: gqlgen.
- **Logging**: slog (stdlib), zap, zerolog.
- **Metrics/tracing**: OpenTelemetry.
- **Testing**: testify, goleak, testcontainers-go, gotestsum.
- **Concurrency**: errgroup (x/sync), goleak.
- **Validation**: go-playground/validator.
- **Utils**: samber/lo, google/uuid, fx.

## Rules

- Stdlib first — it covers more than expected (`slices`, `maps`, `cmp`, `log/slog`, `net/http` routing).
- One new dependency per PR, with the reason written down.
- Prefer packages that accept interfaces (`io.Reader`) — they compose with stdlib.
- Check [awesome-go](https://awesome-go.com) for vetted lists by category.
- Every added dependency: recorded reason in the PR, license check, `govulncheck` clean, and a plan for updates (`go list -m -u all` in CI).

---

## samber's Go libraries — when each earns its place

All by the same author, all small and composable. Rule: reach for them when the alternative is a hand-rolled loop you've written three times.

### lo — collection helpers (`github.com/samber/lo`)

The main one. `lo.Map`, `lo.Filter`, `lo.Find`, `lo.GroupBy`, `lo.KeyBy`, `lo.Uniq`, `lo.Chunk`...

```go
names := lo.Map(users, func(u User, _ int) string { return u.Name })
adults := lo.Filter(users, func(u User, _ int) bool { return u.Age >= 18 })
```

- Check stdlib `slices`/`maps` first (1.21+) — they cover sort, contains, clone, delete.
- Generic, zero-dependency, well-tested. Use freely for transforms.

### oops — structured errors (`github.com/samber/oops`)

Adds attributes, stack traces, and error chaining beyond `%w`:

```go
return oops.Errorf("payment failed").
    With("user_id", id).
    With("amount", amount).
    Wrap(err)
```

Use when errors cross a service boundary and you need structured context in logs. Don't use for simple internal wrapping — `%w` is enough.

### do — dependency injection (`github.com/samber/do`)

Service locator / DI container. Prefer explicit constructors; use `do` when the graph is deep and wiring by hand is error-prone.

### mo — monads / Optional (`github.com/samber/mo`)

`mo.Option[T]` (Some/None), `mo.Result[T, E]`. Useful at boundaries where "absent" is a real state (config, cache) — but Go's `value, ok` idiom and error returns usually suffice.

### hot — hot reload (`github.com/samber/hot`)

Reload config/code without restarting a dev process. Dev-tooling only, never production logic.

### ro — read-only pipes (`github.com/samber/ro`)

Reactive-style chaining over values (`ro.Pipe`) — niche; evaluate against plain functions before adopting.

### Verdict

- **Adopt**: `lo` (everyday), `oops` (service boundaries).
- **Situational**: `do` (big graphs), `mo` (optional-heavy code).
- **Niche/dev-only**: `hot`, `ro`.

## Related

- Skill `golang-core` — types, patterns, recipes, and safety hardening.
- Knowledge `go` — Go toolchain and conventions: go.mod, table-driven tests, error wrapping, golangci-lint, everyday commands.
