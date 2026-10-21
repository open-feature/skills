# Provider skill author guide

Most applications use OpenFeature with a specific provider, and many provider maintainers
publish agent skills of their own. When both skill sets are installed, an agent should get one
consistent answer: provider specifics from the provider skill, OpenFeature API usage from the
skills in this repository. This guide defines that split and shows how to write a provider skill
that fits it. It applies to commercial vendors, open-source flag systems, and in-house providers
alike.

## Division of responsibility

| Topic | Owner |
|---|---|
| Provider package names, versions, installation | Provider skill |
| Provider construction, configuration, credentials | Provider skill |
| Paradigm of each package (server or client) and supported SDK versions | Provider skill |
| Context mapping: targeting key use, required, reserved, or renamed attributes | Provider skill |
| Supported capabilities: events, tracking, caching, bootstrap, reconciliation | Provider skill |
| Provider-specific reasons, error conditions, and flag metadata | Provider skill |
| Offline, file, or local modes for tests | Provider skill |
| Creating and managing flags, targeting rules, experiments | Provider skill |
| Registration timing, blocking versus non-blocking, domains, readiness | `openfeature` |
| Context levels, merge order, transaction propagation | `openfeature` |
| Evaluation, details, standard reasons and error codes, defaults | `openfeature` |
| Hook, event, tracking, and shutdown semantics | `openfeature` |
| Testing strategy for flagged code | `openfeature` |
| Language syntax for the OpenFeature API | `openfeature-<lang>` |

The `openfeature` skill tells agents to follow an available provider skill for provider setup
and to return to OpenFeature guidance once a provider instance exists. A provider skill
completes the handoff by ending its setup section at the provider instance.

## Provider skill content

The OpenFeature skills defer to the provider on every point the specification leaves open. A
provider skill is most useful when it answers each of these.

| Question | Why agents need it |
|---|---|
| Which package for which SDK and paradigm? | Server and client providers are not interchangeable, and agents mix them up. |
| How is the provider constructed, and which options matter? | Agents invent constructor options. |
| Where do credentials come from, and which key type belongs on a client? | Prevents server secrets in browser bundles. |
| How is `targetingKey` used? Is it required? What happens without it? | The specification assigns the key no behavior. |
| Which context attributes are required, reserved, or mapped to provider concepts? | Targeting silently fails on a wrong attribute name. |
| What happens before the provider is ready? | Some providers return `PROVIDER_NOT_READY`, others serve cached or bootstrapped values. |
| Which events are emitted: `PROVIDER_CONFIGURATION_CHANGED`, `PROVIDER_STALE`? | Decides whether event-driven refresh works. |
| Is `track` implemented, and how are events flushed? | Decides shutdown handling and serverless guidance. |
| How does context reconciliation behave on client SDKs? | Network call or local re-evaluation changes UI guidance. |
| Which flag metadata fields are populated? | Feeds telemetry hooks. |
| What offline, file, or local mode exists for end-to-end tests? | The core testing reference points here. |

## Integration

**Reference by skill name.** Name `openfeature` and the relevant `openfeature-<lang>` skill in a
cross-references section. Skill names are the stable interface. File paths inside these skills
can change without notice.

**Do not restate OpenFeature concepts.** A line such as "register the provider as described in
the `openfeature` skill" costs fewer tokens than a copied explanation and stays correct as the
specification evolves. Restated content also drifts, and agents then receive two conflicting
answers.

**Keep trigger surfaces apart.** Write the `description` around the provider's own identifiers:
product name, package names, configuration keys, and flag management tasks. Leave generic
phrases such as "evaluation context" and "flag hook" to the `openfeature` skill, so the right
skill activates for each question.

**Name the skill after the provider.** The `openfeature-` prefix is reserved for this
repository. `<provider>-openfeature` or `<provider>-flags` both work.

**Show OpenFeature API usage.** Application code in examples evaluates flags through the
OpenFeature client. A skill that steers agents to a provider-native SDK for evaluation conflicts
with these skills.

**Stop at the provider instance.** End setup examples at provider construction and a single
registration call. Leave readiness handling, context placement, hooks, and shutdown to the
OpenFeature skills unless the provider's behavior differs from the specification, and say so
explicitly where it does.

## Skeleton

```markdown
---
name: acme-openfeature
description: Acme Flags provider for OpenFeature. Use for "Acme Flags", `@acme/openfeature-server`,
  `@acme/openfeature-web`, Acme SDK keys, Acme context attributes, or Acme offline mode. For
  OpenFeature API usage, see the `openfeature` skill.
---

# Acme Flags provider

OpenFeature concepts, registration, context, hooks, events, shutdown, and testing strategy are
covered by the `openfeature` skill and the `openfeature-<lang>` skill for the language in use.
This skill covers what is specific to Acme.

## Packages
## Construction and configuration
## Context mapping
## Capabilities
## Behavior before ready
## Test modes
## Cross-references
```

## Verification

Test the pairing the same way this repository tests its own skills. Run a representative
prompt, such as "add feature flags to this service with Acme", with both skill sets installed,
and check the result against these expectations:

- Provider package, construction, and configuration match the provider skill.
- Registration, context placement, and shutdown match the `openfeature` skill.
- No guidance appears twice with different wording.
- The agent evaluates flags through the OpenFeature client.

The `provider-skill-handoff` case in `skills/openfeature/evals/evals.json` is a starting point.

## Neutrality in this repository

Skills here name no providers or vendors, link to no provider documentation, and use only the
in-memory provider or a `<provider>` placeholder in examples. The
[ecosystem page](https://openfeature.dev/ecosystem) is the single pointer to providers. Gaps in
the handoff are worth an issue in this repository; provider-specific content is not accepted.
