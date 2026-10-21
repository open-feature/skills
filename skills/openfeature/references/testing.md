# Testing

Flagged code has at least two paths. Tests pin the flag value per test so each path runs
deterministically, without a network call to a flag system.

## Unit tests

Register an in-memory or test provider and leave application code unchanged. The specification
asks every SDK to ship an in-memory provider: it takes a flag set at construction, supports
context-based evaluation through callbacks, and emits `PROVIDER_CONFIGURATION_CHANGED` when the
flag set is updated. Several SDKs add test helpers on top, such as a per-test provider safe for
parallel tests (Go), a test context provider for components (React), and a JUnit extension
(Java). Check the SDK skill or SDK page for the current helper.

Prefer these over mocking the OpenFeature client. A mocked client skips context merging, hooks,
type checking, and error handling, so the test stops exercising real evaluation behavior.

Stubbing a per-flag accessor (see [`flag-definitions.md`](flag-definitions.md)) is a different
case and works well for unit tests of calling code, since the stub replaces application code and
leaves the SDK alone. Cover the accessors themselves, context-dependent behavior, hooks, and
events with the in-memory provider.

## Isolation

The API is a global singleton, which leaks state between tests.

- Reset between tests with API shutdown or the SDK's clear functions, then register a fresh
  provider.
- Use set-and-wait in setup so evaluations do not race initialization.
- For parallel tests, bind each test or suite to its own domain, or use the SDK's parallel-safe
  test provider.

## Cases worth covering

| Case | How |
|---|---|
| Each variant | One test per flag value that changes behavior. |
| Outage path | No flag defined, so the code default is returned. Confirms the default is safe. |
| Targeting-dependent logic | In-memory flag with a context callback, then evaluate with different context. |
| Reaction to flag changes | Update the in-memory flag set and assert on the `PROVIDER_CONFIGURATION_CHANGED` handler or re-render. |
| Custom hooks | Register the hook with the in-memory provider and assert on its side effects, including the `error` stage through a missing flag or a type mismatch. |
| Tracking | A minimal test provider that records `track` calls. |

## End-to-end tests

Run the application with a real provider pointed at a controlled flag source, so provider
configuration, context mapping, and initialization are exercised. Many providers offer a file,
offline, or local mode for this; the provider skill or provider README documents which exist.
Where the test needs to force a variant for one run, target on a context attribute set only by
the test, such as a test user ID, instead of changing flag state shared with other runs.

The OpenFeature project maintains Gherkin suites (specification appendix B) that SDKs run against
their in-memory provider. They verify SDK conformance and are not meant for application tests.

Source: [in-memory provider](https://openfeature.dev/specification/appendix-A#in-memory-provider) and [Gherkin suites](https://openfeature.dev/specification/appendix-B).
