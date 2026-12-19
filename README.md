<p align="center">
  <img src="assets/stela-hero.svg" width="100%" alt="Stela: guidance from the org, libraries, teams and the repo flows into one stone stela and out to Claude Code, Copilot, Cursor and AGENTS.md">
</p>

# Stela

**Guidance for coding agents, managed like dependencies.** For any language and any agent. Spec draft 0.1.

Every coding agent asks for its own file: `.claude/`, `.cursor/rules`, `.github/instructions`, `AGENTS.md`. Each is written by hand, one repository at a time. But most of what an agent needs to know is not about the repository. It is your organization's rules, your teams' conventions, and how to use the libraries you install. So the same text is copied into fifty repositories and four formats, drifts away from the code, and nobody can tell which copy is current.

Stela makes the offer agents make to a repository, *write it here and it will be read*, to everyone who owns that knowledge. A library writes its guidance once, in its package; a team, in its own repository. Every repository that depends on them gets it at the version it uses, selected for the file an agent is about to edit, in the files its agents already read. Nothing in Stela depends on one language, package manager or agent vendor, and it never runs anything it delivers.

**[Quickstart](docs/quickstart.md)** (five minutes) · [Why it is built this way](docs/philosophy.md) · [Security](docs/security.md) · [Specification](SPEC.md) · [All documentation](docs/README.md)

## A scenario

Acme builds a Vue app on its own component library, `@acme/ui-kit`, and also runs Spring services with SQL migrations and a C++ engine. Its UI, backend and QA teams each keep agent notes their own way. The whole company is in [examples/](examples/), and every output below is real.

**1. The library ships its guidance with its code.** `@acme/ui-kit` 2.0 renamed `AcSelect`'s `options` prop to `items`, and models trained on 1.x keep writing `:options`. The library's authors write the rule next to the code, in a *stela*: a `stela.toml` that lists Markdown files and says when each one applies. It is published inside the npm package.

```toml
# node_modules/@acme/ui-kit/stela.toml
[stela]
spec = "0.1"
id = "pkg:npm/@acme/ui-kit"

[[inscription]]                         # one unit of guidance
id = "index"
kind = "instructions"
path = "agents/index.md"                # "Pass choices to AcSelect with :items. The options prop was removed in 2.0."
load = "always"
when.langs = ["vue"]
```

**2. The app says whose guidance it takes.** Packages are trusted explicitly, so a package that turns malicious cannot put text in front of your agents; the organization's and teams' stelas are pinned like any other dependency:

```toml
# ui-app/stela.toml
[stela]
spec = "0.1"
id = "pkg:github/acme/ui-app"

[trust]
packages = ["pkg:npm/@acme/*"]          # the packages whose guidance this app reads

[[use]]
git = "https://github.com/acme/org-stela"
rev = "v3.1.0"

[[use]]
git = "https://github.com/acme/qa-stela"
rev = "v1.2.0"
```

**3. Ask what applies to a file:**

<!-- doctest: cwd=examples/ui-app -->
```console
$ stela resolve src/modules/campaigns/campaign-filters.vue --task feature
target   src/modules/campaigns/campaign-filters.vue  [ts, vue]  task: feature
imports  @acme/ui-kit 2.0.0, @tanstack/vue-query 5.62.0

active (7), general → specific
  ● pkg:npm/@tanstack/vue-query#query-keys      overlay    on-demand  @tanstack/vue-query 5.62.0 is installed; target imports @tanstack/vue-query
  ● pkg:npm/@acme/ui-kit#index                  dependency always     @acme/ui-kit 2.0.0 is installed; lang vue
  ● pkg:npm/@acme/ui-kit#select-items           dependency check      @acme/ui-kit 2.0.0 is installed; lang vue
  ● pkg:github/acme/org-stela#principles        use        always     applies everywhere
  ● pkg:github/acme/org-stela#no-secrets        use        check      applies everywhere
  ● pkg:github/acme/ui-app#module-architecture  workspace  always     path matches src/modules/**
  ● pkg:github/acme/ui-app#query-conventions    workspace  on-demand  imports @tanstack/vue-query 5.62.0

excluded (6)
  ○ pkg:npm/@tanstack/vue-query#migrate-v4-v5   only for task upgrade
  ○ pkg:npm/ag-grid-enterprise#single-entry     target does not import ag-grid-enterprise
  ○ pkg:npm/@acme/ui-kit#select-filter          evals are run, not loaded
  ○ pkg:github/acme/org-stela#review            only for task review
  ○ pkg:github/acme/qa-stela#e2e                path does not match e2e/**
  ○ pkg:github/acme/qa-stela#no-fixed-waits     path does not match e2e/**
```

The ui-kit guide applies because 2.0.0 is installed and the file is Vue. A community guide for TanStack Query applies because the file imports it. AG Grid is installed but not imported here, so its guide stays out, and the QA team's conventions wait for files under `e2e/`.

**4. Write it where agents read it, and lock it:**

<!-- doctest: skip: shortened, with comments -->
```console
$ stela sync
wrote AGENTS.md                         # read by Codex, Copilot, Cursor and others; your own text is kept
wrote CLAUDE.md                         # imports AGENTS.md, so Claude Code reads it too
wrote .claude/rules/stela-….md          # path-scoped: loaded only for matching files
wrote .github/instructions/stela-….md   # the same, for GitHub Copilot
wrote .cursor/rules/stela-….mdc         # the same, for Cursor
wrote .agents/skills/…/                 # skills, where agents discover them
wrote stela.lock
```

`stela.lock` records the version and a content digest of every stela, and pins the git ones to a commit. When `@acme/ui-kit` 3.0 is released, the dependency update's pull request also shows that the guidance changed, and `stela diff` (or the GitHub Action, as a comment) says how.

**5. Guidance is tested, not trusted.** A rule that must always hold becomes a *check*: a linter you already run, configured by the stela, run by a hook after every agent edit. A package supplies only the check's configuration; the app decides how the tool runs. A stela can also carry *evals*: a task, a starting fixture and assertions, run with a real agent in the owner's CI. The ui-kit eval asks for a status filter. An app runs another stela's eval only when it names it:

<!-- doctest: cwd=examples/ui-app -->
```console
$ stela eval --only pkg:npm/@acme/ui-kit --agent "python3 $PWD/../agents/naive-agent.py"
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

The example agent is a stand-in that needs no API key. In CI, pass your real agent's command, for example `--agent "claude -p --permission-mode acceptEdits {prompt}"`.

## The same, in any language

Nothing above is specific to JavaScript. Selection runs on facts every language has: the file's path and language, the dependencies the build uses, and the task. Here is the backend team's rule for a SQL migration in a Spring service. SQL has no imports and no package manager; the rule applies because of the file's path, and because Flyway is in the service's build:

<!-- doctest: cwd=examples/campaign-service -->
```console
$ stela resolve src/main/resources/db/migration/V42__add_budget_daily_cap.sql
target   src/main/resources/db/migration/V42__add_budget_daily_cap.sql  [sql]  task: -
imports  none

active (4), general → specific
  ● pkg:github/acme/org-stela#principles                     use        always     applies everywhere
  ● pkg:github/acme/org-stela#no-secrets                     use        check      applies everywhere
  ● pkg:github/acme/backend-stela#migrations                 use        always     org.flywaydb/flyway-core 10.20.1; path matches **/db/migration/**
  ● pkg:github/acme/campaign-service#budget-domain           workspace  always     applies everywhere

excluded (6)
  ○ pkg:maven/org.springframework.boot/spring-boot#patterns  target language is not java or kotlin
  ○ pkg:github/acme/org-stela#review                         only for task review
  ○ pkg:github/acme/backend-stela#service-layer              target language is not java or kotlin
  ○ pkg:github/acme/backend-stela#append-only                evals are run, not loaded
  ○ pkg:github/acme/backend-stela#transactional-private      target language is not java
  ○ pkg:github/acme/backend-stela#integration-test           target language is not java or kotlin
```

A library ships its stela in its package, in every ecosystem Stela reads, and each application gets the guidance for the version it has installed:

| Ecosystem | Where a library's stela ships | Where Stela reads the installed version |
|---|---|---|
| npm | at the package root | `node_modules/`, `package-lock.json` |
| Maven, Gradle | in the jar, under `META-INF/stela/` | `gradle.lockfile`, or a CycloneDX SBOM from the build |
| PyPI | in an import package, such as `acme_billing/stela.toml` | `.venv/`, `uv.lock`, `poetry.lock`, a pinned `requirements.txt` |
| Go | at the module root | `go.mod` |
| Cargo | at the crate root | `Cargo.lock` |
| Dart, Flutter | at the package root | `pubspec.lock` |
| Conan | (planned; use an overlay) | `conan.lock` |

A library that already ships Agent Skills or docs in its package lists them in a `stela.toml`, without moving them. For open-source packages that ship nothing yet, a community *overlay* speaks for them, the way DefinitelyTyped does for TypeScript types. [docs/ecosystems.md](docs/ecosystems.md) covers each ecosystem.


## For library authors

Your users' agents keep writing the API you removed two versions ago, and you cannot edit their `AGENTS.md`. Put a `stela.toml` next to your guidance and publish it with your package: at the package root for npm, Go, Cargo and Dart, under `META-INF/stela/` in a jar, inside your import package for PyPI. It needs two tables, `[stela]` and `[[inscription]]` ([SPEC.md, Part I](SPEC.md#part-i-writing-a-stela)). Every app that trusts your package then gets the guidance for the version it installed, selected for the files it applies to, in every agent it uses. Your stela can never run code on its machines: it supplies text and configuration, nothing else. [docs/library-authors.md](docs/library-authors.md) takes you through it.

## The model

| Word | Meaning |
|---|---|
| **stela** | A folder with a `stela.toml` and the files it lists. An organization, a team, a library or a repository owns one. |
| **inscription** | One unit of guidance in a stela: `instructions` (Markdown), a `skill` ([Agent Skills](https://agentskills.io)), a `check` (a linter configuration) or an `eval`. |
| **source** | How a stela is reached: from the **workspace** itself, by **use** (organization and team stelas, over git), as a **dependency** (inside an installed package), or as an **overlay** (community guidance for a package that ships none). When guidance conflicts, the more specific source wins: overlay, then dependency, then use, then workspace. |
| **facts** | What selection runs on: the installed dependencies as [purls](https://github.com/package-url/purl-spec), the file's path, language and imports, and the task. Reading facts is the only ecosystem-specific part. |

If you have used a package manager, you already know how it fits together:

| Stela | You already know it as | Committed? |
|---|---|---|
| `stela.toml` | `package.json`, `pom.xml`, `Cargo.toml`, `go.mod`: what you want | Yes |
| `stela.lock` | `package-lock.json`, `gradle.lockfile`, `Cargo.lock`, `go.sum`: exactly what you got | Yes |
| `.stela/` | `node_modules/`, `~/.m2`, Go's module cache: a local copy, rebuilt from the lock | No |
| `AGENTS.md`, `CLAUDE.md`, rule files | generated code | Yes: the generated blocks are marked |
| `stela sync` | `npm install`, `cargo build`, `go mod tidy`: resolves, and updates the lock when needed | |
| `stela install` | `npm ci`, `cargo fetch --locked`, `go mod download`: follows the lock and changes nothing committed | |
| `stela update` | `npm update`, `cargo update`, `go get -u`: moves git sources to what their `rev` names now | |

## How agents get it

An agent does not have to run anything:

| Layer | Who does it | What happens |
|---|---|---|
| **Read** | Nobody: `stela sync` already wrote the files | Each agent loads what it always loads: `AGENTS.md`, `CLAUDE.md`, and the path-scoped rules in `.claude/rules`, `.github/instructions` and `.cursor/rules`, which load only for matching files. |
| **Ask** | The agent, when it needs to | Conditional guidance appears as "When …, read …" pointers, and skills are in the folders where agents discover them. An agent can also run `stela resolve <file> --task <task>`. |
| **Enforce** | Hooks and CI, not the agent's goodwill | `stela check` runs the checks; as a Claude Code hook, a failure goes back to the agent. In CI, `stela sync --frozen` fails when guidance changed without a sync. |

Always-on guidance is inlined in the committed files, so a plain clone already gives it to every agent.

## Where Stela runs

| When | What runs |
|---|---|
| Dependencies change | `stela sync`: from an npm `postinstall` script, the dependency-update job, or by hand |
| An agent session starts | `stela install`: from a session hook or a cloud agent's setup step. It never changes committed files, so a fresh clone cannot lose guidance. |
| A pull request is opened | the GitHub Action, or `stela sync --frozen` and `git diff --exit-code`, in any CI |
| An agent edits a file | `stela check --hook`, whose failures go back to the agent |

Hooks are always the workspace owner's: a dependency can never install one. [docs/getting-started.md](docs/getting-started.md) sets all of this up.

## Secure by default

Guidance is text that reaches an agent acting with your permissions, so Stela starts with the defaults that package managers had to add later:

- **Nothing is trusted by default.** A package's guidance is read only if `[trust] packages` lists it, and `stela sync` names the ones it left out.
- **Nothing runs.** A resolver never executes what a stela ships. A package's check runs only a tool you allow, with your arguments, never a program from inside your workspace. A dependency can never install a hook.
- **Nothing changes unseen.** `stela.lock` pins every commit and digest, a moved tag changes nothing, and every change to guidance shows up in the pull request.
- **Nothing hides.** Guidance from a package with invisible Unicode, which a model reads and a reviewer does not see, is not delivered.
- **You decide whom to believe**, down to signed git sources and labelers you follow, and your own rules always win.

[docs/security.md](docs/security.md) goes through each threat, and what you can add.

## Try it

The resolver needs Python 3.11 or newer and git, and nothing else. It is not on PyPI yet:

```bash
pipx install "git+https://github.com/tinas/stela@v0.1.0#subdirectory=impl/python"
```

Or run it from a checkout, without installing:

```bash
git clone https://github.com/tinas/stela && cd stela
bin/stela resolve src/modules/campaigns/campaign-filters.vue --task feature --root examples/ui-app
bin/stela resolve src/main/resources/db/migration/V42__add_budget_daily_cap.sql --root examples/campaign-service
bin/stela resolve src/aggregate.cpp --root examples/report-engine
bin/stela eval --root examples/ui-app/node_modules/@acme/ui-kit --agent "python3 $PWD/examples/agents/naive-agent.py"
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
