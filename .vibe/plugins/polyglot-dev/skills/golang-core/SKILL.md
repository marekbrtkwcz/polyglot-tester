---
name: golang-core
description: Load this skill when writing idiomatic Go code — designing types and patterns (structs vs interfaces, composition), copy-paste recipes for common tasks (HTTP servers, JSON APIs, env config, graceful shutdown), and hardening against panics, races, nil dereferences, and overflow.
---

# Go Core: Design, Recipes & Safety

## Structs vs interfaces

- **Struct for data, interface for behavior.** Define interfaces at the consumer, not the producer — accept interfaces, return structs.
- Small interfaces (1–3 methods) compose better than big ones: `io.Reader`, `http.Handler`.
- Embedding: embed for **promotion** (a `Logger` inside a `Server`), not for inheritance — beware method/field name collisions.
- Use `struct{}` (empty struct) as a set value or signal — it allocates nothing.

## Composition over inheritance

```go
type Server struct {
    db     *sql.DB
    logger *slog.Logger
    cfg    Config
}
```

Flat structs with explicit fields beat deep embedding hierarchies. If a struct has more than ~8 fields, it wants splitting.

## Patterns worth knowing

| Pattern | When | Sketch |
| --- | --- | --- |
| Functional options | Config with many optional fields | `func NewServer(opts ...Option)` with `type Option func(*Server)` |
| Repository | Isolate storage from domain | interface in domain, impl in `internal/store` |
| Middleware/chain | HTTP/gRPC cross-cutting | `func(next Handler) Handler` |
| Worker pool | Bounded parallelism | errgroup with `SetLimit` |
| Retry with backoff | Flaky external calls | `github.com/cenkalti/backoff` or hand-rolled with `time.Sleep` + jitter |
| Circuit breaker | Protect against cascading failures | `github.com/sony/gobreaker` |

## Data structures — pick by operation

- **map**: O(1) lookup by key; iterate in random order — sort keys if order matters.
- **slice**: ordered, fast append; preallocate with `make([]T, 0, n)` when n is known.
- **ring/list** (`container/ring`, `container/list`): fixed-size ring buffer, undo stacks.
- **heap** (`container/heap`): priority queues, scheduling.
- **set**: `map[T]struct{}` — no native set; that's the idiom.
- Prefer stdlib collections; reach for `golang.org/x/exp` (or stdlib `slices`/`maps` since 1.21) before third-party.

## Anti-patterns

- Interface with 10+ methods (consumer-defined interfaces stay small).
- Premature abstraction: three structs sharing a pattern > one generic base type.
- `interface{}` parameters where a concrete type or small interface works.

---

## Recipes (copy, adapt, delete)

### HTTP server with graceful shutdown

```go
srv := &http.Server{Addr: ":8080", Handler: mux, ReadHeaderTimeout: 5 * time.Second}
go func() {
    if err := srv.ListenAndServe(); err != http.ErrServerClosed {
        log.Fatal(err)
    }
}()
quit := make(chan os.Signal, 1)
signal.Notify(quit, os.Interrupt)
<-quit
ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
defer cancel()
srv.Shutdown(ctx)
```

### JSON API handler

```go
func writeJSON(w http.ResponseWriter, status int, v any) {
    w.Header().Set("Content-Type", "application/json")
    w.WriteHeader(status)
    json.NewEncoder(w).Encode(v) // check err in prod code
}
func decodeJSON(r *http.Request, v any) error {
    r.Body = http.MaxBytesReader(nil, r.Body, 1<<20) // 1 MiB cap
    defer r.Body.Close()
    return json.NewDecoder(r.Body).Decode(v)
}
```

### Read env with defaults + required

```go
func env(key, fallback string) string {
    if v, ok := os.LookupEnv(key); ok { return v }
    return fallback
}
func mustEnv(key string) string {
    v, ok := os.LookupEnv(key)
    if !ok { log.Fatalf("missing env %s", key) }
    return v
}
```

### Read/write files safely

```go
data, err := os.ReadFile(path)                      // whole file
w := bufio.NewWriter(f)                             // buffered writes
sc := bufio.NewScanner(f)                           // line by line, big files:
for sc.Scan() { line := sc.Text() }                 // handle line, then sc.Err()
os.WriteFile(path, data, 0o600)                     // secrets: 0600, not 0644
```

### Worker + shutdown

```go
g, ctx := errgroup.WithContext(context.Background())
g.Go(func() error { return workerLoop(ctx) })
<-quitSignal
g.Wait() // with ctx cancelled first
```

### Retry with backoff

```go
backoff := time.Second
for i := 0; i < 5; i++ {
    err := call()
    if err == nil { break }
    if i == 4 { return err }
    time.Sleep(backoff + time.Duration(rand.Int63n(int64(backoff/2)))) // jitter
    backoff *= 2
}
```

### CLI flags

```go
port := flag.Int("port", 8080, "listen port")
flag.Parse()
```

---

## Safety (runtime robustness)

### Panics

- A panic in an HTTP handler kills the connection; in a goroutine it **crashes the whole process**. Recover at the top of every goroutine and every server handler:

```go
func main() {
    http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        defer func() {
            if rec := recover(); rec != nil {
                log.Printf("panic: %v\n%s", rec, debug.Stack())
                http.Error(w, "internal error", 500)
            }
        }()
        handle(w, r)
    })
}
```

- Prefer returning errors over panicking in libraries; panic only for unrecoverable invariant violations.

### Nil safety

- Nil map **read** is fine, nil map **write** panics → always `make()` before writing.
- Nil pointer method calls panic → check receivers: `if s == nil { return ErrNil }` on exported methods of pointer types.
- Nil slice is fine (len 0, append works); nil interface ≠ typed nil — `var w io.Writer = (*bytes.Buffer)(nil)` is NOT nil; check with reflection only if you must, better: avoid returning typed nils.

### Data races

- `go test -race ./...` and `go build -race` — run in CI, always.
- A race is any unsynchronized access where at least one is a write. `go vet` catches some copylocks cases.
- Rule: one goroutine owns a variable; communicate via channels, or guard with `sync.Mutex`/`atomic`.
- `atomic.Int64` etc. (1.19+) for counters; `atomic.Pointer[T]` for lock-free swaps.

### Integer & overflow

- Conversions truncate silently: `int32(bigInt)` wraps. Check ranges before converting (`math.MaxInt32`).
- `len()` returns int — on 32-bit platforms huge slices overflow; fine on 64-bit, but don't assume.
- Division by zero panics for ints — validate denominators from input.

### Input limits

- Cap everything from outside: body size (`http.MaxBytesReader`), slice lengths, string lengths, recursion depth in parsers.
- Validate at the boundary; internal code can then trust the data.

## Related

- Skill `golang-ecosystem` — choosing libraries, evaluating packages on pkg.go.dev, samber's libs.
- Knowledge `go` — Go toolchain and conventions: go.mod, table-driven tests, error wrapping, golangci-lint, everyday commands.
