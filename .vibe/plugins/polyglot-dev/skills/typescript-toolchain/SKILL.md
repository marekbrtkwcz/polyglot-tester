---
name: typescript-toolchain
description: Load this skill for the JS/TS toolchain: building and bundling (tsc vs Vite/Rollup/esbuild/tsup, ESM/CJS/d.ts for libraries), the package ecosystem (npm/pnpm/yarn, package.json exports, semver, publishing with provenance, evaluating dependencies), and lint/format/type tooling (Biome vs ESLint+Prettier, tsconfig strictness, pre-commit hooks, CI gates that can fail).
---

# TypeScript Toolchain: Build, Packages & Quality Gates

## Build & bundling

- `tsc` for type checking and simple transpile (`tsc --noEmit` in CI; emit only for libs).
- Bundlers (Vite, Rollup, esbuild, webpack, tsup, rspack) resolve imports, transpile, and bundle for apps/libs.
- Rule of thumb: apps → bundler; libraries → `tsup`/`tsc` + `arethetypeswrong` check; never ship raw TS to consumers.

### Library packaging

- Emit ESM + CJS + `.d.ts` (tsup does all three); `exports` map with `types` first.
- Check with `arethetypeswrong` (attw) — catches broken `exports`/`types` resolution per consumer.
- Mark side-effect-free (`sideEffects: false`) so bundlers can tree-shake; keep CSS imports out unless listed.

### App bundling

- Vite for most apps (dev server + Rollup build); esbuild for speed-critical builds; webpack/rspack when ecosystem plugins are needed.
- Code-split by route; dynamic `import()` for heavy, rarely used modules.
- Source maps in production only as `hidden` (upload to error tracker, don't serve publicly) or omit.

### Declarations

- `declaration: true` + `declarationMap` for libs; `stripInternal` with `/** @internal */` for non-public API.
- Keep public types stable — d.ts is your API contract.

### Environments

- Define env vars at build time only for truly static config (`import.meta.env.MODE`, `define` in Vite); runtime config belongs to env/fetch, not build.
- Target modern output (`ES2022`+) unless you must support old browsers; let `browserslist`/Vite `build.target` handle transpile level.

---

## Package ecosystem

### Package managers

- npm: default, largest registry; pnpm: fast, disk-efficient, strict (recommended for monorepos); yarn: modern (berry) with workspaces; bun: fast runtime+pm.
- Pick one per repo; pin via `packageManager` field + corepack. Commit the lockfile.

### package.json essentials

- `name` (scoped `@org/name` for org packages), `version` (semver), `description`, `license`, `type`, `main`/`exports`/`types`.
- `exports` map is the modern entry point: define `.` with `types`, `import`, `require` conditions; keep `main` for legacy.
- `files` whitelist what gets published; `.npmignore` only when `files` isn't used; always exclude tests/src maps unless wanted.
- `scripts`: `prepublishOnly` runs build+test before publish — use it as a gate.

### Semver

- MAJOR breaking, MINOR backwards-compatible features, PATCH fixes. `^` allows minor updates; lockfile keeps you reproducible.
- 0.x.y: anything may change at any minor. Pre-1.0 libraries should move fast to 1.0 or stay clearly experimental.

### Evaluating a dependency

- Check: weekly downloads, last publish date, open issues/PRs, maintainer org, license, bundle size (bundlephobia), CVEs (osv.dev), whether it's deprecated or superseded.
- Prefer stdlib/platform APIs first (`fetch`, `crypto.randomUUID`, `structuredClone`, `Array.prototype.at`...).

### Publishing

- `npm publish --access public` for scoped; use provenance (`--provenance` in CI with OIDC) instead of long-lived tokens.
- Tag dist-tags: `latest`, `next`, `beta`; never force-overwrite a published version — publish a patch instead.

---

## Lint, format & type tooling

### Biome (recommended for new projects)

- One tool replaces ESLint + Prettier + import sorting: `biome check` (lint+format+assist), `biome check --write` to fix.
- `biome.json` at repo root; `organizeImports` on; run `biome ci` in CI (fails on any diff/error).
- Covers JS, TS, JSON, CSS; very fast, so no reason to skip in pre-commit.

### ESLint + Prettier (when already in place)

- Flat config (`eslint.config.js`); `typescript-eslint` recommended + strict configs; `eslint-plugin-import-x` or Biome assist for import order.
- Prettier for formatting only; disable conflicting rules (`eslint-config-prettier`).
- Type-aware linting needs `projectService` — enable it, the extra rules (no-floating-promises, no-misused-promises) catch real bugs.

### Type checking

- `tsc --noEmit` as a separate script and CI step — linters don't replace it.
- Strict base config; add `noUncheckedIndexedAccess` to catch missing boundary checks.

### Hooks & CI

- Pre-commit: lint-staged (or Biome directly) + husky, or plain git hooks; keep hooks fast (<10s) or people bypass them.
- CI gate must be able to fail: `biome ci`, `tsc --noEmit`, `vitest run` — not `|| true`, not continue-on-error.
- Cache node_modules and tool caches in CI (actions/cache, pnpm store) for speed.

## Related

- Skill `typescript-core` — advanced typing and Node.js runtime.
- Knowledge `javascript-typescript` — JS/TS toolchain and conventions: package managers, Biome linting, tsconfig strictness, everyday commands.
