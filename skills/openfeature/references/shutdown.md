# Shutdown

Providers hold resources: connections, polling timers, streaming subscriptions, and buffered
tracking or telemetry events. The API shutdown function (named `close` or `shutdown`, depending
on the SDK) releases them.

## Behavior

- API shutdown calls `shutdown` on every registered provider, then resets the API: providers,
  hooks, event handlers, evaluation context, and transaction context propagators are removed.
  Not every SDK complies yet: JavaScript's `close()` only shuts down providers, so tests there
  reset with the SDK's clear functions.
- After a provider shuts down, its clients report `NOT_READY` and evaluations return defaults.
- Replacing a provider shuts down the old one automatically once no domain still uses it. No
  manual call is needed.
- In many SDKs shutdown is asynchronous. Await it, or the process can exit before buffers flush.

## Placement

| Application | Shutdown point |
|---|---|
| Server or service | Signal handler or framework lifecycle hook, after the listener stops accepting work. |
| CLI or batch job | End of `main`, including error paths. Missing this is the usual cause of a process that hangs on exit or loses tracking events. |
| Serverless function | Generally skip per-invocation shutdown; it forces re-initialization on the next warm call. Follow the provider skill for flushing. |
| Web app | Rarely needed. Framework SDKs handle unmount. |
| Tests | After each test or suite, to reset global state. See [`testing.md`](testing.md). |

Source: [API shutdown](https://openfeature.dev/specification/sections/flag-evaluation#16-shutdown) and [provider shutdown](https://openfeature.dev/specification/sections/providers#25-shutdown).
