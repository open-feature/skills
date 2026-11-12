---
name: openfeature-java
description: 'OpenFeature in Java and other JVM languages (dev.openfeature:sdk): provider registration, clients and domains, typed evaluation methods, evaluation context and ThreadLocal transaction context, hooks, events, tracking, shutdown, the in-memory provider, and the JUnit extension. Use whenever Java or Kotlin server code imports dev.openfeature.sdk, or calls OpenFeatureAPI, Client, or getBooleanValue, or when adding, reviewing, debugging, or testing feature flags in a Spring Boot, Dropwizard, Quarkus, Micronaut, or plain Java service that uses OpenFeature. Also use on "OpenFeatureAPI.getInstance", "setProviderAndWait", "getBooleanDetails", "ImmutableContext", "ThreadLocalTransactionContextPropagator", "InMemoryProvider", and on flags or transaction context lost inside "CompletableFuture", "@Async", or executor work. Not for the Kotlin or Android client SDK. Pair with the openfeature skill for concepts. Vendor-neutral; defer to a provider skill for provider packages and configuration.'
---

# OpenFeature in Java

Language mechanics only. Concepts and cross-SDK behavior live in the `openfeature` skill; load it
for context levels, hook ordering, events, error codes, and testing strategy. When writing code,
check the relevant SDK page below for anything not covered here; the API changes between
releases. Conceptual questions rarely need a fetch.

The artifact is `dev.openfeature:sdk`, which requires Java 11 or later. This is the server
(dynamic context) SDK. Android and Kotlin Multiplatform apps use the separate Kotlin client SDK.

## Registration and clients

- `OpenFeatureAPI.getInstance()` returns the global singleton. In Spring, expose it as a `@Bean`
  and register the provider there, once; don't call `setProvider` per request.
- `setProvider(provider)` returns before initialization finishes.
  `setProviderAndWait(provider)` blocks and throws `OpenFeatureError` when initialization fails.
  Catch it and decide whether startup continues on defaults. Both take a domain as the first
  argument: `setProviderAndWait("payments", provider)`.
- Clients come from `api.getClient()` or `api.getClient(domain)`. They are cheap; inject the
  `Client` rather than holding the API everywhere.
- Shutdown is `api.shutdown()`. It shuts down providers and resets the API: providers, hooks,
  handlers, global context, and the propagator. Call it from a shutdown hook or a Spring
  `@PreDestroy` / `destroyMethod`.

## Evaluation

- Typed methods: `getBooleanValue`, `getStringValue`, `getIntegerValue`, `getLongValue`,
  `getDoubleValue`, `getObjectValue` (returns `Value`). Each has a `get<Type>Details` form that
  returns `FlagEvaluationDetails<T>` with reason, variant, error code, and flag metadata.
- Arguments are `(key, default)`, `(key, default, ctx)`, or `(key, default, ctx, options)`.
  `FlagEvaluationOptions.builder().hook(...).hookHints(...)` supplies per-call hooks and hints.
- Evaluation never throws. On error the value is the default, and `getBooleanDetails` shows
  `getErrorCode()` and `getErrorMessage()`. Wrapping calls in `try`/`catch` adds nothing.
- Before the provider is ready, or once it is fatal, the client skips the provider and returns
  the default with `PROVIDER_NOT_READY` or `PROVIDER_FATAL`.

## Context

- Build context with `new ImmutableContext(targetingKey, attributes)`, where attributes are
  `Map<String, Value>` (`new Value("eu")`, `new Value(42)`). `MutableContext` has `add(...)`
  setters for incremental building; prefer `ImmutableContext` for anything shared across threads.
- Context merges by top-level key for evaluation: a nested `Structure` in a later level replaces
  the earlier one rather than merging into it. Put attributes that change together at the top level.
- Transaction context needs a propagator; the default is a no-op that drops it silently.
  Register `api.setTransactionContextPropagator(new ThreadLocalTransactionContextPropagator())`
  once, then call `api.setTransactionContext(ctx)` in a servlet filter or Spring
  `HandlerInterceptor`, with `targetingKey` in that context.
- The ThreadLocal propagator is per thread. Request threads are pooled, so reset the
  transaction context in a `finally` block (or `afterCompletion`), or the next request on that
  thread evaluates with the previous user. It does not follow work handed to an executor,
  `CompletableFuture`, `@Async`, or a reactive (WebFlux) pipeline; pass invocation context there
  or implement `TransactionContextPropagator` for that runtime.

## Hooks, events, tracking

- Implement `Hook<T>` (or `BooleanHook`, `StringHook`, and the other typed hooks). Every stage
  has a default no-op: `before` (returns `Optional<EvaluationContext>`), `after`, `error`,
  `finallyAfter`. Keep per-evaluation state in `ctx.getHookData()`, not in hook fields; one
  hook instance serves concurrent evaluations.
- `dev.openfeature.sdk.hooks.logging.LoggingHook` logs through SLF4J;
  `new LoggingHook(true)` includes the evaluation context.
- Handlers: `client.onProviderReady(handler)` runs immediately when the provider is already
  ready. API-level handlers (`api.onProviderReady`, `api.on(event, handler)`) do not, so register
  them before setting the provider or check `client.getProviderState()`.
- `client.track(name)`, with optional `EvaluationContext` and
  `new MutableTrackingEventDetails(value).add(key, v)`. Unlike evaluation, `track` throws on a
  null or empty event name, and provider exceptions propagate.

## Testing

Strategy and the cases worth covering are in the `openfeature` skill's testing reference.

- Use `InMemoryProvider` from `dev.openfeature.sdk.providers.memory`, not a Mockito mock of
  `Client`: a mock skips context merging, hooks, and the default-on-error path. Flags are
  `Flag.builder().variant("on", true).variant("off", false).defaultVariant("on").build()` in a
  `Map<String, Flag<?>>`; `updateFlags` and `updateFlag` change them mid-test and emit
  `PROVIDER_CONFIGURATION_CHANGED`.
- Register with `setProviderAndWait` before evaluating, and call `api.shutdown()` in
  `@AfterEach` to reset hooks, handlers, and context between tests.
- The JUnit 5 extension (`dev.openfeature.contrib.tools:junitopenfeature`) sets flags with
  `@Flag(name = "...", value = "...")` on a test or class. It is not built for parallel tests.
- Parallel tests: give each test its own domain (`setProviderAndWait(domain, provider)`,
  `getClient(domain)`) with the code under test taking the `Client`, or use
  `OpenFeatureAPI.createIsolated()` (experimental) for fully separate API state. A provider
  instance binds to one API instance; registering it with a second throws
  `IllegalStateException`, so create a provider per isolated API.

## Sources of truth

| Fact | Fetch |
|---|---|
| SDK syntax and features | `https://openfeature.dev/docs/reference/sdks/server/java.md` |
| Spring Boot and Dropwizard setup | `https://openfeature.dev/docs/tutorials/getting-started/java/spring-boot.md`, `https://openfeature.dev/docs/tutorials/getting-started/java/dropwizard.md` |
| Latest version | `https://central.sonatype.com/artifact/dev.openfeature/sdk` |
| Hooks (OpenTelemetry and others), JUnit extension, community providers | `https://github.com/open-feature/java-sdk-contrib` |
