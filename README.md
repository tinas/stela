<p align="center">
  <img src="assets/stela-hero.svg" width="100%" alt="Stela: guidance from the org, libraries, teams and the repo flows into one stone stela and out to Claude Code, Copilot, Cursor and AGENTS.md">
</p>

# Stela

**Guidance for coding agents, managed like dependencies.** For any language and any agent. Spec draft 0.2.

Every coding agent asks for its own file: `.claude/`, `.cursor/rules`, `.github/instructions`, `AGENTS.md`. Each is written by hand, one repository at a time. But most of what an agent needs to know is not about the repository. It is your organization's rules, your teams' conventions, and how to use the libraries you install. So the same text is copied into fifty repositories and four formats, drifts away from the code, and nobody can tell which copy is current.

Stela makes the offer agents make to a repository, *write it here and it will be read*, to everyone who owns that knowledge. A library writes its guidance once, in its package; a team, in its own repository. Every repository that depends on them gets it at the version it uses, selected for the file an agent is about to edit, in the files its agents already read. Nothing in Stela depends on one language, package manager or agent vendor, and it never runs anything it delivers.

**[Quickstart](docs/quickstart.md)** (five minutes) · [Why it is built this way](docs/philosophy.md) · [Security](docs/security.md) · [Specification](SPEC.md) · [All documentation](docs/README.md)

## A scenario

Acme runs dozens of Spring Boot services, a handful of Vue dashboards, and its own npm component library, `@acme/ui-kit`. The organization, the backend team and the frontend team each have rules that agents should follow in every repository they own. [examples/](examples/) has the company in miniature: two services and two dashboards, because the third is the same file. Every output below is real.

**1. A library ships its guidance with its code.** `@acme/ui-kit` 2.0 renamed `AcSelect`'s `options` prop to `items`, and models trained on 1.x keep writing `:options`. The library's authors write the rule next to the code, in a *stela*: a `stela.toml` that lists Markdown files and says when each one applies. It is published inside the npm package.

```toml
# node_modules/@acme/ui-kit/stela.toml
[stela]
spec = "0.2"
id = "pkg:npm/@acme/ui-kit"

[[inscription]]                         # one unit of guidance
path = "agents/index.md"                # "Pass choices to AcSelect with :items. The options prop was removed in 2.0."
description = "Ac* component index and prop conventions"
when.paths = ["**/*.vue"]               # only for Vue files

# The real file also has a check and an eval for this rule: step 5.
```

**2. Each repository says whose guidance it reads.** Every Acme dashboard has this `stela.toml`, apart from its `id` and any notes about itself; every service has the same with the backend team's stela. Each `from` names one source: a package, or a repository pinned to a tag like a dependency. Nothing else is read, so a package that turns malicious cannot put text in front of your agents unless you named it, and only this file can make a command run:

```toml
# dashboards/campaign-dashboard/stela.toml
[stela]
spec = "0.2"
id = "pkg:github/acme/campaign-dashboard"

[[use]]                                 # guidance shipped inside Acme's own packages
from = "pkg:npm/@acme/*"
checks.semgrep = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]

[[use]]                                 # community guides for open-source packages, such as TanStack Query
from = "pkg:github/acme/community-guides@v1.0.0"

[[use]]                                 # the organization's rules
from = "pkg:github/acme/org-stela@v3.1.0"
checks.semgrep = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]

[[use]]                                 # the frontend team's conventions
from = "pkg:github/acme/frontend-stela@v1.2.0"
checks.semgrep = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]

# Notes about this dashboard alone follow as [[inscription]] tables, as in the library's stela above.
```

Sources are read in order, and the later one wins a conflict, as stylesheets do in CSS: what others wrote first, Acme's own last, and the dashboard's own notes after everything. In [examples/](examples/), the shared stelas are folders next to the apps, so each `from` there is a path such as `../../shared/org-stela`, with the purl above in a comment.

When the frontend team changes a rule, it tags `v1.3.0` once, and each dashboard's next dependency update moves its `from` to `@v1.3.0`.

**3. Ask what applies to a file:**

<!-- doctest: cwd=examples/dashboards/campaign-dashboard -->
```console
$ stela resolve src/modules/campaigns/campaign-filters.vue --task feature
target   src/modules/campaigns/campaign-filters.vue  task: feature
imports  @acme/ui-kit 2.0.0, @tanstack/vue-query 5.62.0

active (8), general → specific
  ● pkg:npm/@acme/ui-kit#index                               package    always     @acme/ui-kit 2.0.0 is installed; path matches **/*.vue
  ● pkg:npm/@acme/ui-kit#select-items                        package    check      @acme/ui-kit 2.0.0 is installed; path matches **/*.vue
  ● pkg:github/acme/community-guides#tanstack-query-keys     use        always     imports @tanstack/vue-query 5.62.0
  ● pkg:github/acme/org-stela#principles                     use        always     applies everywhere
  ● pkg:github/acme/org-stela#no-secrets                     use        check      applies everywhere
  ● pkg:github/acme/frontend-stela#vue                       use        always     path matches **/*.vue
  ● pkg:github/acme/campaign-dashboard#module-architecture   workspace  always     path matches src/modules/**
  ● pkg:github/acme/campaign-dashboard#query-conventions     workspace  always     imports @tanstack/vue-query 5.62.0

excluded (8)
  ○ pkg:npm/@acme/ui-kit#select-filter                       evals are run, not loaded
  ○ pkg:github/acme/community-guides#tanstack-migrate-v4-v5  only for task upgrade
  ○ pkg:github/acme/community-guides#ag-grid-single-entry    target does not import ag-grid-enterprise
  ○ pkg:github/acme/community-guides#spring-boot-patterns    org.springframework.boot/spring-boot is not installed
  ○ pkg:github/acme/community-guides#arrow-memory            arrow is not installed
  ○ pkg:github/acme/org-stela#review                         only for task review
  ○ pkg:github/acme/frontend-stela#e2e                       path does not match e2e/**
  ○ pkg:github/acme/frontend-stela#no-fixed-waits            path does not match e2e/**
```

The ui-kit guide applies because 2.0.0 is installed and the file is Vue. A community guide for TanStack Query applies because the file imports it. AG Grid is installed but not imported here, so its guide stays out, and the frontend team's end-to-end conventions wait for files under `e2e/`.

The billing dashboard has the same `stela.toml`, but it still runs ui-kit 1.4, so its agents get the guide that 1.4 shipped, which says `:options`:

<!-- doctest: cwd=examples/dashboards/billing-dashboard -->
```console
$ stela resolve src/views/invoice-list.vue | grep ui-kit
imports  @acme/ui-kit 1.4.2
  ● pkg:npm/@acme/ui-kit#index                               package    always     @acme/ui-kit 1.4.2 is installed; path matches **/*.vue
```

**4. Write it where agents read it, and lock it:**

<!-- doctest: skip: shortened, with comments -->
```console
$ stela sync
wrote AGENTS.md                         # the manifest: what to read, when, and where; your own text is kept
wrote CLAUDE.md                         # imports AGENTS.md, so Claude Code reads it too
wrote .claude/rules/stela-….md          # path-scoped: "before you edit this file, read …"
wrote .github/instructions/stela-….md   # the same, for GitHub Copilot
wrote .cursor/rules/stela-….mdc         # the same, for Cursor
wrote .agents/skills/…/                 # skills, where agents discover them
wrote stela.lock
```

Every guidance text exists once: the generated files name it and never copy it. Another stela's file is copied once into `.stela/`, which, like `node_modules`, is not committed. `stela.lock` records a content digest of every stela, the version of each package, and the commit each repository's tag resolved to. When `@acme/ui-kit` 3.0 is released, the dependency update's pull request also shows that the guidance changed, and `stela diff` (or the GitHub Action, as a comment) says how.

**5. Guidance is tested, not trusted.** A rule that must always hold becomes a *check*: a linter you already run, configured by the stela, run by a hook after every agent edit. Any stela but the app's own supplies only the check's configuration; the app's `stela.toml` decides how the tool runs. A stela can also carry *evals*: a task, a starting fixture and assertions, run with your agent in the owner's CI. The ui-kit eval asks for a status filter. An app runs another stela's eval only when it names it:

<!-- doctest: skip: needs a real agent; CI runs the same eval with a stand-in that needs no API key -->
```console
$ stela eval --only pkg:npm/@acme/ui-kit --agent "claude -p --permission-mode acceptEdits {prompt}"
PASS  pkg:npm/@acme/ui-kit#select-filter  (covers index)
      ✓ src/Filters.vue contains 'AcSelect'
      ✓ src/Filters.vue matches /:items=/
      ✓ src/Filters.vue does not match /:options=/
```

If the guide still said `:options`, the eval would fail before the release does:

```console
FAIL  pkg:npm/@acme/ui-kit#select-filter  (covers index)
      ✓ src/Filters.vue contains 'AcSelect'
      ✗ src/Filters.vue does not match /:items=/
      ✗ src/Filters.vue matches /:options=/
```

## The same, in any language

Nothing above is specific to JavaScript. Selection runs on facts every language has: the file's path and imports, the dependencies the build uses, and the task. Here is the backend team's rule for a SQL migration in a Spring service. SQL has no imports and no package manager; the rule applies because of the file's path, and because Flyway is in the service's build:

<!-- doctest: cwd=examples/services/campaign-service -->
```console
$ stela resolve src/main/resources/db/migration/V42__add_budget_daily_cap.sql
target   src/main/resources/db/migration/V42__add_budget_daily_cap.sql  task: -
imports  none

active (4), general → specific
  ● pkg:github/acme/org-stela#principles                     use        always     applies everywhere
  ● pkg:github/acme/org-stela#no-secrets                     use        check      applies everywhere
  ● pkg:github/acme/backend-stela#migrations                 use        always     org.flywaydb/flyway-core 10.20.1; path matches **/db/migration/**
  ● pkg:github/acme/campaign-service#budget-domain           workspace  always     applies everywhere

excluded (10)
  ○ pkg:github/acme/community-guides#tanstack-query-keys     @tanstack/vue-query is not installed
  ○ pkg:github/acme/community-guides#tanstack-migrate-v4-v5  @tanstack/vue-query is not installed
  ○ pkg:github/acme/community-guides#ag-grid-single-entry    ag-grid-enterprise is not installed
  ○ pkg:github/acme/community-guides#spring-boot-patterns    path does not match **/*.java, **/*.kt, **/*.kts
  ○ pkg:github/acme/community-guides#arrow-memory            arrow is not installed
  ○ pkg:github/acme/org-stela#review                         only for task review
  ○ pkg:github/acme/backend-stela#service-layer              path does not match **/*.java, **/*.kt, **/*.kts
  ○ pkg:github/acme/backend-stela#append-only                evals are run, not loaded
  ○ pkg:github/acme/backend-stela#transactional-private      path does not match **/*.java
  ○ pkg:github/acme/backend-stela#integration-test           path does not match **/*.java, **/*.kt, **/*.kts
```

A library ships its stela in its package, in every ecosystem Stela reads, and each application gets the guidance for the version it has installed:

| Ecosystem | Where a library's stela ships | Where Stela reads the installed version |
|---|---|---|
| npm | at the package root | `node_modules/`, `package-lock.json` |
| Maven, Gradle | in the jar, under `META-INF/stela/` | `gradle.lockfile`, or a CycloneDX SBOM from the build, listed in `facts.sbom` |
| PyPI | in an import package, such as `acme_billing/stela.toml` | `.venv/`, `uv.lock`, `poetry.lock`, a pinned `requirements.txt` |
| Go | at the module root | `go.mod` |
| Cargo | at the crate root | `Cargo.lock` |
| Dart, Flutter | at the package root | `pubspec.lock` |
| Conan | (planned; use a community or team guide) | `conan.lock` |

A library that already ships Agent Skills or docs in its package lists them in a `stela.toml`, without moving them. For open-source packages that ship nothing yet, anyone can write a guide as an ordinary stela, each part naming its package and versions in `when.imports`, the way DefinitelyTyped does for TypeScript types. [docs/ecosystems.md](docs/ecosystems.md) covers each ecosystem.


## For library authors

Your users' agents keep writing the API you removed two versions ago, and you cannot edit their `AGENTS.md`. Put a `stela.toml` next to your guidance and publish it with your package: at the package root for npm, Go, Cargo and Dart, under `META-INF/stela/` in a jar, inside your import package for PyPI. It needs two tables, `[stela]` and `[[inscription]]` ([SPEC.md, Part I](SPEC.md#part-i-writing-a-stela)). Every app that names your package in a `[[use]]` `from` then gets the guidance for the version it installed, selected for the files it applies to, in every agent it uses. Your stela can never run code on its machines: it supplies text and configuration, nothing else. [docs/library-authors.md](docs/library-authors.md) takes you through it.

## The model

| Word | Meaning |
|---|---|
| **stela** | A folder with a `stela.toml` and the files it lists. An organization, a team, a library or a repository owns one. |
| **inscription** | One unit of guidance in a stela: `instructions` (Markdown), a `skill` ([Agent Skills](https://agentskills.io)), a `check` (a linter configuration) or an `eval`. |
| **source** | How a stela is reached: the **workspace** itself, or through a `from` in `[[use]]`: a repository or folder (**use**), or an installed package's own stela (**package**). Guides that others write for a package are ordinary stelas. Nothing else is read. |
| **precedence** | The order of declaration, as in CSS: the `[[use]]` entries in order, then the workspace's own inscriptions. When guidance conflicts, the later one wins. |
| **facts** | What selection runs on: the installed dependencies as [purls](https://github.com/package-url/purl-spec), the file's path and imports, and the task. Reading facts is the only ecosystem-specific part. |

If you have used a package manager, you already know how it fits together:

| Stela | You already know it as | Committed? |
|---|---|---|
| `stela.toml` | `package.json`, `pom.xml`, `Cargo.toml`, `go.mod`: what you want | Yes |
| `stela.lock` | `package-lock.json`, `gradle.lockfile`, `Cargo.lock`, `go.sum`: exactly what you got | Yes |
| `.stela/` | `node_modules`: the one copy of each guide that other stelas deliver | No |
| `AGENTS.md`, `CLAUDE.md`, rule files | generated code: they name each guide and where it is | Yes: the generated blocks are marked |
| `stela sync` | `npm install`, `cargo build`, `go mod tidy`: resolves, and updates the lock when needed | |
| `stela install` | `npm ci`, `cargo fetch --locked`, `go mod download`: follows the lock and changes nothing committed | |
| `stela update` | `npm update`, `cargo update`, `go get -u`: moves each repository to the commit its tag names now | |

## How agents get it

An agent does not run Stela: it reads files.

| Layer | Who does it | What happens |
|---|---|---|
| **Read** | Nobody: `stela sync` already wrote the files | Each agent loads what it always loads: `AGENTS.md`, `CLAUDE.md`, and the path-scoped rules in `.claude/rules`, `.github/instructions` and `.cursor/rules`, which load only for matching files. They name each guide; Claude Code and Copilot's CLI import the always-on ones on their own. |
| **Ask** | The agent, when it needs to | Conditional guidance appears as "When …, read …" pointers, and skills are in the folders where agents discover them. An agent can also run `stela resolve <file> --task <task>`. |
| **Enforce** | Hooks and CI, not the agent's goodwill | `stela check` runs the checks; as a Claude Code hook, a failure goes back to the agent. In CI, `stela sync --frozen` fails when guidance changed without a sync. |

The repository's own guidance is read where it is. Other stelas' guidance is in `.stela/` once `stela install` has run, from a session hook or a setup step. Until it has, the generated files tell the agent that the guidance is missing, and to tell you.

## Where Stela runs

| When | What runs |
|---|---|
| Dependencies change | `stela sync`: from an npm `postinstall` script, the dependency-update job, or by hand |
| An agent session starts | `stela install`: from a session hook (`--hook`, which tells the agent what is still missing) or a cloud agent's setup step. It never changes committed files, so a fresh clone cannot lose guidance. |
| A pull request is opened | the GitHub Action, or `stela sync --frozen` and a check that nothing changed (`git status --porcelain`), in any CI |
| An agent edits a file | `stela check --hook`, whose failures go back to the agent |

Hooks are always the workspace owner's: a dependency can never install one. [docs/getting-started.md](docs/getting-started.md) sets all of this up.

## Secure by default

Guidance is text that reaches an agent acting with your permissions, so Stela starts with the defaults that package managers had to add later:

- **Nothing is read unless you declare it.** A package's guidance is read only if a `from` in `[[use]]` names it, and `stela sync` names the packages it left out. A `stela.toml` in a folder you did not declare is never read.
- **Nothing runs.** A resolver never executes what a stela ships. Only your `stela.toml` names a command: another stela's check runs only a tool its `[[use]]` entry allows, with your arguments, never a program from inside your workspace. A dependency can never install a hook.
- **Nothing changes unseen.** `stela.lock` pins every commit and digest, a moved tag changes nothing, and every change to guidance shows up in the pull request.
- **Nothing hides.** Guidance from a package with invisible Unicode, which a model reads and a reviewer does not see, is not delivered.
- **You decide whom to believe**, down to signed repositories and labelers you follow, and your own rules always win: a package can only add guidance, never override or lock it.

[docs/security.md](docs/security.md) goes through each threat, and what you can add.

## Try it

The resolver needs Python 3.11 or newer and git, and nothing else from your stack. Spec 0.2 is a pre-release, installed from its tag (it is not on PyPI yet); the command is `stela`:

```bash
pipx install "git+https://github.com/tinas/stela@v0.2.0-alpha.1#subdirectory=impl/python"
```

Or run it from a checkout, without installing:

```bash
git clone https://github.com/tinas/stela && cd stela
bin/stela resolve src/modules/campaigns/campaign-filters.vue --task feature --root examples/dashboards/campaign-dashboard
bin/stela resolve src/main/resources/db/migration/V42__add_budget_daily_cap.sql --root examples/services/campaign-service
bin/stela resolve src/aggregate.cpp --root examples/report-engine
```

[examples/README.md](examples/README.md) walks through the whole company.

## Documents

Start at [docs/](docs/README.md), which says what to read for what you want to do.

- **Guides:** [quickstart](docs/quickstart.md), [getting started](docs/getting-started.md), [library authors](docs/library-authors.md), [writing guidance](docs/writing-guidance.md), [adopting it in an organization](docs/adopting.md), [ecosystems](docs/ecosystems.md)
- **Reference:** [`stela.toml`](docs/stela-toml.md), every key explained; [SPEC.md](SPEC.md), the protocol; [commands](docs/cli.md); [schema/](schema/); [conformance/](conformance/); [impl/](impl/), the resolvers
- **Background:** [philosophy](docs/philosophy.md), [security](docs/security.md), [questions](docs/faq.md), [decisions](docs/decisions.md), [roadmap](docs/roadmap.md), [CHANGELOG.md](CHANGELOG.md)

## What Stela is not

Stela does not let agents talk to each other (see A2A), does not call tools (see MCP), and is not a memory store. It answers one question: *what should an agent know before it touches this file?*

## Status

Draft. We are building in the open. The specification, the reference resolver and the decision log change together, and breaking changes are expected before 1.0. Issues and discussion are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[Apache-2.0](LICENSE)
