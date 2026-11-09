---
name: openfeature-js
description: 'OpenFeature in JavaScript and TypeScript: Node.js server SDK (@openfeature/server-sdk), web SDK (@openfeature/web-sdk), and React SDK (@openfeature/react-sdk). Package selection, provider registration, async versus sync evaluation, transaction context with AsyncLocalStorage, React hooks, suspense, re-rendering, and test utilities. Use whenever a JavaScript or TypeScript file imports an @openfeature package, or when adding, reviewing, debugging, or testing feature flags in Node.js, Express, NestJS, browser, or React code, including writing Jest, Vitest, or React Testing Library tests for a component that reads a flag, unless the project uses a different flag SDK. Also use on "useFlag", "useBooleanFlagValue", "OpenFeatureProvider", "OpenFeatureTestProvider", "setProviderAndWait", "getBooleanValue". Pair with the openfeature skill for concepts. Vendor-neutral; defer to a provider skill for provider packages and configuration.'
---

# OpenFeature in JavaScript and TypeScript

Language mechanics only. Concepts and cross-SDK behavior live in the `openfeature` skill; load it
for context levels, hook ordering, events, error codes, and testing strategy. When writing code, check the
relevant SDK page below for anything not covered here; the API changes between releases.
Conceptual questions rarely need a fetch.

## Package selection

| Runtime | Package | Paradigm |
|---|---|---|
| Node.js 20+, serverless, SSR server side | `@openfeature/server-sdk` | Dynamic context |
| Browser | `@openfeature/web-sdk` | Static context |
| React | `@openfeature/react-sdk` (re-exports the web SDK) | Static context |
| Angular | `@openfeature/angular-sdk` | Static context |
| NestJS | `@openfeature/nestjs-sdk` (builds on the server SDK) | Dynamic context |

The server and web SDKs peer-depend on `@openfeature/core`; React and Angular peer-depend on the
web SDK, and NestJS on the server SDK. npm installs peers automatically; yarn and some pnpm
configurations need the whole chain added explicitly, for example
`yarn add @openfeature/react-sdk @openfeature/web-sdk @openfeature/core`. Server and web providers
are separate packages, and one does not work with the other SDK.

## Server SDK

- Evaluation methods return promises: `await client.getBooleanValue(key, default, context?)`.
  A missing `await` makes every boolean flag truthy.
- `OpenFeature.setProvider()` is synchronous and does not wait; `await OpenFeature.setProviderAndWait()`
  does, and rejects on initialization failure. Both accept a domain as the first argument.
- Transaction context requires a propagator. Call
  `OpenFeature.setTransactionContextPropagator(new AsyncLocalStorageTransactionContextPropagator())`
  once, then in middleware call
  `OpenFeature.setTransactionContext({ targetingKey: user.id, ...attrs }, () => next())`. Put
  `targetingKey` in that object; leaving it for each call site defeats the middleware.
- Shutdown is `await OpenFeature.close()`. It closes providers but, unlike the spec, does not
  reset API state: providers, hooks, handlers, and context stay registered ([js-sdk #1374](https://github.com/open-feature/js-sdk/issues/1374)).

## Web SDK

- Evaluation is synchronous: `client.getBooleanValue(key, default)`. No context argument.
- `await OpenFeature.setContext(context)` triggers reconciliation. `setProvider` and
  `setProviderAndWait` accept initial context after the provider, `(provider, context)` or
  `(domain, provider, context)`, which avoids a second fetch at startup.
- Domain-scoped context: `OpenFeature.setContext(domain, context)`.

## React SDK

- Import everything from `@openfeature/react-sdk`, which re-exports the web SDK. The React SDK
  docs advise against importing from `@openfeature/web-sdk` or `@openfeature/core` directly.
- Register the provider outside the component tree, then wrap the app in `<OpenFeatureProvider>`.
  A `domain` prop scopes a subtree to a domain.
- `useFlag(key, default)` returns details-style output; typed variants such as
  `useBooleanFlagValue` return the value. Components re-render on context and configuration
  changes by default (`updateOnContextChanged`, `updateOnConfigurationChanged`).
- Suspense is opt-in: `useSuspenseFlag` or `{ suspend: true }`. It needs a `<Suspense>` boundary
  above the component.
- Tests: wrap components in `<OpenFeatureTestProvider flagValueMap={{...}}>`. `delayMs` simulates
  slow startup; `provider` accepts a partial custom provider.

## Testing

Strategy and the cases worth covering are in the `openfeature` skill's testing reference.

- Use the SDK's `TypedInMemoryProvider` (the older `InMemoryProvider` is deprecated), registered
  with `await OpenFeature.setProviderAndWait(provider)`. Declare the flags `as const` so
  `defaultVariant` is type-checked against the variants.
  Don't hand-roll a stub or `jest.fn()` `Client`: it skips context merging, hooks, and error
  handling. Stubbing your own per-flag accessor is fine.
- Flags are `{ variants, defaultVariant, disabled, contextEvaluator? }` per key.
  `provider.putConfiguration(flags)` swaps the set mid-test and emits `ConfigurationChanged`;
  it's async on the web SDK, so await it there.
- Cover the default path: evaluate a key the provider doesn't define. The call returns the
  code default with `FLAG_NOT_FOUND` in the details, and doesn't throw.
- Reset between tests with the clear functions, since `close()` doesn't reset state:
  `await OpenFeature.clearProviders()` (closes providers and restores the no-op provider),
  `OpenFeature.clearHooks()`, and `clearHandlers()`. Also clear global context: `setContext({})`
  on the server SDK, `await OpenFeature.clearContexts()` on the web SDK.
- Parallel tests: Jest and Vitest run each test file in its own module scope by default, so the
  singleton is per file. For concurrent tests in one file (`test.concurrent`), give each test its
  own domain, `setProviderAndWait(domain, provider)` and `getClient(domain)`, and have the code
  under test take the client or domain as a parameter.

## Sources of truth

| Fact | Fetch |
|---|---|
| Server SDK syntax | `https://openfeature.dev/docs/reference/sdks/server/javascript.md` |
| Web SDK syntax | `https://openfeature.dev/docs/reference/sdks/client/web.md` |
| React SDK syntax, FAQ | `https://openfeature.dev/docs/reference/sdks/client/web/react.md` |
| Angular, NestJS | `https://openfeature.dev/docs/reference/sdks/client/web/angular.md`, `https://openfeature.dev/docs/reference/sdks/server/javascript/nestjs.md` |
| Type-safe flag keys | `https://raw.githubusercontent.com/open-feature/js-sdk/main/packages/shared/README.md` |
| Latest versions | `npm view @openfeature/server-sdk version` (likewise `web-sdk`, `react-sdk`, `core`) |
| Hooks (OpenTelemetry and others), community providers | `https://github.com/open-feature/js-sdk-contrib` |
