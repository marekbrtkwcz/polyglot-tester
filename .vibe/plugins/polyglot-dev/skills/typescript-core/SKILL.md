---
name: typescript-core
description: Load this skill for advanced TypeScript typing (strict tsconfig, generics, utility types, type guards, branded types, discriminated unions, avoiding `any`) and Node.js-specific development in TS (runtime versions, ESM/CJS, streams/buffers, CLI tools, env validation, graceful shutdown).
---

# TypeScript Core: Advanced Typing & Node.js Runtime

## Strictness baseline

- `strict: true` always; add `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, and `noImplicitOverride` when the codebase is ready.
- `verbatimModuleSyntax: true` to make type-only imports explicit.
- Never silence the compiler with `as any` or `@ts-expect-error` without a comment explaining why.

## Generics

- Constrain generics: `<T extends object>` or `<K extends string>` instead of unconstrained `<T>`.
- Prefer generic functions over generic classes unless state is involved.
- Use `infer` in conditional types for extracting types: `type Awaited<T> = T extends Promise<infer U> ? U : T`.

## Utility types

- `Partial`, `Required`, `Readonly`, `Pick`, `Omit`, `Record`, `Exclude`, `Extract`, `NonNullable`, `ReturnType`, `Parameters`.
- Write your own when needed: `type DeepReadonly<T> = { readonly [K in keyof T]: ... }`.

## Type narrowing

- Discriminated unions: `{ kind: 'a', ... } | { kind: 'b', ... }` — switch on the discriminant.
- Type guards: `function isUser(x: unknown): x is User { ... }`; `Array.filter(isUser)` narrows automatically.
- `in` operator and `typeof` for primitives; `instanceof` only for classes you control (breaks across realms/versions).

## Nominal (branded) types

```ts
type UserId = string & { readonly __brand: 'UserId' };

function makeUserId(id: string): UserId { return id as UserId; }
```

Prevents mixing up `UserId` and `OrderId` at compile time.

## Function typing

- `type Fn = (a: string) => number` over interfaces with call signatures when simple.
- `overload` signatures for functions with several call shapes; implementation signature stays loose.
- `satisfies` (TS 4.9+) to check a value against a type without widening it: `const cfg = { ... } satisfies Config;`.

## Escape hatches

- `unknown` + narrowing beats `any`; `any` disables checking for everything it touches.
- For untyped third-party code, write a minimal `.d.ts` instead of `any`.

---

## Node.js runtime

### Versions & modules

- Use current LTS; check `engines` and CI matrix against supported versions (nodejs.org release schedule).
- ESM (`type: module`) for new projects; know the interop pitfalls: `__dirname` doesn't exist in ESM (`import.meta.url` + `fileURLToPath`), `require` of ESM needs Node 22+/flag.
- In ESM, import file extensions explicitly (`./foo.js` even when the source is `./foo.ts` under ts-node/tsx conventions).

### Streams & buffers

- Stream big data: `fs.createReadStream` → `pipeline` → `createWriteStream`; never `readFileSync` on large files on hot paths.
- `Buffer` for binary; `StringDecoder` for chunked text; avoid `buf.toString()` splitting multibyte chars mid-chunk.

### CLI tools

- argv parsing: `node:util` `parseArgs` for simple flags; `commander`/`yargs`/`cac` for full CLIs.
- stdout for output, stderr for diagnostics; exit codes: 0 ok, 1 generic error, 2 usage error. Test exit codes and stdout content.

### Config & env

- `process.env` with validation at startup (zod schema) — fail fast on missing/invalid env, don't discover at runtime.
- 12-factor: config in env, secrets out of code; `.env` only locally (dotenv), never committed.

### Process lifecycle

- Handle `SIGTERM`/`SIGINT`: stop accepting work, close servers (`server.close()`), drain queues, then exit; set a forced-exit timeout.
- `process.on('uncaughtException'/'unhandledRejection')` to log, then exit non-zero.
- `node --watch` for local dev; `tsx`/`ts-node` for running TS directly (not for production).

## Related

- Skill `typescript-toolchain` — building/bundling, package ecosystem, lint/format/type tooling.
- Knowledge `javascript-typescript` — JS/TS toolchain and conventions: package managers, Biome linting, tsconfig strictness, everyday commands.
