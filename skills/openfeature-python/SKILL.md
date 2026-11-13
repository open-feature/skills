---
name: openfeature-python
description: 'OpenFeature in Python (openfeature-sdk on PyPI, imported as openfeature): provider registration, sync versus async evaluation, evaluation context and contextvars transaction context, hooks, events, tracking, shutdown, and the in-memory provider for tests. Use whenever Python code imports openfeature (from openfeature import api, openfeature.evaluation_context, openfeature.provider), or when adding, reviewing, debugging, or testing feature flags in a Python service, script, or Flask, FastAPI, Django, or Celery app that uses OpenFeature, including pytest tests for code that reads a flag. Also use on "set_provider_and_wait", "get_client", "get_boolean_value", "get_boolean_details", "_async" evaluation methods, "InMemoryProvider", "ContextVarsTransactionContextPropagator". Pair with the openfeature skill for concepts. Vendor-neutral; defer to a provider skill for provider packages and configuration.'
---

# OpenFeature in Python

Language mechanics only. Concepts and cross-SDK behavior live in the `openfeature` skill; load it
for context levels, hook ordering, events, error codes, and testing strategy. When writing code,
check the SDK page below for anything not covered here; the API changes between releases.
Conceptual questions rarely need a fetch.

## Package and versions

- Install `openfeature-sdk`; import `openfeature`. Python 3.10 or later. The SDK is pre-1.0, so
  minor releases can break: 0.10 made `set_provider` non-blocking.
- Providers and the OpenTelemetry hook are separate packages from `python-sdk-contrib`.

## Registration and clients

- `api.set_provider(provider)` returns at once and runs `initialize` on a background thread.
  Evaluations made before it finishes return the default with `PROVIDER_NOT_READY`, even for the
  in-memory provider. `api.set_provider_and_wait(provider)` runs `initialize` in the calling
  thread and re-raises its exception. Both take `domain=` as a keyword.
- `set_provider_and_wait` is synchronous; in an asyncio app call it at startup (a FastAPI
  lifespan, for example) or through `asyncio.to_thread`, not inside a request handler.
- `api.get_client()` or `api.get_client(domain="...")` returns a new client object each call.
  Client event handlers are stored per client object, so remove them through the same object.
- `api.shutdown()` shuts providers down and resets providers, handlers, hooks, global context,
  and the propagator. It is synchronous. Register it with `atexit` or the framework's shutdown
  hook.

## Evaluation

| Method | Returns |
|---|---|
| `client.get_boolean_value(key, default, evaluation_context=None, flag_evaluation_options=None)` | The value; the default on error. |
| `client.get_boolean_details(...)` | `FlagEvaluationDetails`: `value`, `variant`, `reason`, `error_code`, `error_message`, `flag_metadata`. |

The same pattern applies to `string`, `integer`, `float`, and `object` (a dict or list). None of
them raise. Every method has an `_async` twin (`await client.get_boolean_value_async(...)`); use
it in async code. A provider that implements only the sync resolvers still runs them on the event
loop thread when called through `_async`, so a blocking provider stays blocking.

- Integer flags need `get_integer_value`, and float flags `get_float_value`. A float method on an
  integer flag reports `TYPE_MISMATCH`.
- In 0.10.0, a `TYPE_MISMATCH` returns the provider's value rather than your default. Check
  `error_code` in the details when types may disagree.

## Context

- `EvaluationContext(targeting_key="user-123", attributes={"plan": "pro"})`. Set global context
  with `api.set_evaluation_context(...)`, client context through `client.context`, and invocation
  context as the third argument.
- Merging is per top-level attribute: a nested dict in a later level replaces the earlier one.
- Transaction context needs a propagator. Call
  `api.set_transaction_context_propagator(ContextVarsTransactionContextPropagator())` once
  (import it from `openfeature.transaction_context`), then call `api.set_transaction_context(...)`
  in request middleware: Flask `before_request`, a FastAPI or Starlette `@app.middleware("http")`,
  or Django middleware. It uses `contextvars`, so it works with threads and asyncio.
- Set transaction context on every request, including anonymous ones, with an empty
  `EvaluationContext()` when there is no user. A worker thread reused across requests otherwise
  keeps the previous request's context.

## Hooks, events, tracking

- Subclass `openfeature.hook.Hook` and override `before`, `after`, `error`, or `finally_after`.
  `before` may return an `EvaluationContext` to merge. Keep per-evaluation state in
  `hook_context.hook_data`. Register with `api.add_hooks([...])`, `client.add_hooks([...])`, or
  `FlagEvaluationOptions(hooks=[...])`.
- `openfeature.hook.logging_hook.LoggingHook` logs each stage through the `openfeature` logger.
- `api.add_handler(ProviderEvent.PROVIDER_READY, handler)` and `client.add_handler(...)` take a
  callable receiving `EventDetails`. Handlers run on a thread pool, not the caller's thread. An
  API-level handler added after readiness runs immediately only for the default provider; for a
  domain, add the handler to that domain's client.
- `client.track("checkout", evaluation_context=None, tracking_event_details=TrackingEventDetails(value=99.0).add("currency", "USD"))`.
  Provider exceptions from `track` propagate, so wrap calls whose failure must not break the
  request.

## Testing

Strategy and the cases worth covering are in the `openfeature` skill's testing reference.

- Use `InMemoryProvider` from `openfeature.provider.in_memory_provider`:
  `InMemoryProvider({"new-checkout": InMemoryFlag("on", {"on": True, "off": False})})`. The
  arguments are the default variant, then the variants; `state=InMemoryFlag.State.DISABLED` and
  `context_evaluator=` are optional. Don't mock `OpenFeatureClient` or patch `get_boolean_value`:
  that skips context merging, hooks, and error handling. Patching your own per-flag accessor is
  fine.
- Register with `api.set_provider_and_wait(...)` in a pytest fixture. `set_provider` returns
  before the provider is ready, so the first evaluation in a test can get the default.
- Reset in fixture teardown with `api.shutdown()`, which clears providers, hooks, handlers, and
  context.
- Cover the default path: evaluate a key the provider doesn't define. The call returns the code
  default with `FLAG_NOT_FOUND` in the details, and doesn't raise.
- The API is process-global. pytest-xdist workers are separate processes, so they are isolated;
  tests sharing a process that need different flags should use separate domains
  (`set_provider_and_wait(provider, domain="test-a")` with `get_client(domain="test-a")`) and
  have the code under test take the client or domain as a parameter.
- Event handlers run on a thread pool, so a test asserting that a handler ran must wait for it,
  for example with a `threading.Event`.

## Sources of truth

| Fact | Fetch |
|---|---|
| Syntax and features | `https://openfeature.dev/docs/reference/sdks/server/python.md` |
| Latest version | `pip index versions openfeature-sdk` |
| Hooks (OpenTelemetry), community providers | `https://github.com/open-feature/python-sdk-contrib` |
