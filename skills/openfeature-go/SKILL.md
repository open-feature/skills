---
name: openfeature-go
description: 'OpenFeature in Go (github.com/open-feature/go-sdk): provider registration, clients and domains, evaluation method families, context.Context and transaction context, hooks, events, tracking, shutdown, and the parallel-safe test provider. Use whenever Go code imports github.com/open-feature/go-sdk, or when adding, reviewing, debugging, or testing feature flags in a Go service or CLI that uses OpenFeature. Also use on "SetProviderAndWait", "NewDefaultClient", "client.Boolean", "BooleanValueDetails", "memprovider". Pair with the openfeature skill for concepts. Vendor-neutral; defer to a provider skill for provider packages and configuration.'
---

# OpenFeature in Go

Language mechanics only. Concepts and cross-SDK behavior live in the `openfeature` skill; load it
for context levels, hook ordering, events, error codes, and testing strategy. When writing code, check the
relevant SDK page below for anything not covered here; the API changes between releases.
Conceptual questions rarely need a fetch.

## Registration and clients

- `openfeature.SetProvider(p)` returns before initialization finishes.
  `openfeature.SetProviderAndWait(p)` blocks and returns the initialization error. Check it.
- Domains: `openfeature.SetNamedProvider(domain, p)` and `SetNamedProviderAndWait`. Clients come
  from `openfeature.NewDefaultClient()` or `openfeature.NewClient(domain)`.
- Shutdown is `openfeature.Shutdown()`. Defer it in `main`.

## Evaluation method families

Each flag type has three forms. All take `ctx context.Context` first, then flag key, default,
`openfeature.EvaluationContext`, and variadic options such as `openfeature.WithHooks(...)`.

| Form | Returns | Notes |
|---|---|---|
| `client.Boolean(...)` | `bool` | No error value. Matches the never-fails model. |
| `client.BooleanValue(...)` | `(bool, error)` | The value is still the default on error. Returning early on `err` without using the value is fine; ignoring the value and substituting a different fallback is a bug. |
| `client.BooleanValueDetails(...)` | `(BooleanEvaluationDetails, error)` | Reason, variant, error code, flag metadata. |

The same pattern applies to `String`, `Int`, `Float`, and `Object`. Prefer `client.Boolean` when the
error is not used, and `BooleanValueDetails` when diagnosing; when reviewing code that discards
or overrides the result of `BooleanValue`, recommend one of them.

## Context

- Build context with `openfeature.NewEvaluationContext(targetingKey, attributes)` or
  `NewTargetlessEvaluationContext(attributes)`. Pass `openfeature.EvaluationContext{}` when empty.
- Transaction context rides on `context.Context`; no propagator registration is needed. Set it in
  middleware with `openfeature.WithTransactionContext(ctx, evalCtx)`, extend it with
  `MergeTransactionContext`, and pass that `ctx` to evaluations.
- A `context.Background()` at the call site drops the transaction context. Thread the request `ctx`.

## Hooks, events, tracking

- Embed `openfeature.UnimplementedHook` and override the stages needed.
- A logging hook ships in the `hooks` package (`hooks.NewLoggingHook`), built on `log/slog`.
- `AddHandler` takes a pointer to the callback; keep the variable to call `RemoveHandler` later.
- `client.Track(ctx, name, evalCtx, openfeature.NewTrackingEventDetails(value).Add(k, v))`.

## Testing

- `memprovider.NewInMemoryProvider(map[string]memprovider.InMemoryFlag{...})` for fixed flags.
- `NewTestProvider()` from `github.com/open-feature/go-sdk/openfeature/testing` scopes flags per
  test and is safe with `t.Parallel()`. Its package is named `testing`, so import it under an
  alias such as `oftesting` next to the standard library. Register it once for the package, in
  `TestMain` or before the subtests start, with `openfeature.SetProviderAndWait`. Inside each
  subtest call only `provider.UsingFlags(t, flags)`; given a `testing.TB`, it registers its own
  cleanup through `t.Cleanup`. Calling `SetProvider` or
  `Shutdown` inside parallel subtests races on the global provider and reintroduces the flakiness.
  Evaluations in another goroutine must use the `context.Context` that `UsingFlags` returns.
- Interface mocks exist behind the `testtools` build tag. They target hook and provider authors;
  application tests should use the providers above.

## Sources of truth

| Fact | Fetch |
|---|---|
| Syntax and features | `https://openfeature.dev/docs/reference/sdks/server/go.md` |
| API reference | `https://pkg.go.dev/github.com/open-feature/go-sdk/openfeature` |
| Latest version | `go list -m -versions github.com/open-feature/go-sdk` |
| Hooks (OpenTelemetry and others), community providers | `https://github.com/open-feature/go-sdk-contrib` |
