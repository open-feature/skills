# Provider registration

Provider construction and configuration belong to the provider skill or the provider's README.
This reference starts once a provider instance exists.

## Timing

Register the provider once, during application startup, before the first evaluation. Until a
provider is registered, the SDK uses a no-op provider and every evaluation returns its default.

| Application | Registration point |
|---|---|
| Server or service | Composition root (`main`, bootstrap module), before the listener accepts traffic. |
| Web or mobile app | Before first render, or render a loading state until `PROVIDER_READY`. |
| Library | Never. Libraries evaluate flags through a client and leave registration to the application. |
| Serverless function | Outside the handler, so warm invocations reuse the provider. |

## Blocking and non-blocking registration

Most SDKs support both variants. Names differ by SDK; `setProvider` and `setProviderAndWait` are
common.

| Variant | Behavior | Use when |
|---|---|---|
| Non-blocking set | Returns immediately. Initialization continues in the background. | Startup must not block on the flag system. Pair with a `PROVIDER_READY` handler. |
| Set and wait | Blocks or awaits until initialization ends. Usually surfaces an initialization failure as an error or rejection; .NET only sets `ERROR` status and emits `PROVIDER_ERROR`. | First evaluations must reflect real flag values. |

Before readiness the client returns the default with `PROVIDER_NOT_READY`, and after a fatal
error with `PROVIDER_FATAL`. In most SDKs, server and client alike (JavaScript, Java, Go, Python,
.NET, Ruby, Kotlin), the client skips the provider entirely in those states, as appendix A
describes, even though requirement 2.2.7 frames the code as the provider's to return. So a
provider that bootstraps from a cache or local file serves real values sooner only by finishing
initialization sooner. Swift leaves status to the provider, which may serve cached values before
it reports ready.

Decide what an initialization failure means for the application. In `ERROR` the SDK still calls
the provider, which typically fails and returns defaults, so most applications log the failure
and continue.
A provider that reports `PROVIDER_FATAL` does not recover without a restart or replacement.

## Domains

A domain is a string that binds clients to a provider. Register a provider for a domain, then
create clients with the same domain. Clients with no domain, or a domain with no bound
provider, use the default provider. Typical uses are separate flag systems per team or module,
and a migration where one module moves to a new provider first. Older SDK versions call these
named clients.

One provider instance can back several domains; it is initialized once and shut down when its
last binding is removed. A provider that keeps per-domain state can declare itself domain-scoped
(requirement 2.4.3), and SDKs that implement this (JavaScript, Java, Ruby) reject a second binding.

## Multi-provider

The multi-provider wraps several providers behind one registration and resolves each flag with a
strategy: first match, first successful, or comparison. It fits vendor migrations and
fallback sources. Availability and maturity vary by SDK; check the SDK page.

## Runtime replacement

Setting a new provider for the default or a domain initializes the new provider and shuts down
the old one once it is no longer in use. Existing clients, hooks, and event handlers remain valid.

## Isolated API instances

The specification defines an experimental factory for API instances with fully separate state,
intended for micro-frontends, dependency-injection containers, multi-module servers, and parallel
tests. Only some SDKs implement it (Go, Java, .NET, Ruby). Application code should use the global singleton
unless that isolation is the explicit goal.

## Recommended practice

- Keep registration in one place. Scattered registration calls replace each other silently.
- Do not hide the OpenFeature client behind a generic in-house abstraction such as
  `isEnabled(name)`. It discards typed evaluation, per-flag defaults, details, and hooks. Thin
  per-flag accessors are recommended; see [`flag-definitions.md`](flag-definitions.md).
- Pass configuration and credentials to the provider from the environment, per the provider's guidance.

Source: [API initialization and configuration](https://openfeature.dev/specification/sections/flag-evaluation#11-api-initialization-and-configuration),
[isolated API instances](https://openfeature.dev/specification/sections/flag-evaluation#18-isolated-api-instances), [providers](https://openfeature.dev/specification/sections/providers)
(requirement [2.2.7](https://openfeature.dev/specification/sections/providers#requirement-227)), and the [multi-provider](https://openfeature.dev/specification/appendix-A#multi-provider).
