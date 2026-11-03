# Flag evaluation

## Methods

Clients expose typed evaluation for boolean, string, number (integer and float are separate in
some languages), and object or structure values. Each type has two forms.

| Form | Returns | Use when |
|---|---|---|
| Value | The resolved value only. | Branching on the flag in application logic. |
| Details | Value plus `variant`, `reason`, `errorCode`, `errorMessage`, `flagMetadata`. | Debugging, logging, telemetry, or behavior that depends on why a value was returned. |

Arguments are flag key, default value, optional invocation context (server SDKs only), and
optional evaluation options (per-call hooks and hook hints).

## Failure behavior

Evaluation never throws. Every failure returns the default value with `reason: ERROR` and an
error code. SDKs with error-return idioms (Go) also return an error alongside the default. A flag that "always returns the default" is nearly always one of these; evaluate
with the details form to find out which.

| Error code | Usual cause |
|---|---|
| `PROVIDER_NOT_READY` | Evaluated before initialization finished. Most SDKs set it in the client without calling the provider; providers may also return it (requirement 2.2.7). |
| `FLAG_NOT_FOUND` | Key typo, wrong environment or project, flag not yet created. |
| `TYPE_MISMATCH` | Typed method does not match the flag's type, such as a string method on a boolean flag. |
| `TARGETING_KEY_MISSING` | Provider requires `targetingKey` and context has none. |
| `INVALID_CONTEXT` | Context fails provider requirements. |
| `PARSE_ERROR` | Provider could not parse the flag configuration. |
| `PROVIDER_FATAL` | Provider is unrecoverable, often bad credentials. Most SDKs stop calling it. |
| `GENERAL` | Anything else; read `errorMessage`. |

## Reasons

| Reason | Meaning |
|---|---|
| `STATIC` | No targeting involved. |
| `DEFAULT` | Provider fell back to the flag's configured default. |
| `TARGETING_MATCH` | A targeting rule matched. |
| `SPLIT` | Pseudorandom assignment, such as a percentage rollout. |
| `CACHED` | Served from a cache. |
| `DISABLED` | Flag is disabled in the management system. |
| `STALE` | Value may be out of date. |
| `ERROR` | Evaluation failed; the code default was returned. |
| `UNKNOWN` | Provider could not determine the reason. A provider that sets no reason leaves the field empty. |

Providers may return reasons outside this list.

## Default values

The default value passed in code reaches users in two ways.

| Path | Signal in details |
|---|---|
| Error: any code in the table above. | `reason: ERROR` with an `errorCode`. |
| Normal operation: the provider receives the default and may return it as a successful result. Typical cases are a flag that is defined but disabled, or one not configured for the current environment. | No `errorCode`; a reason such as `DISABLED` or `DEFAULT`, per the provider. |

The second path means the default can be served for long periods with no error anywhere, such as
a new flag in an environment where it has not been enabled. The provider skill or README states
when the provider does this.

Choose the default for least surprise when it is served unexpectedly, which is a different
question from what the flag will return once rolled out. For a release flag that is normally the
existing behavior (`false`, the old code path). For operational values, pick one that is safe
under load, such as a conservative limit or the longer timeout. For a kill switch, the default
keeps the feature running, so a flag-system outage does not disable the product. Defaults that
fail open on entitlement or permission checks deserve an explicit decision.

## Recommended practice

- Evaluate at the point of use, once per unit of work. Providers evaluate locally or from a
  cache, so the call is cheap. Storing a result in a module constant or long-lived field freezes
  the flag and defeats runtime control.
- Within one operation that must stay consistent, such as a request that prices a cart, evaluate
  once at the branch point and pass the result down. A flag can change between two evaluations,
  and a second evaluation deeper in the call stack can split one operation across both paths.
- Use the same default for a flag key everywhere it is evaluated. Divergent defaults make
  error-path behavior depend on the call site.
- Define each flag's key, type, and default once; see [`flag-definitions.md`](flag-definitions.md).
- Use object flags for structured configuration, and validate the shape before use since the
  value comes from outside the codebase.
- Remove the flag and the dead branch once a rollout finishes.

Source: [detailed flag evaluation](https://openfeature.dev/specification/sections/flag-evaluation#14-detailed-flag-evaluation) and [types](https://openfeature.dev/specification/types).
