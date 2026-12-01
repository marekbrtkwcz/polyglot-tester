---
name: observability
description: Load this skill when adding, standardizing, or fixing logging, metrics, tracing, or alerting in JavaScript/TypeScript, Python, or Go — structured logs, levels, redaction, correlation IDs, RED/USE metrics, dashboards, and symptom-based alerting. Once the language is known, also read the matching references/ file (go.md, python.md, ts.md) for per-language logging depth.
---
# Observability

## The three signals

- **Logs**: discrete events, structured (JSON in production), with level, timestamp, message, and context.
- **Metrics**: aggregated numbers over time — RED (rate, errors, duration) for services, USE (utilization, saturation, errors) for resources.
- **Traces**: request path across services with span IDs and a shared trace ID.

## Structured logging rules

- One log line = one JSON object in prod: `level`, `ts`, `msg`, plus structured fields (`trace_id`, `user_id`, `route`) — never interpolated strings.
- Levels: `debug` (dev only), `info` (business events), `warn` (recoverable anomalies), `error` (action needed, with stack).
- Never log secrets/PII; redact or hash identifiers at the logger boundary and test the redaction.
- Log at the decision points: request received, external call made (with latency), error caught at top level.

## Correlation

- Propagate `traceparent`/`trace-id` header end to end across async boundaries; generate at the edge if missing.
- Include the correlation ID in error responses so users can report it.

## Metrics discipline

- Counters for events, gauges for current state, histograms for latency/size — pick per use, don't default to everything.
- Bound cardinality: never put user IDs, emails, or raw URLs in label/tag values.
- Alert on symptoms (error rate, p99 latency, queue depth), not on causes you can't measure; every alert must be actionable.

## Per-language quick reference

- **JS/TS**: `pino` (fast, JSON) in Node; `console` methods map to levels in dev; OpenTelemetry SDK (`@opentelemetry/sdk-node`) for metrics+traces; browser: `navigator.sendBeacon`, Web Vitals.
- **Python**: stdlib `logging` with `dictConfig`/JSON formatter, or `structlog`; OpenTelemetry SDK (`opentelemetry-sdk`) for traces/metrics; Prometheus client for `/metrics`.
- **Go**: `log/slog` (structured by default), zap/zerolog for hot paths; OpenTelemetry Go SDK; Prometheus `client_golang`.

## Health checks

- `/health` (liveness: process up) vs `/ready` (readiness: dependencies reachable) — wire both into orchestrators.

## Per-language deep dives

The rules above apply in every language. For tool-specific logging depth, read
the file for the language in use (relative to this skill's directory):

| Language | File | Covers |
| --- | --- | --- |
| Go | `references/go.md` | log/slog in depth, structured attributes, levels, context propagation, when zap/zerolog beat stdlib |
| Python | `references/python.md` | logging module, structlog, levels, formatters/filters, correlation IDs |
| JavaScript/TypeScript | `references/ts.md` | pino vs winston, structured fields, AsyncLocalStorage correlation IDs, redaction, testing logs |

## Related

- `events-and-queues` — broker lag and DLQ metrics for queue-backed systems.
