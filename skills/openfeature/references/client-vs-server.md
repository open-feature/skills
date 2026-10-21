# Client and server SDKs

OpenFeature defines two paradigms because the two environments differ in who the subject is.
A server handles many subjects at once, so context arrives with each evaluation. A client app
serves one subject for its lifetime, so context is set once and flags are resolved in bulk.
SDKs implement one paradigm each, and providers are written for one paradigm. A server
provider does not work in a client SDK, or the reverse.

## Differences

| | Server SDK (dynamic context) | Client SDK (static context) |
|---|---|---|
| Runs in | Services, jobs, CLIs, serverless, SSR | Browsers, mobile apps, desktop apps |
| Context | Per evaluation; API, transaction, client, invocation levels | Global, plus per-domain; no invocation or client-level context |
| Context change | Pass different context on the next call | Context setter triggers provider reconciliation |
| Evaluation call | Often asynchronous or takes a request-scoped handle | Synchronous, read from the provider's local cache |
| `before` hook | May return context | No return value |
| Events | `READY`, `ERROR`, `STALE`, `CONFIGURATION_CHANGED` | Those plus `RECONCILING` and `CONTEXT_CHANGED` |
| Transaction propagation | Supported | Not available |
| `track` | Accepts context | No context argument |
| Credentials | Server-side secret | Client-side key, visible to users |

## SDK selection

| Environment | SDK kind |
|---|---|
| Node.js, Go, Java, .NET, Python, PHP, Ruby, Rust services | Server |
| Browser, React, Angular | Client (web) |
| iOS (Swift), Android (Kotlin), Flutter (Dart) | Client |
| Server-side rendering | Server SDK on the server; client SDK in the browser. Pass evaluated values or context across to avoid a flash of default content. |
| Kotlin or Swift on a server | The language name does not decide it. Use a server SDK such as Java for JVM services. |

## Common mistakes

- Installing the server package in a browser bundle, or the web package in Node.js. In
  JavaScript these are separate packages with similar APIs.
- Passing per-user context to a client SDK evaluation call. The argument does not exist; set
  global context and await it.
- Evaluating on a client before the provider is ready, which renders defaults and then flips.
  Wait for readiness or use the framework SDK's suspense or loading support.
- Putting a server-side secret in client code. Client providers take a client-side key.

Source: [evaluation context](https://openfeature.dev/specification/sections/evaluation-context), the static-context conditions throughout the
specification, and the [SDK list](https://openfeature.dev/docs/reference/sdks/).
