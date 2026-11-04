---
name: openfeature-dart
description: 'OpenFeature in Dart and Flutter: the server SDK (openfeature_dart_server_sdk) for Dart backends and the client SDK (openfeature_dart_client_sdk) for Flutter, mobile, desktop, and web apps. Package selection, provider registration, async versus sync evaluation, required defaults, context, zone-based transaction context, hooks, events, tracking, shutdown, and testing with InMemoryProvider. Use whenever Dart code imports package:openfeature_dart_server_sdk or package:openfeature_dart_client_sdk, or when adding, reviewing, debugging, or testing feature flags in a Dart server, shelf or dart_frog service, or Flutter app that uses OpenFeature, unless the project uses a different flag SDK. Also use on "OpenFeatureAPI", "setProviderAndWait", "getBooleanValue", "getBooleanFlag", "setEvaluationContextAndWait", "TransactionContextManager", "InMemoryProvider". Pair with the openfeature skill for concepts. Vendor-neutral; defer to a provider skill for provider packages and configuration.'
---

# OpenFeature in Dart and Flutter

Language mechanics only. Concepts and cross-SDK behavior live in the `openfeature` skill; load it
for context levels, hook ordering, events, error codes, and testing strategy. When writing code,
check the relevant SDK page below for anything not covered here; both packages are pre-1.0 and
the API changes between releases. Conceptual questions rarely need a fetch.

## Package selection

| Runtime | Package | Paradigm | Evaluation |
|---|---|---|---|
| Dart server, CLI, backend (shelf, dart_frog) | `openfeature_dart_server_sdk` | Dynamic context | Async (`Future`) |
| Flutter (mobile, desktop, web), browser Dart | `openfeature_dart_client_sdk` | Static context | Synchronous |

The two packages share no types; a provider written for one does not work with the other. Both
live in the `open-feature/dart-sdk` monorepo and are pre-1.0 (server `0.1.x`, client `0.0.x`)
with no API compatibility commitment, so pin the version and recheck the SDK page on upgrade.
The client SDK has no Flutter or `dart:io` dependency; add it as a normal pub package. The
server SDK supports only currently maintained Dart versions (3.12 or later at 0.1.0).

## Server SDK

Imports are per library; there is no single barrel file:

```dart
import 'package:openfeature_dart_server_sdk/open_feature_api.dart';
import 'package:openfeature_dart_server_sdk/feature_provider.dart'; // InMemoryProvider
import 'package:openfeature_dart_server_sdk/evaluation_context.dart';
```

- `OpenFeatureAPI()` returns the singleton. Register with `await api.setProviderAndWait(provider)`,
  which throws on initialization failure. `setProvider` also returns a `Future` but logs and
  swallows the failure, so the app runs on defaults without noticing.
- Domains: `await api.setProviderForDomainAndWait('billing', provider)`, then
  `api.getClient('billing')`. The positional argument is the client name and doubles as the
  domain when no `domain:` is given; an unbound domain falls back to the default provider.
- The client skips the provider while it is `NOT_READY`, `SHUTDOWN`, or `FATAL` and returns the
  default with `PROVIDER_NOT_READY` or `PROVIDER_FATAL`.
- Evaluation returns `Future`s. Use the required-default methods:

```dart
final client = api.getClient('checkout');
final enabled = await client.getBooleanValue(
  'new-checkout',
  defaultValue: false,
  context: EvaluationContext(targetingKey: user.id, attributes: {'plan': user.plan}),
);
final details = await client.getStringEvaluationDetails('banner', defaultValue: 'none');
```

  Likewise `getStringValue`, `getIntegerValue`, `getDoubleValue`, `getObjectValue`
  (`Map<String, dynamic>`), and the matching `get*EvaluationDetails`. The older
  `getBooleanFlag(key)`, `getStringFlag`, `getIntegerFlag`, `getDoubleFlag`, `getObjectFlag` are
  still supported but make the default optional and silently use `false`, `''`, `0`, or `0.0`.
  When reviewing code, flag `get*Flag` calls that omit `defaultValue`.
- `EvaluationContext` takes `targetingKey:` and `attributes:`. Global context:
  `api.setGlobalContext(OpenFeatureEvaluationContext({'region': 'eu'}))`. Merge order is
  global, transaction, client, invocation (shallow; later wins).
- Hooks: `api.addEvaluationHooks([...])`, `client.addHooks([...])`, or per call through
  `options: EvaluationOptions(hooks: [...])`. Extend `BaseHook`. `LoggingHook` redacts context
  values unless constructed with `includeContext: true`.
- Events: `api.addEventHandler(OpenFeatureEventType.PROVIDER_READY, (event) {...})` and
  `client.addEventHandler(...)`, removed with `removeEventHandler(type, handler)`. A handler added
  after the provider is ready runs at once with the current state. The older `addHandler`
  returning a `StreamSubscription` is deprecated.
- Tracking: `await client.track('purchase', context: ctx, trackingDetails: TrackingEventDetails(value: 99.99, attributes: {...}))`.
  It never throws.
- Shutdown: `await api.shutdown()` shuts down providers and resets providers, bindings, global
  context, hooks, and handlers, so the API is reusable (spec 1.6.2). `api.dispose()` permanently
  disposes the singleton; the README's `ShutdownManager` example uses it, but `shutdown()` is the
  call for normal exit and for resetting state.

### Transaction context

Register the provider in `main` with `await api.setProviderAndWait(provider)` before `serve`.
`TransactionContextManager()` is a zone-based singleton. In request middleware, wrap the handler:

```dart
Handler withFlagContext(Handler inner) => (request) {
  final user = request.context['user'] as User;
  return TransactionContextManager().withContext(
    request.headers['x-request-id'] ?? '',
    {'targetingKey': user.id, 'plan': user.plan},
    () async => inner(request),
  );
};
```

Every evaluation awaited inside the callback sees that context. Don't use `pushContext` and
`popContext` on a server: outside a `withContext` zone they mutate one process-wide stack, so
concurrent requests see each other's context. The experimental
`experimental/transaction_context.dart` propagator API (`ZoneTransactionContextPropagator`,
`setTransactionContext`) replaces the manager's context once registered; pick one mechanism. Zones
do not cross isolates; set context again inside each isolate.

## Client SDK (Flutter)

```dart
import 'package:openfeature_dart_client_sdk/openfeature_dart_client_sdk.dart';

Future<void> main() async {
  final api = OpenFeatureAPI.instance;
  await api.setEvaluationContextAndWait(EvaluationContext(targetingKey: 'user-123'));
  await api.setProviderAndWait(provider);
  runApp(const App());
}

final client = OpenFeatureAPI.instance.getClient('checkout');
final enabled = client.getBooleanValue('new-checkout', false); // sync, positional default
```

- `OpenFeatureAPI.instance` is the singleton. `getClient([domain])`: the optional argument is the
  domain. Evaluation is synchronous with a positional default and no context argument:
  `getBooleanValue`, `getStringValue`, `getIntegerValue`, `getDoubleValue`, `getStructureValue`
  (`Map<String, Object?>`), and `get*Details`.
- Setters come in pairs: `setProvider` / `setProviderAndWait`, `setEvaluationContext` /
  `setEvaluationContextAndWait`, and `...ForDomain` variants. The non-wait forms discard errors.
  Await the wait forms at startup; on a login change, await `setEvaluationContextAndWait` and let
  the UI rebuild on events.
- Set the initial context before or with the provider so it initializes against the real user.
  A provider is bound only after its initialization ends, so until then the previous provider
  (the no-op provider at startup) serves defaults with `PROVIDER_NOT_READY`.
- Once bound, the client does not check provider status; a provider in `ERROR`, `STALE`, or
  `FATAL` is still called and decides what to return.
- `EvaluationContext(targetingKey: ..., attributes: {...})` is immutable. Putting `targetingKey`
  inside `attributes` throws `ArgumentError`.
- Lifecycle waits time out after 30 seconds by default; a provider that times out is quarantined
  and cannot be registered again; construct a new instance.
- Hooks are synchronous: extend `HookAdapter` and override the stages you need; add with
  `api.addHooks`, `client.addHooks`, or `EvaluationOptions(hooks: ...)`.
- Events: `api.addHandler(ProviderEventType.configurationChanged, (details) {...})` or
  `client.addHandler(...)` returns a `ProviderEventSubscription`; call `cancel()` in a widget's
  `dispose`. Handlers for the current state (for example `ready`) run immediately on registration.
  In Flutter, call `setState` from a `configurationChanged` or `contextChanged` handler to
  re-evaluate.
- Tracking: `client.track('checkout', details: TrackingEventDetails(value: 42))`. It uses the
  static context and is a no-op if the provider doesn't implement tracking.
- Shutdown: `await OpenFeatureAPI.instance.shutdown()` shuts down providers and resets all API
  state.
- Provider resolvers are synchronous and read local state; network fetches belong in
  `initialize` or `onContextChanged`. The client SDK ships no HTTP or OFREP provider.

## Testing

Strategy and the cases worth covering are in the `openfeature` skill's testing reference.

- Use the SDK's `InMemoryProvider({'flag-key': value})` with the real API; don't mock
  `FeatureClient` or `OpenFeatureClient`, which skips hooks, context merging, and error handling.
  Values are plain Dart values (no variants). A missing key returns the default with
  `FLAG_NOT_FOUND`; a value of the wrong type returns `TYPE_MISMATCH`.
- Server: `await api.setProviderAndWait(InMemoryProvider({...}))` in `setUp`, and
  `await OpenFeatureAPI.resetInstance()` in `tearDown`, which disposes the singleton so the next
  `OpenFeatureAPI()` is fresh. Reassign `api` in `setUp`; a reference from an earlier test points
  at the disposed instance.
- Client: `await OpenFeatureAPI.instance.setProviderAndWait(InMemoryProvider({...}))` in `setUp`
  and `await OpenFeatureAPI.instance.shutdown()` in `tearDown`. `provider.replaceAll({...})` swaps
  the flags and emits `configurationChanged`, for testing widgets that react to updates. In widget
  tests, register the provider before `pumpWidget`.
- `package:test` runs test files in separate isolates, so the singleton is per file; tests within
  a file share it, so keep them sequential or give each its own domain.

## Sources of truth

| Fact | Fetch |
|---|---|
| Server SDK syntax | `https://openfeature.dev/docs/reference/sdks/server/dart.md` |
| Client SDK syntax | `https://openfeature.dev/docs/reference/sdks/client/dart.md` |
| Latest versions | `dart pub outdated`, or `https://pub.dev/packages/openfeature_dart_server_sdk` (likewise `openfeature_dart_client_sdk`) |
| Community providers and hooks | `https://github.com/open-feature/dart-server-sdk-contrib` |
