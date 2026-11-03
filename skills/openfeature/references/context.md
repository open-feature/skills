# Evaluation context

Evaluation context is the data a provider uses for targeting: a `targetingKey` string plus
custom attributes (boolean, string, number, datetime, or nested structure).

## Levels

| Level | Set through | Typical content | Server SDK | Client SDK |
|---|---|---|---|---|
| API (global) | API context setter | Static facts: environment, region, app version, device. On clients, also the user. | Yes | Yes |
| Transaction | Transaction context setter, inside a request or job | Per-request facts: user ID, tenant, IP, session. | Yes, when a propagator exists | No |
| Client | Client context setter | Facts common to one client or domain. | Yes | No (use domain context) |
| Invocation | Evaluation call argument | Facts known only at the call site. | Yes | No |
| `before` hooks | Hook return value | Enrichment shared across call sites. | Yes | No |

Merge order is API, transaction, client, invocation, `before` hooks. Later levels overwrite
earlier levels per top-level key. Most SDKs merge shallowly, but Java merges nested structures
recursively, so don't rely on either.

## Targeting key

`targetingKey` is the one context field the specification defines. It identifies the subject of
the evaluation: usually a user, and also a tenant, device, or service instance. The
specification assigns it no behavior; the provider decides how to use it. Most providers bucket
percentage rollouts and experiments on it, some map it to their own user or entity key, and some
ignore it for flags without rollouts. Set it whenever a subject exists, keep it stable for that
subject so assignments stay sticky, and prefer an opaque ID over an email address.

The effect of a missing key is provider-defined as well: `TARGETING_KEY_MISSING`, random or
unstable assignment, or no effect. The provider skill or README states which attribute the
provider buckets on and whether the key is required.

## Transaction context propagation

Server SDKs carry transaction context through a transaction context propagator. Set the context
once, in middleware or a request handler, and every evaluation in that request receives it
without threading arguments through call sites. The mechanism is language-specific:
async-local storage in Node.js, `context.Context` in Go, thread-local storage in some JVM setups.
Some SDKs require registering a propagator first; without one the transaction setter has no
effect. Check the SDK skill or SDK page.

## Static-context changes

On client SDKs, context is global and setting it is an asynchronous operation. The SDK calls the
provider's context-changed function, status moves to `RECONCILING`, and the provider refetches or
re-evaluates flags for the new context. `PROVIDER_CONTEXT_CHANGED` fires on success,
`PROVIDER_ERROR` on failure. Providers that reconcile synchronously skip `RECONCILING`.
Evaluations made during reconciliation can reflect the previous context. Set context on login, logout, and any change to targeting attributes,
and await it before evaluating flags that depend on the new values. Client SDKs also support
context scoped to a domain.

## Recommended practice

- Put user identity in transaction context on servers and in global context on clients.
  Reserve invocation context for data that exists only at the call site.
- Context leaves the process with most providers. Send only attributes that targeting rules use,
  and avoid sensitive values.
- Check the provider skill for required or reserved attribute names.

Source: [evaluation context](https://openfeature.dev/specification/sections/evaluation-context).
