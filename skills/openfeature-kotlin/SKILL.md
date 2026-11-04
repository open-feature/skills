---
name: openfeature-kotlin
description: 'OpenFeature in Kotlin (dev.openfeature:kotlin-sdk) for Android and Kotlin Multiplatform apps: provider registration with coroutines, global evaluation context and reconciliation, synchronous evaluation, status and event flows, hooks, tracking, shutdown, and test providers. Use whenever Kotlin code imports dev.openfeature.kotlin.sdk (or the pre-0.6 dev.openfeature.sdk), or when adding, reviewing, debugging, or testing feature flags in an Android, KMP, or Kotlin desktop client app that uses OpenFeature. Also use on "OpenFeatureAPI.setProviderAndWait", "setEvaluationContext", "ImmutableContext", "getBooleanValue", "statusFlow", "OpenFeatureProviderEvents". This is the static-context (client) SDK; for JVM servers in Kotlin or Java (Spring, Ktor), use the Java SDK and the openfeature-java skill instead. Pair with the openfeature skill for concepts. Vendor-neutral; defer to a provider skill for provider packages and configuration.'
---

# OpenFeature in Kotlin

Language mechanics only. Concepts and cross-SDK behavior live in the `openfeature` skill; load it
for context levels, hook ordering, events, error codes, and testing strategy. When writing code,
check the SDK page below for anything not covered here; the SDK is pre-1.0 and its API changes
between releases. Conceptual questions rarely need a fetch.

## Package and platforms

- Artifact `dev.openfeature:kotlin-sdk`, package `dev.openfeature.kotlin.sdk`. Before 0.6.0 the
  artifact was `android-sdk` and the package `dev.openfeature.sdk`; update both when upgrading.
- Targets: Android (SDK 21+), JVM (JDK 11+), Linux x64 and iOS native, and JavaScript. No Wasm.
- It follows the static-context paradigm: one global context per app, reconciled by the provider.
  It is not meant for servers. A Kotlin backend uses the Java SDK (`dev.openfeature:sdk`), which
  accepts context per evaluation.

## Registration and status

- `OpenFeatureAPI` is the global instance. `setProviderAndWait(provider, initialContext,
  dispatcher)` suspends until initialization ends; call it from a coroutine
  (`lifecycleScope.launch`, `viewModelScope.launch`, or `runBlocking` in tests).
  `setProvider(provider, dispatcher, initialContext)` returns at once. The two put
  `initialContext` and `dispatcher` in different positions, so pass them by name.
- Neither call throws on initialization failure. The failure becomes an `OpenFeatureStatus.Error`
  (or `Fatal`) status, so check `OpenFeatureAPI.getStatus()` after `setProviderAndWait`, or collect
  `statusFlow`, instead of wrapping the call in `try`/`catch`.
- Pass the startup context as `initialContext` so the provider fetches once, rather than calling
  `setEvaluationContext` right after.
- Status is a `Flow<OpenFeatureStatus>` (`OpenFeatureAPI.statusFlow`, also on each client):
  `NotReady`, `Ready`, `Error`, `Fatal`, `Stale`, `Reconciling`. It replays the latest value and
  skips duplicates, so a late collector still sees the current state. Collect it in a lifecycle
  scope to gate UI on readiness.
- Domains are not supported yet. Each API instance holds one provider; `getClient(name)` sets
  client metadata only and does not select a provider. For separate state, the experimental
  `createOpenFeatureAPIInstance()` (opt in to `@ExperimentalIsolatedApi`) builds an isolated
  instance. One provider object cannot be bound to two instances.

## Context

- Context is global only: no per-call context argument. Build it with
  `ImmutableContext(targetingKey = user.id, attributes = mapOf("plan" to Value.String("pro")))`.
  Attribute values are `Value` subtypes (`Value.String`, `Value.Integer`, `Value.Boolean`, ...).
- On login, logout, or a profile change, call `setEvaluationContextAndWait(ctx)` from a coroutine
  when the next screen depends on the new values. `setEvaluationContext(ctx)` returns at once.
  Both set `Reconciling` until the provider's `onContextSet` finishes, then `Ready` or `Error`.
- Evaluations made during reconciliation still run and may return values for the old context.

## Evaluation

- Evaluation is synchronous and non-suspending: `client.getBooleanValue(key, default)`, plus
  `getStringValue`, `getIntegerValue`, `getLongValue`, `getDoubleValue`, and `getObjectValue`
  (`Value`). Each has a `...Details` form returning `FlagEvaluationDetails` with `value`,
  `variant`, `reason`, `errorCode`, and `errorMessage`.
- Evaluation never throws. While status is `NotReady` or `Fatal`, the client skips the provider
  and returns the default with `PROVIDER_NOT_READY` or `PROVIDER_FATAL`.
- Re-evaluate when values can change: collect `statusFlow` (a return to `Ready` after
  reconciliation) or `observe()` for `ProviderConfigurationChanged`, then read the flag again. A
  value read once in `onCreate` goes stale.

## Hooks, events, tracking

- Implement `Hook<T>` and override only the stages needed: `before`, `after`, `error`,
  `finallyAfter`. Register with `OpenFeatureAPI.addHooks(listOf(...))`, `client.addHooks(...)`,
  or `FlagEvaluationOptions(hooks = listOf(...))` per call. Per-evaluation state goes in
  `HookContext.hookData`.
- `LoggingHook` ships in `dev.openfeature.kotlin.sdk.hooks`. Its default logger is a no-op, so pass
  `LoggingHook(logger = LoggerFactory.getLogger())` for platform logging. Context logging is off
  by default and skips common PII keys when enabled.
- Events are flows, not handler callbacks: `OpenFeatureAPI.observe<OpenFeatureProviderEvents.ProviderReady>()`
  or `client.observe()`, collected in a coroutine scope. The provider supplies the event flow and
  need not replay past events, so use `statusFlow`, which replays, for "is it ready now".
- `client.track(name, TrackingEventDetails(value = 99.0, structure = ImmutableStructure(...)))`.
  Context comes from the global context. An empty `name` throws `IllegalArgumentException`,
  unlike evaluation.

## Shutdown

`OpenFeatureAPI.shutdown()` suspends. It clears API hooks, cancels pending provider and context
jobs, shuts the provider down, and restores the no-op provider. It does not clear the global
evaluation context. Client hooks stay on the client objects. Call it when the app or process
ends, not on each `Activity` destroy.

## Testing

- The SDK ships no in-memory provider. Write a small test `FeatureProvider` that returns fixed
  values from a map, and register it with `runBlocking { OpenFeatureAPI.setProviderAndWait(fake) }`.
  Stubbing `Client` with MockK or Mockito skips hooks, status, and error handling.
- Cover the default path: return `FLAG_NOT_FOUND` from the fake (or leave the key out) and assert
  the code default and `errorCode`.
- `OpenFeatureAPI` is a global singleton. Call `OpenFeatureAPI.shutdown()` between tests, and
  reset context explicitly, since shutdown keeps it. For tests that run in parallel, give each its
  own `createOpenFeatureAPIInstance()` and inject the client into the code under test.

## Sources of truth

| Fact | Fetch |
|---|---|
| Syntax and features | `https://openfeature.dev/docs/reference/sdks/client/kotlin.md` |
| Static versus dynamic context | `https://openfeature.dev/docs/reference/concepts/sdk-paradigms.md` |
| Latest version | Maven Central `dev.openfeature:kotlin-sdk` |
| Multi-provider, community providers and hooks | `https://github.com/open-feature/kotlin-sdk`, `https://github.com/open-feature/kotlin-sdk-contrib` |
