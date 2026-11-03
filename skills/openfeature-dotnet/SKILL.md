---
name: openfeature-dotnet
description: 'OpenFeature in .NET and C# (the OpenFeature NuGet package): provider registration with SetProviderAsync, provider status and init failures, async evaluation, clients and domains, context merging, AsyncLocal transaction context, hooks, events, tracking, shutdown, the OpenFeature.Hosting dependency injection integration for ASP.NET Core, and testing with InMemoryProvider. Use whenever C# code has `using OpenFeature`, or when adding, reviewing, debugging, or testing feature flags in an ASP.NET Core, worker, or console app that uses OpenFeature. Also use on "Api.Instance", "SetProviderAsync", "GetBooleanValueAsync", "GetBooleanDetailsAsync", "IFeatureClient", "FeatureClient", "AddOpenFeature", "InMemoryProvider", "AsyncLocalTransactionContextPropagator". Pair with the openfeature skill for concepts. Vendor-neutral; defer to a provider skill for provider packages and configuration.'
---

# OpenFeature in .NET

Language mechanics only. Concepts and cross-SDK behavior live in the `openfeature` skill; load it
for context levels, hook ordering, events, error codes, and testing strategy. When writing code,
check the SDK page below for anything not covered here; the API changes between releases.
Conceptual questions rarely need a fetch.

## Packages

| Package | Use |
|---|---|
| `OpenFeature` | The SDK. Targets .NET 8+, .NET Framework 4.6.2+, and .NET Standard 2.0. |
| `OpenFeature.Hosting` | Dependency injection and host lifecycle (`AddOpenFeature`). Experimental. Replaces the deprecated `OpenFeature.DependencyInjection`. |
| `OpenFeature.Providers.MultiProvider` | Multi-provider. Experimental. |

## Registration and status

- `await Api.Instance.SetProviderAsync(provider)` waits for initialization but does not throw
  when it fails. It sets the provider status to `Error` (or `Fatal` for `ProviderFatalException`)
  and emits `ProviderError`. The SDK docs wrap it in `try/catch`; that catch only sees argument
  errors. To act on a failed start, check `client.ProviderStatus` after the await, or add a
  `ProviderEventTypes.ProviderError` handler before setting the provider.
- Domains: `SetProviderAsync(domain, provider)` and `Api.Instance.GetClient(domain)`. The first
  parameter of `GetClient` is the domain.
- While the status is `NotReady` or `Fatal`, the client skips the provider and returns the default
  with `PROVIDER_NOT_READY` or `PROVIDER_FATAL`.
- Shutdown is `await Api.Instance.ShutdownAsync()`. It shuts down providers and resets the API:
  context, hooks, handlers, transaction context propagator, and providers.

## Evaluation

- Every evaluation is async: `await client.GetBooleanValueAsync(key, defaultValue, context?,
  options?, cancellationToken)`. Types are `Boolean`, `String`, `Integer` (`int`), `Double`, and
  `Object` (returns `Value`). Each has a `Get<Type>DetailsAsync` form returning
  `FlagEvaluationDetails<T>` with `ErrorType`, `Reason`, `Variant`, and `ErrorMessage`.
- Evaluation does not throw on provider errors; it returns the default. Use the details form to
  find out why a flag is stuck on its default.
- Per-call hooks go in `new FlagEvaluationOptions(hook)`.

## Context

- Build context with `EvaluationContext.Builder().SetTargetingKey(userId).Set("plan", plan).Build()`.
- Merge order in .NET is API, client, transaction, invocation, then `before` hooks. Transaction
  context overrides client context here, unlike the specification's order. The merge is
  top-level only: a nested `Structure` replaces the earlier one rather than merging.
- Transaction context needs a propagator. Call
  `Api.Instance.SetTransactionContextPropagator(new AsyncLocalTransactionContextPropagator())`
  once at startup; the default propagator stores nothing. Then in ASP.NET Core middleware call
  `Api.Instance.SetTransactionContext(ctx)` before `await next(httpContext)`. `AsyncLocal` flows
  into code awaited after the set, not back out to callers, so setting it inside a helper the
  middleware awaits does not reach the handler.

## Dependency injection (OpenFeature.Hosting)

- `builder.Services.AddOpenFeature(b => b.AddProvider(sp => new MyProvider()))`, or
  `AddInMemoryProvider()`, `AddHook<THook>()`, `AddHandler(type, handler)`, and
  `AddContext((ctx, sp) => ...)`. A hosted service initializes providers at startup and shuts
  them down on exit.
- Since 2.14 it registers an isolated `Api` instance in the container, not `Api.Instance`. Inject
  `IFeatureClient` (scoped; `[FromKeyedServices("domain")]` for a domain) or `Api`. Code that
  calls `Api.Instance.GetClient()` in a Hosting app evaluates against the no-op provider and
  always gets defaults.
- `AddContext` runs per scope and becomes the injected client's context, so it can read the
  current request through `IHttpContextAccessor`. That is the DI-friendly alternative to
  transaction context. For transaction context with Hosting, set the propagator and the context
  on the injected `Api`.

## Hooks, events, tracking

- Derive from `Hook` and override `BeforeAsync`, `AfterAsync`, `ErrorAsync`, or `FinallyAsync`
  (all return `ValueTask`). `LoggingHook` (Microsoft.Extensions.Logging), `MetricsHook`, and
  `TraceEnricherHook` ship in `OpenFeature.Hooks`.
- Handlers are `EventHandlerDelegate` (`void (ProviderEventPayload?)`):
  `Api.Instance.AddHandler(ProviderEventTypes.ProviderReady, handler)` or `client.AddHandler`.
  Client handlers run immediately when the provider is already in the matching state. API-level
  handlers only do that for the default provider, so register them before `SetProviderAsync`.
- `client.Track(name, context?, TrackingEventDetails.Builder().SetValue(9.99).Set("currency",
  "USD").Build())` is synchronous. It throws `ArgumentException` on a null or blank name, lets
  provider exceptions propagate, and merges only API, client, and invocation context (no
  transaction context), so pass request attributes as invocation context.

## Testing

Strategy and the cases worth covering are in the `openfeature` skill's testing reference.

- Use `InMemoryProvider` (`OpenFeature.Providers.Memory`) with
  `new Dictionary<string, Flag> { ["new-checkout"] = new Flag<bool>(new() { ["on"] = true,
  ["off"] = false }, "off") }`. `Flag<T>` also takes a `contextEvaluator`, `flagMetadata`, and
  `disabled`. `await provider.UpdateFlagsAsync(flags)` swaps the set and emits
  `ProviderConfigurationChanged`. A missing key returns the default with `FlagNotFound`; a value
  type that doesn't match the method returns `TypeMismatch`.
- Don't mock `IFeatureClient` or `FeatureClient` for code that evaluates flags: a mock skips
  context merging, hooks, and the default path. Stubbing your own per-flag accessor is fine.
- `Api.Instance` is process-wide, and xUnit runs test classes in parallel by default. Tests that
  set providers on it race. Either inject `IFeatureClient` into the code under test and build it
  per test from `OpenFeatureFactory.CreateIsolated()` (`OpenFeature.Isolated`; experimental, so
  suppress diagnostic `OFISO001` on .NET 8+), or put those tests in one non-parallel collection
  and call `await Api.Instance.ShutdownAsync()` between them. A provider instance can only be
  bound to one API instance, so create a provider per test.

## Sources of truth

| Fact | Fetch |
|---|---|
| Syntax, features, Hosting | `https://openfeature.dev/docs/reference/sdks/server/dotnet.md` |
| Latest versions | `dotnet package search OpenFeature --exact-match` (likewise `OpenFeature.Hosting`) |
| Hooks (OpenTelemetry and others), community providers | `https://github.com/open-feature/dotnet-sdk-contrib` |
