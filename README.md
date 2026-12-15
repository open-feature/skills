# OpenFeature Agent Skills

> [!WARNING]
> These skills are in active development. Skill names, content, and structure may change without
> notice. Try them out and [open an issue](https://github.com/open-feature/skills/issues) with
> feedback.

AI coding agents write plausible OpenFeature code that fails in quiet ways: evaluating before the
provider is ready, passing per-call context to a client SDK, storing per-evaluation state on a
shared hook. These [Agent Skills](https://agentskills.io/specification) give agents the
specification-level facts and project-recommended practices they tend to miss, in a form that
costs few tokens.

The skills are vendor-neutral. They cover OpenFeature API usage in application code and hand off
to provider skills for anything provider-specific. Managing flags in a flag management system and
authoring providers are out of scope.

In evals across 50 tasks in 10 languages, the skills raised the share of expectations met from
65% to 98% on Claude Sonnet and from 50% to 96% on Claude Haiku, at roughly twice the tokens per
session. [CONTRIBUTING.md](CONTRIBUTING.md#eval-evidence) describes how the evals run.

## Installation

### skills.sh

```bash
npx skills add https://github.com/open-feature/skills
```

### Claude Code

```bash
/plugin marketplace add open-feature/skills
```

Then install the core skill and the SDK skill for the language in use:

```bash
/plugin install openfeature@openfeature-skills
/plugin install openfeature-js@openfeature-skills
```

## Available skills

| Skill | Description |
|---|---|
| [`openfeature`](skills/openfeature/SKILL.md) | Core concepts and SDK-agnostic behavior: providers, context, evaluation, hooks, events, tracking, shutdown, client versus server SDKs, testing. |
| [`openfeature-cli`](skills/openfeature-cli/SKILL.md) | OpenFeature CLI: flag manifest, generated accessors, pull and push, CI checks. |
| [`openfeature-dart`](skills/openfeature-dart/SKILL.md) | Dart and Flutter: server SDK and client SDK. |
| [`openfeature-dotnet`](skills/openfeature-dotnet/SKILL.md) | .NET SDK and OpenFeature.Hosting. |
| [`openfeature-go`](skills/openfeature-go/SKILL.md) | Go SDK. |
| [`openfeature-java`](skills/openfeature-java/SKILL.md) | Java SDK. |
| [`openfeature-js`](skills/openfeature-js/SKILL.md) | JavaScript and TypeScript: Node.js server SDK, web SDK, React SDK. |
| [`openfeature-kotlin`](skills/openfeature-kotlin/SKILL.md) | Kotlin SDK for Android and Kotlin Multiplatform clients. |
| [`openfeature-python`](skills/openfeature-python/SKILL.md) | Python SDK. |
| [`openfeature-ruby`](skills/openfeature-ruby/SKILL.md) | Ruby SDK. |
| [`openfeature-swift`](skills/openfeature-swift/SKILL.md) | Swift SDK for iOS, macOS, watchOS, and tvOS. |

## Design

The core skill holds concepts once. Its `SKILL.md` lists the behavior agents most often get
wrong and routes to one reference per topic, so an agent loads only what the task needs. SDK
skills hold language mechanics and known pitfalls, and refer to the core skill by name for
concepts. Both point at upstream sources (the specification and the SDK pages on
[openfeature.dev](https://openfeature.dev)) for syntax and versions, since copied API surface
goes stale.

Provider maintainers can build on these skills without restating them. [`docs/provider-skills.md`](docs/provider-skills.md)
describes the division of responsibility.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). New SDK skills are welcome; open an issue first to agree
on scope.

## License

[Apache-2.0](LICENSE)
