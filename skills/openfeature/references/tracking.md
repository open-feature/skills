# Tracking

Tracking records that a subject performed an action, so a flag management or experimentation
system can relate the action to earlier flag evaluations. It closes the loop for experiments:
evaluate a flag, show a variant, then track the outcome.

## API

The client exposes `track` with a tracking event name (required), evaluation context (server
SDKs only, optional), and tracking event details (optional). Details hold an optional numeric
`value`, such as a purchase amount, plus custom fields. `track` returns nothing. The
specification says it must not throw, but Java and .NET reject an empty event name with an
exception, and Java, .NET, and Python let provider exceptions propagate.

## Behavior

- Context for `track` merges API, transaction, client, then invocation, the same order as
  evaluation without hooks (.NET currently omits transaction context; pass those attributes as
  invocation context there). The provider attributes the event to the subject through
  `targetingKey`, so tracking calls need the same key the evaluation used.
- When the provider does not implement tracking, `track` is a no-op. Code that calls it stays
  portable across providers.
- Delivery, batching, and flushing belong to the provider. Providers typically flush pending events on shutdown; see
  [`shutdown.md`](shutdown.md).
- Hooks do not run for `track`.

## Recommended practice

- Call `track` when the outcome happens, after the flagged behavior, from the same client or
  domain that evaluated the flag.
- Name events for the action (`checkout-completed`), independent of any flag key, so one event
  can serve several experiments.
- Send only what the experiment needs. Product analytics remains a separate concern.

Source: [tracking](https://openfeature.dev/specification/sections/tracking) and [provider tracking support](https://openfeature.dev/specification/sections/providers#27-tracking-support).
