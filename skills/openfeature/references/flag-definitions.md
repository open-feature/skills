# Flag definitions in code

A flag has three facts that code depends on: key, type, and default value. Where those facts
live is a separate question from where the flag is evaluated. Evaluation always happens at the
point of use; see [`evaluation.md`](evaluation.md).

## Decision order

1. Follow the convention the codebase already uses. Consistency outweighs either approach.
2. When the project uses the OpenFeature CLI (a `flags.json` flag manifest and generated
   accessors), add the flag to the manifest, regenerate, and call the generated accessor. Do not
   hand-write key strings next to generated code. The `openfeature-cli` skill covers the commands.
3. In a greenfield codebase, or one with no convention yet, define each flag once as a
   lightweight typed accessor in a flags module, and call it at the point of use.
4. An inline key and default at the call site is acceptable for a short-lived flag evaluated in
   exactly one place.

## Lightweight accessor

One small function per flag that owns the key, type, and default, and evaluates on every call.

```ts
/**
 * Routes checkout through the new payment service.
 * Why: staged migration off the legacy gateway. Owner: payments. Remove after full rollout.
 * Context that matters: targetingKey (account ID), `region`.
 * Default false: the legacy gateway is the least surprising path if evaluation fails.
 */
export const newPaymentServiceEnabled = (
  client: Client,
  context?: EvaluationContext,
  options?: FlagEvaluationOptions,
) => client.getBooleanValue('new-payment-service', false, context, options);
```

- The comment is the main benefit. It records why the flag exists, who owns it, which context
  attributes targeting relies on, why the default was chosen, and when to remove it. None of
  that fits at a call site.
- Cleanup is mechanical. Delete the accessor and the compiler lists every use.
- Callers are easy to unit test by stubbing the accessor. See [`testing.md`](testing.md) for when
  to use the in-memory provider instead.
- Keep it thin. The accessor evaluates on each call and caches nothing. It passes invocation
  context and evaluation options through, and a details variant is added when callers need it. A
  generic `isEnabled(name)` helper loses type, default, and documentation per flag, and is the
  wrapper to avoid.

## Trade-offs

| | Defined once (flags module or manifest) | Defined inline at the call site |
|---|---|---|
| Default value | One per key, so error-path behavior is the same everywhere. | Can diverge between call sites without notice. |
| Key typos | Caught by the compiler or a missing symbol. | Surface at runtime as `FLAG_NOT_FOUND`, which returns the default with no exception. |
| Inventory and cleanup | One place lists every flag. Deleting the definition makes the compiler find every use. | Requires searching for string literals. |
| Documentation | Purpose, owner, relevant context, and default rationale live with the definition. | Repeated or missing at each call site. |
| Testing | Callers can stub the accessor. | Tests need a provider for every flagged path. |
| Locality | One hop from the call site to the definition. | Everything visible at the call site. |
| Change friction | Shared file can become a merge hotspot and couple unrelated modules. | None. |
| Libraries | A library keeps its own module and cannot share the application's. | No coordination needed. |

## Recommended practice

- Scope a flags module to an ownership boundary: one per service, package, or feature area. A
  single file for a whole monorepo creates the coupling the table warns about.
- Name accessors for the behavior they gate, so call sites read as intent.
- Remove the accessor when the flag is retired. A growing flags module is a visible signal of
  flag debt.

Source: [OpenFeature CLI](https://github.com/open-feature/cli) for the flag manifest and code
generation. The specification does not address code organization; this reference is guidance.
