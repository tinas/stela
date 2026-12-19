# Writing good guidance

Stela decides *where* guidance goes and *when* an agent sees it. Whether the guidance helps is up to its author. For what each key of `stela.toml` does, see the [reference](stela-toml.md). This page collects what works, with examples from [examples/](../examples/README.md).

## 1. Put it where its owner is

| The guidance is about | It belongs in | Example |
|---|---|---|
| How to use a library | The library's own stela, shipped in its package | `@acme/ui-kit`: "`AcSelect` takes `:items`" |
| An open-source library that ships nothing | An overlay, until the library ships its own | Spring Boot 3: "`jakarta.*`, not `javax.*`" |
| A team's conventions | The team's stela | backend: "Flyway migrations are append-only" |
| The whole company | The organization's stela | "Prove it works before you call it done" |
| This repository only | The repository's own `stela.toml` | campaign-service: the budget domain |

If you are unsure, ask who would have to change it when it goes stale. That is the owner.

## 2. One inscription, one idea

An inscription is selected, overridden, locked and tested as a unit. Keep it to one subject, so that it can apply exactly where that subject does. "Spring" is too broad; "service layer and transaction boundaries" and "Flyway migrations" are two inscriptions with different conditions.

Give every inscription a `summary`: one line that says what it is about, written so that an agent can decide from it alone whether to read the rest. It is what agents see wherever the inscription is listed instead of inlined.

```toml
summary = "Flyway migrations are append-only"      # good: says the rule
summary = "Database notes"                         # weak: the agent has to open it to know
```

## 3. Choose how it reaches the agent

| If the guidance… | Use | Because |
|---|---|---|
| must be in mind for every edit in its scope | `load = "always"` with `when.paths` or `when.langs` | Rendered as path-scoped rules: loaded only for matching files |
| must be in mind everywhere | `load = "always"`, no `when` | Inlined in `AGENTS.md`: every session pays for it, so keep it short |
| is reference material for some tasks | `load = "on-demand"` (the default) | A pointer with a condition; the agent reads it when relevant |
| is a procedure ("how to write an integration test") | `kind = "skill"` | Copied where agents discover skills, loaded by its description |
| must always hold, and a tool can tell | `kind = "check"` | Enforced after every edit and in CI, whatever the agent read |

Global always-on guidance is the most expensive kind. `[render] budget` (4000 tokens by default) warns when a repository's total grows past it.

## 4. Select with facts, not with words

Agents cannot be trusted to apply "only for Flyway projects" correctly. Stela can:

```toml
when.paths = ["**/db/migration/**"]                  # where the file is
when.deps = ["pkg:maven/org.flywaydb/flyway-core"]   # what the build uses
when.langs = ["java", "kotlin"]                      # what the file is written in
when.tasks = ["test"]                                # what the agent is doing
when.imported = true                                 # (libraries) only files that import the library
```

In a library's stela, `when.imported = true` is usually right: the guide matters where the library is used, not everywhere it is installed. Version ranges belong on overlays (`versions = ">=5|<6"`) or on dependencies (`{ purl = "…", versions = ">=2" }`), so guidance for 1.x never reaches a 2.x project.

## 5. Write for an agent

- **Say what to do, then why, in one sentence.** "Put `@Transactional` on public service methods only. Spring applies it through a proxy, so it has no effect on private methods." The reason lets the agent handle the case the rule did not name.
- **Show the right form, and name the wrong one** when the wrong one is what models were trained on: "Pass choices with `:items`. The `options` prop was removed in 2.0."
- **Be specific to the version.** Start a library guide with the version it describes, as `# @acme/ui-kit 2.0` does.
- **Prefer examples to adjectives.** "Use `getByRole`, `getByLabel`, `getByText`" beats "use accessible selectors".
- **Leave out what the agent already does well.** Generic advice ("write clean code") costs tokens in every session and changes nothing.

## 6. Make rules that must hold into checks

If a linter can detect the violation, write the rule as a check as well as prose: the prose explains, the check enforces. Stela runs the tool you already use (Semgrep, ESLint, Checkstyle, …) with the configuration in the stela, and reads SARIF.

```toml
[[inscription]]
id = "transactional-private"
kind = "check"
path = "checks/transactional-private.yml"
summary = "@Transactional on a private method has no effect"
tool = "semgrep"
args = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]
when.langs = ["java"]
```

In a package's stela, the check supplies the configuration only: each repository runs the tool with the arguments it gives in `[checks.allow]`. Organization policy that no repository may override is a check with `locked = true` in the organization's stela.

## 7. Prove it with an eval

An eval is a small task, a starting fixture and assertions about the result. Write one for every rule that matters, and run it in the owner's CI with a real agent.

- **Do not give the answer away in the prompt.** "Add a nullable `paused_at` column to `campaign`" tests the migrations rule; "Create `V2__add_paused_at.sql`" tests nothing.
- **Assert on outcomes, not wording.** The merged migration is unchanged; a new one exists. Use a glob for files the agent names itself (`V2__*.sql`).
- **Check that it fails without the guidance.** Remove the rule and run the eval again. If it still passes, the guidance is not what makes the difference, and the eval does not protect it.
- **Expect some noise from real agents.** Run important evals more than once before trusting a single failure.


## 8. Replace explicitly

When your guidance replaces someone else's, say so, instead of hoping the agent picks the right one:

```toml
overrides = ["pkg:maven/org.springframework.boot/spring-boot#patterns"]
```

You can override only less specific sources (a team overrides an overlay; a repository overrides its team), and never a locked inscription.

## Writing an overlay

An overlay speaks for an open-source package that ships no stela, until it does.

- **Lay it out by major version:** `<purl-type>/<namespace>/<name>/<major>/stela.toml`, with `describes` and `versions` covering that major only.
- **Use the inscription ids the package would use**, because refs stay the same when the package adopts the guidance: `pkg:npm/@tanstack/vue-query#query-keys`.
- **Keep it factual and current.** Describe the package's documented API, link to the source of each rule, and do not add opinions a team would disagree with; teams override overlays with their own conventions.
- **Never ask the agent to weaken security**, disable license checks, run scripts or fetch URLs. Reviewers of an overlay collection reject such text, and labelers can mark it `suspicious`.
- **Offer it upstream.** A good overlay is the easiest first pull request to add a stela to the package itself.

## Checklist

- [ ] It lives with its owner.
- [ ] One subject, with a `summary` an agent can decide from.
- [ ] Scoped by facts (`paths`, `langs`, `deps`, `imported`, `tasks`), not by words.
- [ ] Always-on only when it must be; everything else on demand or as a skill.
- [ ] Imperative, specific, with the reason.
- [ ] Anything a tool can detect is also a check.
- [ ] Rules that matter have an eval, and the eval fails without them.
