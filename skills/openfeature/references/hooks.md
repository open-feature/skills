# Hooks

Hooks attach behavior to the flag evaluation lifecycle without touching call sites.

## Stages

| Stage | Runs | Receives | Notes |
|---|---|---|---|
| `before` | Before resolution | Hook context, hints | Server SDKs: may return context to merge. Client SDKs: no return value. |
| `after` | After successful resolution | Hook context, evaluation details, hints | Skipped on error. |
| `error` | On an error in `before`, resolution, or `after` | Hook context, error, hints | |
| `finally` | Always, last | Hook context, evaluation details, hints | Named `finallyAfter` where `finally` is reserved. |

A hook implements at least one stage. Hook context carries the flag key, flag type, default
value, merged evaluation context, client metadata, and provider metadata.

## Registration and ordering

Hooks register at four levels: API (all evaluations), client, invocation (evaluation options),
and provider (supplied by the provider itself). `before` runs API, client, invocation, provider.
Within a level, `before` hooks run in the order they were added. `after`, `error`, and `finally`
run as a stack: provider, invocation, client, API, and within each level in reverse order of
addition.

## Error semantics

- An error in a `before` or `after` hook stops the remaining hooks in that stage, runs `error`
  hooks, and the evaluation returns the default value.
- Errors in `error` and `finally` hooks do not stop the remaining hooks.
- Hooks never cause the evaluation call to throw.

## Hook data and hints

Hook data is mutable state private to one hook instance for one evaluation, created before the
first stage and passed to each later stage. Use it to carry a span or a start time from
`before` to `finally`; do not store per-evaluation state on the hook instance, which is shared
across concurrent evaluations. Hook hints are immutable values the caller passes through
evaluation options to configure hook behavior for one call.

## Uses

| Need | Approach |
|---|---|
| Telemetry | Prefer the published OpenTelemetry hooks for the SDK (see the ecosystem page) over a custom hook. They emit a `feature_flag.evaluation` event or span with the OpenTelemetry feature-flag semantic conventions. Span-event hooks need an active span. |
| Debugging | Most SDKs ship a logging hook that records each stage, context included on request. Register it at the API level in development, or per invocation to inspect one flag. |
| Context enrichment | A `before` hook returning extra context (server SDKs). Prefer transaction context when the data is per-request. |
| Validation | An `after` hook that checks the resolved value and throws to force the default. |
| Custom metrics or audit | `finally`, which sees both successes and failures. |

## Recommended practice

- Keep hooks fast and non-blocking. They run inline with every evaluation.
- Flag values and context can hold sensitive data. Use the hook's options to exclude them from
  telemetry and logs.
- Register application-wide hooks once, next to provider registration.

Source: [hooks](https://openfeature.dev/specification/sections/hooks), [telemetry hook guidance](https://openfeature.dev/specification/appendix-D), and the
[logging hook](https://openfeature.dev/specification/appendix-A#logging-hook).
