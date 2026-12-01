---
name: language-migration
description: Load this skill when porting code between Go, Python, and JavaScript/TypeScript — mapping equivalent concepts (error handling, async, types, collections), avoiding migration pitfalls, choosing a migration strategy (big-bang vs incremental), and keeping tests green throughout.
---

# Language Migration (Go ↔ Python ↔ TypeScript)

## Choose the strategy first

| Strategy | When | Risk |
| --- | --- | --- |
| **Incremental** (module by module, adapter at the boundary) | Large codebase, active development | Boundary complexity, dual maintenance during transition |
| **Big-bang** (rewrite, then swap) | Small module, greenfield rewrite, clear contract | Downtime, lost edge cases not covered by tests |
| **Strangler fig** (route traffic gradually to the new impl) | Services with external consumers | Operational complexity, needs routing layer |

Rule: if the module has tests, incremental is almost always safer. If it's untested, write characterization tests in the source language first.

---

## Concept mapping

### Error handling

| Python | Go | TypeScript |
| --- | --- | --- |
| `raise ValueError("...")` | `return fmt.Errorf("...")` / `errors.New` | `throw new Error("...")` |
| `try/except ValueError` | `if err != nil` + `errors.Is/As` | `try/catch (e)` + `instanceof` |
| Custom exception class | Custom error type with `Error()` method | Custom Error subclass |
| `finally` | `defer` | `finally` |
| Context manager (`with`) | `defer` + explicit close | `using` (TS 5.2+) or `try/finally` |

**Pitfall**: Go has no exceptions — don't translate `try/except` into panic/recover. Return errors. TS `throw` in async code rejects the promise — Go goroutines panic crashes the process.

### Async / concurrency

| Python | Go | TypeScript |
| --- | --- | --- |
| `async def` / `await` | `go func()` + channels / errgroup | `async` / `await` + `Promise` |
| `asyncio.gather` | `errgroup.Group.Wait()` | `Promise.all()` |
| `asyncio.Queue` | buffered `chan` | no stdlib queue — use `Promise` chain or lib |
| `threading.Lock` | `sync.Mutex` | single-threaded — no lock needed for JS objects |
| `asyncio.create_task` | `go statement` | `void promise` or fire-and-forget |

**Pitfall**: Python `asyncio` and TS are single-threaded event loops — Go goroutines are truly parallel. Code that assumes no parallelism (shared mutable state) breaks in Go.

### Types & data structures

| Concept | Python | Go | TypeScript |
| --- | --- | --- | --- |
| Optional / nullable | `X \| None` | `*X` pointer or `value, ok` | `X \| null` / `X \| undefined` |
| Map / dict | `dict[K, V]` | `map[K]V` | `Map<K, V>` or `Record<K, V>` |
| List / slice / array | `list[T]` | `[]T` | `T[]` or `Array<T>` |
| Struct / record | `@dataclass` / pydantic / TypedDict | `struct` | `interface` / `type` |
| Enum | `enum.Enum` / `StrEnum` | `iota` const block | `enum` or union of literals |
| Interface / protocol | `Protocol` (structural) | `interface` (implicit) | `interface` (structural) |
| Generics | `Generic[T]`, `TypeVar` | `func F[T any](...)` | `function f<T>(...)` |

**Pitfall**: Python is duck-typed, Go interfaces are implicit, TS interfaces are structural. A Python `Protocol` maps most closely to a TS `interface`, not a Go interface — Go's implicit satisfaction can surprise when the method set doesn't match exactly.

### Collections operations

| Operation | Python | Go | TypeScript |
| --- | --- | --- | --- |
| Map | `list(map(f, xs))` / `[f(x) for x in xs]` | loop or `lo.Map` | `xs.map(f)` |
| Filter | `[x for x in xs if p(x)]` | loop or `lo.Filter` | `xs.filter(p)` |
| Reduce / fold | `functools.reduce(f, xs, init)` | loop with accumulator | `xs.reduce(f, init)` |
| Sort | `sorted(xs, key=...)` | `slices.SortFunc(xs, cmp)` | `xs.sort(cmp)` |
| Group by | `itertools.groupby` (sorted first!) | `lo.GroupBy` or loop | `Object.groupBy` (ES2024) or loop |

### HTTP & JSON

| | Python | Go | TypeScript |
| --- | --- | --- | --- |
| HTTP server | FastAPI/Flask/Django | `net/http` (1.22+ routing) | Express/Fastify/Hono or `node:http` |
| HTTP client | `httpx` | `net/http` client | `fetch` (global) |
| JSON decode | `json.loads` / pydantic | `json.Unmarshal` into struct | `JSON.parse` / typed via `zod` |
| JSON encode | `json.dumps` / `model_dump_json` | `json.Marshal` | `JSON.stringify` |

### Testing

| | Python | Go | TypeScript |
| --- | --- | --- | --- |
| Runner | `pytest` | `go test` | `vitest` / `jest` |
| Assertion | `assert x == y` | `if got != want { t.Errorf }` or testify | `expect(x).toBe(y)` |
| Mock | `unittest.mock` / `respx` | interface + hand-written fake | `vi.fn()` / `jest.mock` |
| Table-driven | parametrize | `t.Run` subtests | `it.each` |
| Fixture / setup | `conftest.py` fixtures | `TestMain` / helper funcs | `beforeEach` / fixtures |

---

## Migration workflow

1. **Characterize**: write tests in the source language covering current behavior (including edge cases and error paths).
2. **Pick the boundary**: smallest module with a clear interface.
3. **Translate the interface first**: types, function signatures, error contracts.
4. **Translate the implementation**: one function at a time, keeping the source beside it.
5. **Port the tests**: same cases, target language's runner and assertions.
6. **Run both in parallel** (if possible): compare outputs on the same inputs.
7. **Delete the source** only when the target passes all ported tests.

## Common pitfalls

- **Mutable defaults**: Python `def f(x=[])` shares the list — Go slices and TS arrays behave similarly, but the fix differs per language.
- **Integer division**: Python `5/2 == 2.5`, Go `5/2 == 2` (int), TS `5/2 == 2.5`. Check every division.
- **Truthiness**: Python `0`, `""`, `[]` are falsy; Go has no truthiness (explicit comparison); TS has JS truthiness (same gotchas: `0`, `""`, `NaN`).
- **Null/None/nil**: TS has both `null` and `undefined`; Python only `None`; Go has `nil` for pointers/interfaces/maps/slices but NOT for structs.
- **Imports**: circular imports work differently — Go forbids them, Python allows with care, TS/ESM handles via hoisting.
- **Time & timezone**: always use UTC internally, convert at the boundary. Python `datetime` is naive by default — use `timezone.utc`.

## Related

- Language skills: `golang-core`, `golang-ecosystem`, `python-core`, `typescript-core`, `typescript-toolchain`
- `testing` — for characterization tests and porting test suites
- `refactoring` — test-first discipline during migration
