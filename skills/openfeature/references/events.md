# Events

Events report provider state changes to the application.

## Event types

| Event | Meaning | Resulting status |
|---|---|---|
| `PROVIDER_READY` | Initialization finished, or the provider recovered. | `READY` |
| `PROVIDER_ERROR` | Initialization failed or the provider entered an error state. Details carry an error code and message. | `ERROR`, or `FATAL` with code `PROVIDER_FATAL` |
| `PROVIDER_STALE` | Cached flag data may be out of date, often a lost connection. | `STALE` |
| `PROVIDER_CONFIGURATION_CHANGED` | Flag definitions changed. Details may list `flagsChanged`. | Unchanged |
| `PROVIDER_RECONCILING` | Client SDKs only. Context changed and the provider is updating. | `RECONCILING` |
| `PROVIDER_CONTEXT_CHANGED` | Client SDKs only. Reconciliation finished; re-evaluate flags. | `READY` |

The SDK emits `PROVIDER_READY` and `PROVIDER_ERROR` for every provider based on initialization.
The other events depend on provider support; the provider skill or provider README lists them.

## Handler behavior

- Handlers register on the API (all providers) or on a client (that client's provider only).
- A handler added after the provider already reached the matching state runs immediately, so
  registration order relative to the provider setter does not matter.
- Handlers persist when the provider is replaced.
- A handler that throws does not stop other handlers.
- Status updates before handlers run, so a handler reading provider status sees the new state.
- Both API and client expose a removal function. Remove handlers tied to a shorter lifecycle,
  such as a UI component.

## Uses

| Need | Approach |
|---|---|
| Gate work on readiness without blocking startup | `PROVIDER_READY` handler, or check client provider status. |
| Refresh UI or cached decisions when flags change | `PROVIDER_CONFIGURATION_CHANGED` and, on clients, `PROVIDER_CONTEXT_CHANGED`. Framework SDKs such as React do this automatically. |
| Alerting | `PROVIDER_ERROR` and `PROVIDER_STALE` handlers that log or emit a metric. |
| Loading indicators during context change | `PROVIDER_RECONCILING`. |

Server code that evaluates at the point of use rarely needs `PROVIDER_CONFIGURATION_CHANGED`,
since the next evaluation already returns the new value.

Source: [events](https://openfeature.dev/specification/sections/events), [provider lifecycle management](https://openfeature.dev/specification/sections/flag-evaluation#17-provider-lifecycle-management), and [types](https://openfeature.dev/specification/types).
