---
name: openfeature-swift
description: 'OpenFeature in Swift for iOS, macOS, watchOS, and tvOS apps (github.com/open-feature/swift-sdk): provider registration and readiness, global evaluation context, typed evaluation, Combine events in SwiftUI and UIKit, hooks, tracking, shutdown, and testing with InMemoryProvider. Use whenever Swift code has `import OpenFeature`, or when adding, reviewing, debugging, or testing feature flags in an iOS or macOS app that uses OpenFeature. Also use on "OpenFeatureAPI.shared", "setProviderAndWait", "setEvaluationContextAndWait", "getBooleanValue", "getBooleanDetails", "ImmutableContext", "observe()", "ProviderEvent", "InMemoryProvider". Pair with the openfeature skill for concepts. Vendor-neutral; defer to a provider skill for provider packages and configuration. Not for the Kotlin or Android SDK.'
---

# OpenFeature in Swift

Language mechanics only. Concepts and cross-SDK behavior live in the `openfeature` skill; load it
for the static-context paradigm, hook ordering, events, error codes, and testing strategy. When
writing code, check the SDK page below for anything not covered here; the SDK is pre-1.0
(lifecycle alpha) and its API changes between releases. Conceptual questions rarely need a fetch.

## Install

- Swift Package Manager: `.package(url: "https://github.com/open-feature/swift-sdk.git", from: "<version>")`
  and `.product(name: "OpenFeature", package: "swift-sdk")`. Check the latest release before
  pinning. Requires iOS 15, macOS 12, watchOS 8, or tvOS 15.
- The `OpenFeature` product has no third-party dependencies. `OpenFeatureSwiftLog` is an optional
  second product that bridges to swift-log.

## Registration and readiness

- `OpenFeatureAPI.shared` is the singleton. Register once at app launch, for example in the
  `App` initializer or `application(_:didFinishLaunchingWithOptions:)`.
- `setProvider(provider:)` returns immediately. `await setProviderAndWait(provider:)` returns once
  initialization ends. Both have an `initialContext:` overload; pass the user context there
  rather than setting it in a separate call afterwards.
- `setProviderAndWait` does not throw and returns `Void`, so `try` and `catch` around it do
  nothing. An initialization failure shows up only as status or an event. Check after the await:

```swift
import OpenFeature

await OpenFeatureAPI.shared.setProviderAndWait(
    provider: <provider>,
    initialContext: ImmutableContext(targetingKey: user.id))
if OpenFeatureAPI.shared.getProviderStatus() != .ready {
    // log it; evaluations keep returning the defaults you pass
}
```

- Readiness is provider-defined. The client does not short-circuit on status: it calls the
  provider in every status and returns `PROVIDER_NOT_READY` itself only when no provider is set.
  Whether a not-ready provider throws or serves cached values is up to the provider, so do not
  assume defaults before `.ready`; gate the UI on status or `.ready` when the first render must
  reflect real values.
- No domains. `getClient()` and `getClient(name:version:)` both use the single global provider;
  the name is metadata only. One provider per app, or the multi-provider
  (`MultiProvider`, with `FirstMatchStrategy` or `FirstSuccessfulStrategy`) to combine sources.

## Context

- Context is static and global: there is no per-call context argument on evaluation or `track`.
  Build it with `ImmutableContext(targetingKey:structure: ImmutableStructure(attributes: [...]))`
  or `ImmutableContext(attributes:)`, and derive new ones with `withTargetingKey`,
  `withAttribute(key:value:)`, and `withAttributes`.
- Attribute values are `Value` cases: `.string`, `.boolean`, `.integer(Int64)`, `.double`, `.date`,
  `.list`, `.structure`, `.null`.
- On login, logout, or a user change, `await OpenFeatureAPI.shared.setEvaluationContextAndWait(evaluationContext:)`
  before reading flags that depend on the user. The non-blocking `setEvaluationContext` returns
  before the provider reconciles, so an evaluation right after it can still see the old user.
  On logout, set a context without the user rather than leaving the old one in place.

## Evaluation

- Evaluation is synchronous; no `await`, no `try`. `client.getBooleanValue(key:defaultValue:)`,
  `getStringValue`, `getIntegerValue`, `getDoubleValue`, `getObjectValue`, each with a
  `get<Type>Details` variant and an `options: FlagEvaluationOptions(hooks:hookHints:)` overload.
- Integer flags are `Int64`. Pass an `Int64` default (`Int64(3)` or a typed constant); an `Int`
  variable does not match the method.
- Object flags take and return `Value`. Pattern-match the result
  (`if case .structure(let fields) = value`) rather than casting.
- `get<Type>Details` never throws either. Failures arrive as `errorCode` and `errorMessage` with
  `reason` `ERROR` and the default as `value`. Read `errorCode` when diagnosing.

## Events and SwiftUI

- Events come only from `OpenFeatureAPI.shared.observe()`, a Combine
  `AnyPublisher<ProviderEvent, Never>`. Clients have no event API. Cases: `.ready`, `.error`,
  `.configurationChanged`, `.stale`, `.reconciling`, `.contextChanged`, each with optional details.
- Keep the `AnyCancellable` from `sink`. A discarded cancellable stops delivery immediately.
- Events arrive on an SDK background queue. Add `.receive(on: DispatchQueue.main)` before updating
  `@Published` or `@State` values, or SwiftUI warns about publishing from a background thread.
- Re-evaluate flags in the handler on `.ready`, `.configurationChanged`, and `.contextChanged`;
  a value read once at view creation never updates.
- The publisher follows provider replacement. Providers built on `ProviderStatusTracker`,
  including `InMemoryProvider`, replay the current status to a new subscriber unless it is
  still not ready, so subscribing late still sees `.ready`.

```swift
@MainActor
final class Flags: ObservableObject {
    @Published private(set) var newCheckout = false
    private var cancellable: AnyCancellable?
    private let client = OpenFeatureAPI.shared.getClient()

    init() {
        cancellable = OpenFeatureAPI.shared.observe()
            .receive(on: DispatchQueue.main)
            .sink { [weak self] event in
                switch event {
                case .ready, .configurationChanged, .contextChanged: self?.refresh()
                default: break
                }
            }
    }

    func refresh() {
        newCheckout = client.getBooleanValue(key: "new-checkout", defaultValue: false)
    }
}
```

## Hooks, tracking, logging, shutdown

- Hooks conform to `Hook` with a `HookValue` type and implement `before`, `after`, `error`, and
  `finally`. Override `supportsFlagValueType(flagValueType:)` to run for every type. Hook methods
  do not throw, so a hook cannot abort an evaluation by throwing.
- Within one level, Swift runs `before` hooks in reverse of registration and the other stages in
  registration order, the opposite of the specification. Do not rely on order between hooks
  registered at the same level. Across levels the order matches the specification.
- Use `ctx.hookData` to carry state from `before` to `finally`; it is per hook and per evaluation.
- `client.track(key:)` and `client.track(key:details: ImmutableTrackingEventDetails(value:structure:))`.
  It takes no context, does not throw, and is a no-op with no provider.
- Logging uses the `OpenFeatureLogger` protocol, set with `OpenFeatureAPI.shared.setLogger(_:)`,
  per client, or per evaluation. `SwiftLogLogger` in `OpenFeatureSwiftLog` adapts swift-log.
- `shutdown()` and `await shutdownAndWait()` shut down the provider and reset the provider, hooks,
  and context; the logger is kept. `clearProvider()` and `clearProviderAndWait()` remove only the
  provider. Replacing a provider shuts down the old one.

## Testing

- Use `InMemoryProvider(flags: ["key": InMemoryFlag(variants: [...], defaultVariant: "...")])`
  with `await setProviderAndWait` in an `async` XCTest or Swift Testing test. Do not mock
  `Client`; the in-memory provider exercises real evaluation, hooks, and details.
- `InMemoryFlag` takes an optional `contextEvaluator: { flag, context in "variant" or nil }` for
  targeting and `disabled: true` for the `DISABLED` reason.
- Change values mid-test with `provider.updateFlag(key:flag:)`, `removeFlag(key:)`, or
  `putConfiguration(_:)`; each emits `.configurationChanged`.
- The API is a process-wide singleton. Reset it between tests with
  `await OpenFeatureAPI.shared.shutdownAndWait()` in `tearDown`. Swift Testing runs tests in
  parallel by default, so mark suites that touch flags `.serialized`.

## Sources of truth

| Fact | Fetch |
|---|---|
| Syntax and features | `https://openfeature.dev/docs/reference/sdks/client/swift.md` |
| Latest version | `https://github.com/open-feature/swift-sdk/releases` |
| OFREP provider | `https://github.com/open-feature/ofrep-swift-client-provider` |
