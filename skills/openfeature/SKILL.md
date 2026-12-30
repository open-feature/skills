---
name: openfeature
description: 'OpenFeature concepts and SDK-agnostic behavior for application code: provider registration and domains, evaluation context (global, transaction, client, invocation), flag evaluation, default values and error handling, where flag definitions live in code, hooks, events, tracking, shutdown, server (dynamic-context) versus client (static-context) SDKs, and testing. Use whenever code imports an OpenFeature SDK or the task adds, reviews, debugs, or tests feature-flagged code in a project that uses OpenFeature, even when the user only says "feature flag". Also use on "setProvider", "evaluation context", "targeting key", "flag hook", "flag always returns the default", "PROVIDER_NOT_READY", or "which default value". Vendor-neutral. Load it together with any provider or vendor skill when a task sets up or uses an OpenFeature provider; that skill covers the provider, this one covers the OpenFeature API. Not for creating or managing flags in a flag management system, and not for authoring providers.'
---

# OpenFeature

OpenFeature is a vendor-neutral API for feature flag evaluation. Application code calls the
OpenFeature API; a provider translates those calls for a specific flag management system.
This skill covers behavior defined by the [specification](https://openfeature.dev/specification/),
which holds across SDKs. Load a reference below for the task at hand, and an SDK skill for syntax.

## Workflow

1. Identify the paradigm first: server SDK (context per evaluation) or client SDK (global
   context). Most wrong answers come from applying one model to the other.
2. Match the codebase. Look for an existing registration point, flags module or generated
   accessors, context middleware, and test helpers, and extend them before introducing new ones.
3. Check for a provider skill for the provider in use, and an `openfeature-<lang>` skill for syntax.
4. Read the reference for the task before answering. The rest of this file is a summary; the
   recommended patterns an answer needs (context in middleware, per-flag accessors, test
   isolation, shutdown placement) live in the references. One or two files cover most tasks.

## References

Each is under 100 lines.

| File | Use when |
|---|---|
| [`references/providers.md`](references/providers.md) | Registering a provider: when, where, how; domains; multi-provider; runtime swaps. |
| [`references/context.md`](references/context.md) | Choosing a context level, merge order, `targetingKey`, transaction propagation, static-context changes. |
| [`references/evaluation.md`](references/evaluation.md) | Typed evaluation, details, reasons, error codes, default values. |
| [`references/flag-definitions.md`](references/flag-definitions.md) | Deciding where flag keys, types, and defaults live in code; flag manifest and generated accessors. |
| [`references/hooks.md`](references/hooks.md) | Hook stages, ordering, hook data and hints; telemetry, logging, validation. |
| [`references/events.md`](references/events.md) | Provider events, status, readiness gating, reacting to flag changes. |
| [`references/tracking.md`](references/tracking.md) | Recording actions for experimentation. |
| [`references/shutdown.md`](references/shutdown.md) | Graceful shutdown and state reset. |
| [`references/client-vs-server.md`](references/client-vs-server.md) | Picking an SDK; differences between static and dynamic context. |
| [`references/testing.md`](references/testing.md) | Unit and end-to-end testing of flagged code. |

## Provider skills

A provider skill owns everything specific to its provider: package names, construction,
configuration, credentials, required context attributes, and supported events. This skill owns
everything after the provider instance exists: registration, context, evaluation, hooks, events,
tracking, shutdown, and testing. When a provider skill for the provider in use is available, follow
it for provider setup and return here for OpenFeature API usage. Examples in this skill use the
in-memory provider or a `<provider>` placeholder. When no provider has been chosen, do the same in
answers: do not name or recommend specific vendors, and point to the
[ecosystem page](https://openfeature.dev/ecosystem) for options.

## Commonly missed behavior

1. Evaluation never throws. On any failure the client returns the default value. The failure is
   visible in evaluation details (`errorCode`, `reason: ERROR`), in `error` hooks, and in SDKs
   with error-return idioms (Go) in a returned error that still comes with the default. To
   debug a flag stuck on its default, evaluate with the details method and read the error code.
2. The default value is returned on every error: provider unready, flag missing, type mismatch,
   network failure. Providers also receive it and may return it during normal operation, for
   example when a flag exists but is disabled or not configured in the current environment.
   Choose the value that causes the least surprise when it is served unexpectedly. That is
   usually the existing behavior, and it is often different from the value the rollout targets.
3. Most SDKs offer two registration variants. The non-blocking setter returns before
   initialization finishes; the set-and-wait variant blocks or awaits until the provider is ready
   or fails. With the non-blocking setter, evaluations made before readiness return the default
   with `PROVIDER_NOT_READY`; most SDKs, server and client, skip the provider entirely until it
   is ready. Pair the setter with a `PROVIDER_READY` handler. Choose the variant deliberately.
4. The API is a global singleton. Register the provider once at startup. Clients are cheap and
   can be created anywhere. Registering a new provider shuts down the one it replaces, unless
   another domain still uses it.
5. A domain binds clients to a provider. A client whose domain has no bound provider uses the
   default provider.
6. Server and client SDKs differ by design. Server SDKs (dynamic context) accept context on each
   evaluation. Client SDKs (static context) set context globally, the provider reconciles, and
   evaluations read synchronously from a local cache. They ship as separate packages.
7. Context merges in a fixed order: API (global), transaction, client, invocation, `before`
   hooks. Later levels overwrite earlier ones key by key. On servers, set per-request data
   (including `targetingKey`) once in middleware through transaction context, which needs a
   registered propagator in some SDKs, and keep static values such as region in global context.
8. `targetingKey` identifies the subject of the evaluation. Set it whenever a subject exists.
   How it is used is up to the provider; most use it to bucket percentage rollouts and
   experiments. The effect of a missing key is also provider-defined: `TARGETING_KEY_MISSING`,
   unstable assignment, or no effect.
9. Hooks run stack-wise. `before` runs API, client, invocation, provider; `after`, `error`, and
   `finally` run in reverse. An error in a `before` or `after` hook returns the default value.
10. Event handlers attached after the provider already reached that state run immediately on
    clients. API-level handlers don't in every SDK, so register those before setting the
    provider. Handlers persist across provider changes.
11. `track` returns nothing and is a no-op when the provider lacks tracking support.
12. API shutdown resets all state: providers, hooks, handlers, and context. Call it at
    application exit, and use it as the reset between tests. JavaScript's `close()` doesn't
    reset yet; use its clear functions instead (see the JS skill).
13. Test flagged code with the SDK's in-memory or test provider, never a mocked OpenFeature
    client. The API is a global singleton, so register the provider once per test run and
    isolate parallel tests with domains or the SDK's parallel-safe test provider.
14. Define each flag once as a thin typed accessor with a comment recording purpose, owner,
    relevant context attributes, default rationale, and removal plan. Avoid a generic
    `isEnabled(name)` wrapper.
15. Per-evaluation hook state belongs in hook data. Hook instances are shared across concurrent
    evaluations, so instance fields race.

## SDK skills

| Skill | Covers |
|---|---|
| `openfeature-js` | Node.js server SDK, web SDK, React SDK. |
| `openfeature-go` | Go SDK. |
| `openfeature-dotnet` | .NET SDK and OpenFeature.Hosting. |
| `openfeature-swift` | Swift SDK for iOS, macOS, watchOS, and tvOS. |
| `openfeature-kotlin` | Kotlin SDK for Android and Kotlin Multiplatform clients. |
| `openfeature-java` | Java SDK. |
| `openfeature-ruby` | Ruby SDK. |
| `openfeature-python` | Python SDK. |
| `openfeature-dart` | Dart server SDK and Flutter client SDK. |

For other languages, apply this skill and fetch the SDK page listed below.

For the OpenFeature CLI (`flags.json` manifest, generated accessors, `openfeature generate`),
load `openfeature-cli`.

## Sources of truth

Fetch when writing code against an API that is version-sensitive or unfamiliar, and read only the
relevant section. Conceptual questions rarely need a fetch. openfeature.dev serves every page
below as Markdown and is the source of truth; its SDK pages track the latest release.

| Fact | Fetch |
|---|---|
| Normative behavior | `https://openfeature.dev/specification/sections/<section>.md` (`flag-evaluation`, `providers`, `evaluation-context`, `hooks`, `events`, `tracking`) |
| Reasons, error codes, event and status types | `https://openfeature.dev/specification/types.md` |
| In-memory provider, multi-provider, logging hook | `https://openfeature.dev/specification/appendix-a.md` |
| Telemetry hook guidance | `https://openfeature.dev/specification/appendix-d.md` |
| SDK syntax | `https://openfeature.dev/docs/reference/sdks/<server\|client>/<lang>.md` |
| Page index for any SDK or topic | `https://openfeature.dev/llms.txt` (never `llms-full.txt`, which is the whole site) |
| Feature support per SDK | `https://openfeature.dev/docs/reference/sdks/sdk-compatibility.md` |
| Flag manifest and typed accessor generation | `https://openfeature.dev/docs/reference/other-technologies/cli.md` |
| Available providers and hooks | `https://openfeature.dev/ecosystem` |
