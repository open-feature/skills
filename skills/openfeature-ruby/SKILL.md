---
name: openfeature-ruby
description: 'OpenFeature in Ruby (openfeature-sdk gem, require "open_feature/sdk"): provider registration, domains and clients, keyword-argument evaluation methods, evaluation context and thread-local transaction context, hooks, events, tracking, shutdown, isolated API instances, and testing with the in-memory provider. Use whenever Ruby code requires open_feature/sdk or a Gemfile lists openfeature-sdk, or when adding, reviewing, debugging, or testing feature flags in a Ruby, Rails, Sinatra, or Rack app that uses OpenFeature, including RSpec or Minitest tests for code that reads a flag. Also use on "OpenFeature::SDK.configure", "set_provider_and_wait", "build_client", "fetch_boolean_value", "fetch_boolean_details", "InMemoryProvider", "ThreadLocalTransactionContextPropagator". Pair with the openfeature skill for concepts. Vendor-neutral; defer to a provider skill for provider gems and configuration.'
---

# OpenFeature in Ruby

Language mechanics only. Concepts and cross-SDK behavior live in the `openfeature` skill; load it
for context levels, hook ordering, events, error codes, and testing strategy. When writing code,
check the SDK README below for anything not covered here; the gem is pre-1.0 and recent minor
releases changed behavior. Conceptual questions rarely need a fetch.

## Gem and setup

- Gem `openfeature-sdk`, loaded with `require "open_feature/sdk"`. It needs Ruby 3.4 or later.
- `OpenFeature::SDK` forwards to the singleton API, so `OpenFeature::SDK.build_client` and
  `OpenFeature::SDK::API.instance.build_client` are the same call.

## Registration and clients

- `OpenFeature::SDK.configure { |config| config.set_provider(provider) }` returns immediately and
  runs the provider's `init` on a background thread.
- `OpenFeature::SDK.set_provider_and_wait(provider)` blocks until `init` finishes and raises
  `OpenFeature::SDK::ProviderInitializationError` on failure (`error_code`, `original_error`,
  `provider`). Rescue it at boot and decide whether to continue on defaults. There is no
  `timeout:` keyword any more; older docs that show one predate 0.5.
- Domains: pass `domain: "billing"` to `set_provider` or `set_provider_and_wait`, and to
  `OpenFeature::SDK.build_client(domain: "billing")`. A client looks up its domain's provider on
  every call (since 0.7), so build clients once and reuse them; a later registration takes effect
  without rebuilding.
- Global context goes in the configure block: `config.evaluation_context = ctx`. Client context is
  `build_client(evaluation_context: ctx)` or `client.evaluation_context = ctx`.
- Rails: register in `config/initializers/openfeature.rb` and keep the client in a constant or
  module accessor rather than building one per request.
- Shutdown is `OpenFeature::SDK.shutdown`. It shuts down every provider and resets SDK state
  (providers, hooks, handlers, context, propagator), so register again afterwards if needed.

## Evaluation

Every method takes keyword arguments only: `flag_key:`, `default_value:`, and optionally
`evaluation_context:`, `hooks:`, `hook_hints:`.

```ruby
client = OpenFeature::SDK.build_client
ctx = OpenFeature::SDK::EvaluationContext.new(targeting_key: user.id, "plan" => user.plan)

enabled = client.fetch_boolean_value(flag_key: "new-checkout", default_value: false,
                                     evaluation_context: ctx)
details = client.fetch_boolean_details(flag_key: "new-checkout", default_value: false,
                                       evaluation_context: ctx)
details.value; details.reason; details.variant; details.error_code; details.flag_metadata
```

| Methods | Default type |
|---|---|
| `fetch_boolean_value` / `_details` | `true` or `false` |
| `fetch_string_value` / `_details` | `String` |
| `fetch_integer_value` / `_details` | `Integer` |
| `fetch_float_value` / `_details` | `Float` |
| `fetch_number_value` / `_details` | any `Numeric` |
| `fetch_object_value` / `_details` | `Hash` or `Array` |

- A default of the wrong type raises `ArgumentError` before evaluation, and this is the one case
  where an evaluation call raises. `default_value: nil`, `"false"` for a boolean, or `10` for a
  float all fail. Every other problem (missing flag, provider error, provider not ready) returns
  the default with `reason` `ERROR` and an `error_code`; don't wrap calls in `rescue` for that.
- When the provider returns a value of the wrong type, the client returns the default with
  `TYPE_MISMATCH`.
- Positional arguments (`fetch_boolean_value("flag", false)`) raise `ArgumentError` too.

## Context

- `EvaluationContext.new(targeting_key: "u1", "email" => "a@b.c")`. Attribute keys become strings,
  so read them back as `ctx.field("email")`, not with a symbol.
- Merging is shallow: API, then transaction, then client, then invocation; later levels win per
  top-level key.

### Transaction context

No propagator is registered by default, so `set_transaction_context` does nothing until one is.

```ruby
# config/initializers/openfeature.rb
OpenFeature::SDK.set_transaction_context_propagator(
  OpenFeature::SDK::ThreadLocalTransactionContextPropagator.new
)

# Rack middleware
class OpenFeatureContext
  def initialize(app) = @app = app

  def call(env)
    user_id = env["warden"]&.user&.id
    OpenFeature::SDK.set_transaction_context(
      OpenFeature::SDK::EvaluationContext.new(targeting_key: user_id.to_s)
    )
    @app.call(env)
  ensure
    OpenFeature::SDK.set_transaction_context(nil)
  end
end
```

- The thread-local propagator stores context per thread (fiber-local, via `Thread.current[]`).
  Puma and Sidekiq reuse threads, so clear it in `ensure`, or the next request on that thread
  evaluates with the previous user's context.
- Context doesn't follow into threads, fibers, or jobs you spawn. Pass the context explicitly or
  set it again there.
- For a different store (for example RequestStore), include
  `OpenFeature::SDK::TransactionContextPropagator` and implement `set_transaction_context` and
  `get_transaction_context`.

## Hooks

```ruby
class AuditHook
  include OpenFeature::SDK::Hooks::Hook

  def before(hook_context:, hints:)
    hook_context.hook_data_for(self)[:started] = Process.clock_gettime(Process::CLOCK_MONOTONIC)
    nil # or an EvaluationContext to merge
  end

  def finally(hook_context:, evaluation_details:, hints:)
    started = hook_context.hook_data_for(self)[:started]
  end
end
```

- Stages take keyword arguments: `before(hook_context:, hints:)`,
  `after(hook_context:, evaluation_details:, hints:)`, `error(hook_context:, exception:, hints:)`,
  `finally(hook_context:, evaluation_details:, hints:)`. Undefined stages are no-ops.
- Keep per-evaluation state in `hook_context.hook_data_for(self)`, not in instance variables: one
  hook instance serves concurrent evaluations.
- In `after`, `error`, and `finally` the hook context is deep-frozen (since 0.8), so mutating it
  raises `FrozenError`. Change context in `before` by returning a new `EvaluationContext`.
- Register with `OpenFeature::SDK.hooks << hook` (or `add_hooks`), `client.hooks << hook`, or
  `hooks: [hook]` on a call.
- A logging hook ships with the SDK: `OpenFeature::SDK::Hooks::LoggingHook.new(logger: Rails.logger)`.

## Events and tracking

- `OpenFeature::SDK.add_handler(OpenFeature::SDK::ProviderEvent::PROVIDER_READY, handler)` and
  `remove_handler`; `client.add_handler(event) { |details| ... }` for one domain. A handler for a
  state the provider is already in runs immediately. Handlers receive a hash with
  `:provider_name` and the event details.
- `client.track("checkout", evaluation_context: ctx,
  tracking_event_details: OpenFeature::SDK::TrackingEventDetails.new(value: 99.99, plan: "pro"))`.
  It returns `nil`, never raises, and is a no-op when the provider doesn't implement tracking.

## Testing

Strategy and the cases worth covering are in the `openfeature` skill's testing reference.

```ruby
provider = OpenFeature::SDK::Provider::InMemoryProvider.new(
  "new-checkout" => true,
  "banner" => OpenFeature::SDK::Provider::InMemoryProvider::Flag.new(
    variants: { "on" => "Sale", "off" => "" }, default_variant: "off",
    context_evaluator: ->(ctx) { ctx&.targeting_key == "vip" ? "on" : "off" }
  )
)
OpenFeature::SDK.set_provider_and_wait(provider)
```

- Plain values resolve with reason `STATIC`; `Flag` gives variants and targeting.
  `provider.add_flag(flag_key:, value:)` and `update_flags(hash)` change flags mid-test and emit
  `PROVIDER_CONFIGURATION_CHANGED`.
- Don't stub the client with `instance_double` or `allow(client).to receive(:fetch_boolean_value)`:
  that skips default-type checks, context merging, hooks, and error handling. Stubbing your own
  per-flag accessor is fine.
- Cover the default path: a key the provider doesn't define returns the default with
  `FLAG_NOT_FOUND` in the details and doesn't raise.
- Reset between examples with `OpenFeature::SDK.shutdown` in `after`, then register again in
  `before`. It also clears hooks, handlers, context, and the propagator.
- For parallel or fully separate state, `require "open_feature/sdk/isolated"` and
  `api = OpenFeature::SDK::Isolated.create_api`, then build clients with `api.build_client`;
  `Client.new` binds to the global API.

## Sources of truth

| Fact | Fetch |
|---|---|
| Current syntax and features (the openfeature.dev page lags; prefer this) | `https://raw.githubusercontent.com/open-feature/ruby-sdk/main/README.md` |
| SDK overview | `https://openfeature.dev/docs/reference/sdks/server/ruby.md` |
| Breaking changes between versions | `https://raw.githubusercontent.com/open-feature/ruby-sdk/main/CHANGELOG.md` |
| Latest version | `gem info openfeature-sdk --remote` |
| Hooks (OpenTelemetry and others), community providers, multi-provider | `https://github.com/open-feature/ruby-sdk-contrib` |
