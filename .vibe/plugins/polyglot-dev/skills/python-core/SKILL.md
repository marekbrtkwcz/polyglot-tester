---
name: python-core
description: Load this skill when working with Python beyond the basics — type hints and mypy strict (generics, TypeGuard, TypedDict, Protocols, overloads), data modeling and validation (pydantic v2 vs attrs vs dataclasses, boundary validation), and choosing libraries (evaluating PyPI packages, curated picks by category).
---

# Python Core: Typing, Data Validation & Ecosystem

## Typing — start strict, annotate outward

- Public API first, internals after. `mypy --strict` in CI once the core is annotated.
- `disallow_untyped_defs` catches missing annotations; don't silence with `Any` to make it pass.

### The everyday types

```python
from typing import Any, Optional, Union


def find(users: list[User], id: int) -> User | None: ...  # 3.10+ union syntax
```

- `list[T]`, `dict[K, V]`, `tuple[T, ...]` — builtin generics (3.9+), not `typing.List`.
- `X | None` (3.10+) over `Optional[X]`; `X | Y` over `Union`.
- `Any` only at untyped boundaries (JSON in, typed out) — every `Any` is a hole in the net.

### Narrowing

- `TypeGuard` for custom narrowing functions:

```python
from typing import TypeGuard


def is_str_list(val: list[object]) -> TypeGuard[list[str]]: ...
```

- `assert isinstance(x, str)` also narrows for mypy — fine in tests and guards.
- `cast(T, x)` when you know better than the checker — comment why.

### Structured shapes

- `TypedDict` for JSON/dict payloads: `class UserDict(TypedDict): id: int; name: str` — `total=False` for partial.
- `Protocol` for structural typing (duck typing with a contract):

```python
from typing import Protocol


class SupportsClose(Protocol):
    def close(self) -> None: ...
```

- `@overload` for functions whose return type depends on argument types.
- `TypeAlias` (3.12) or plain assignment for long type expressions.

### Generics

```python
from typing import Generic, TypeVar

T = TypeVar("T")


class Stack(Generic[T]):
    def push(self, item: T) -> None: ...
    def pop(self) -> T: ...
```

- Constrain with `TypeVar("T", bound=Comparable)` or `TypeVar("T", int, str)`.
- Prefer generics over `Any` when types relate.

### Config (pyproject)

```toml
[tool.mypy]
strict = true
warn_unused_ignores = true
plugins = ["pydantic.mypy"]  # if using pydantic
```

Rule: types are documentation that the compiler checks — `mypy --strict` in CI turns them into a contract.

---

## Data modeling & validation

### Choose the model

| Tool | When |
| --- | --- |
| `@dataclass` | Internal value objects, no validation needed |
| **pydantic** (v2) | Boundary data: API payloads, config, env — validation + parsing + JSON schema |
| attrs | Performance-sensitive models, `slots` by default, mature ecosystem |
| TypedDict / NamedTuple | JSON-shaped dicts / lightweight records |

### pydantic v2 essentials

```python
from pydantic import BaseModel, Field, EmailStr, field_validator


class Signup(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12)
    age: int = Field(ge=18)

    @field_validator("password")
    @classmethod
    def no_common(cls, v: str) -> str:
        if v.lower() in {"password", "123456789012"}:
            raise ValueError("too common")
        return v


user = Signup.model_validate(payload)  # raises ValidationError with all errors
json_str = user.model_dump_json()
```

- Validate **at the boundary** (input, config, env via `BaseSettings`/pydantic-settings), trust inside.
- `model_validate` on dicts, `model_validate_json` on raw JSON; catch `ValidationError` and map to 400 with field errors.
- `model_config = ConfigDict(strict=True)` when you want no coercion (`"1"` → int rejected).

### Structural typing: Protocol

```python
from typing import Protocol


class Repository(Protocol):
    def get(self, id: int) -> User | None: ...
    def save(self, user: User) -> None: ...
```

- "Accept interfaces, return concrete" — code against the Protocol, instantiate the real class.

### Enums & literals

- `enum.Enum`/`StrEnum` (3.11+) for closed sets — better than magic strings (typed, exhaustiveness-checkable).
- `Literal["a", "b"]` for small fixed sets in signatures.

### Rules

- One validation layer, at the edge; internal functions can assume valid data.
- Never validate the same thing twice (framework + handler) — pick the layer.
- Error messages for humans: which field, what constraint, what was received.

---

## Ecosystem & library selection

### Evaluating a PyPI package

1. **Maintenance**: last release date, commit activity, issue response time on GitHub.
2. **Adoption**: dependents (libraries.io / PyPI stats), downloads trend.
3. **Quality signals**: typed (py.typed), tests in CI, `ruff`/`mypy` clean, changelog, license (MIT/Apache/BSD).
4. **Size of dependency tree**: `uv pip tree` / `pipdeptree` after adding — a small tree is a feature.
5. **Security**: `pip-audit` after adding; check for known CVEs.
6. Stdlib first: check what 3.12+ already covers before adding anything.

### Curated picks by category

- **HTTP client**: `httpx` (sync+async, HTTP/2) — over `requests` for new code.
- **CLI**: `typer` (type-hint based, great DX) or `click`; stdlib `argparse` for zero-dep scripts.
- **Config/settings**: `pydantic-settings` (env + files + validation).
- **Data validation**: `pydantic` v2.
- **Data processing**: `polars` (fast DataFrames) over pandas for new analytics; `pandas` when ecosystem matters.
- **Testing**: `pytest`, `pytest-asyncio`, `respx` (httpx mocking), `hypothesis`, `mutmut`.
- **HTTP mocking**: `respx` (httpx), `responses` (requests).
- **Templating**: Jinja2 (autoescape on).
- **Task queue**: `celery`, `arq`, `dramatiq`.
- **Utils**: `more-itertools`, `python-dateutil` (careful), `rich` (CLI output), `tenacity` (retry), `cachetools`.
- **Date/time**: stdlib `datetime`/`zoneinfo` — avoid `pytz`.
- **Serialization**: stdlib `json`; `orjson` for speed; msgpack via `msgpack` when needed.

### Dependency hygiene

- Lock everything: `uv.lock` or `requirements.txt` with hashes; CI installs with `--require-hashes` / `uv sync --locked`.
- One new dependency per PR with the reason written; review its tree.
- `pip-audit` + `bandit` in CI as recurring gates.
- Awesome-python lists for vetted options by category.

## Related

- Knowledge `python` — Python toolchain and conventions: uv/venv, pyproject.toml, pytest, ruff, mypy, everyday commands.
