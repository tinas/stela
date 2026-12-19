# Worked example: Acme

Acme runs dozens of Spring Boot services, a handful of Vue dashboards, and its own npm component library, `@acme/ui-kit`. The organization, the backend team and the frontend team each have rules for coding agents. This directory is Acme in miniature: two services and two dashboards, because the third, or the thirty-first, is the same file.

**Nobody here writes code for Stela.** In each repository, people write a `stela.toml` and Markdown notes, and `stela sync` writes the files agents read. Everything else in these folders, such as source files, lock files and `node_modules/`, stands in for the projects themselves, so that Stela has something to read.

```
examples/
├── quickstart/                the smallest setup: one repository, two notes
├── shared/                    guidance many repositories read; in real life, each is its own tagged git repository
│   ├── org-stela/             everyone: principles, a locked check for credentials, a review checklist
│   ├── backend-stela/         Spring services: service layer, migrations (with an eval), a check, a skill
│   ├── frontend-stela/        Vue dashboards: components, end-to-end tests, a check
│   └── community-guides/      guides for open-source packages: Spring Boot, TanStack Query, AG Grid, Arrow
├── services/
│   ├── campaign-service/      Gradle, and one note of its own
│   └── billing-service/       Maven, and nothing of its own: what every further service looks like
├── dashboards/
│   ├── campaign-dashboard/    on @acme/ui-kit 2.0, whose package ships its guidance; two notes of its own
│   └── billing-dashboard/     on @acme/ui-kit 1.4, and nothing of its own
└── report-engine/             a C++ library: nothing in Stela is specific to one language
```

To keep everything in one place, the repositories here name the shared stelas by folder, `from = "../../shared/…"`. In a real setup, each shared stela is its own git repository, named by its purl and a tag, such as `from = "pkg:github/acme/org-stela@v3.1.0"`, as in [getting started](../docs/getting-started.md).

## A repository, file by file

This is all of [billing-service](services/billing-service/)'s `stela.toml`. Every other service has the same file, with its own `id`; a Maven build also says where it writes its SBOM, as this one does:

```toml
#:schema https://raw.githubusercontent.com/tinas/stela/main/schema/0.2/stela.schema.json
# A Spring Boot service. Every service's stela.toml is this file: only the id, and any notes of its own, differ.
# Sources are read in order and the later one wins a conflict: what others wrote first, Acme's own last.
[stela]
spec = "0.2"
id = "pkg:github/acme/billing-service"

[[use]]
from = "../../shared/community-guides"  # in a real repository: from = "pkg:github/acme/community-guides@v1.0.0"

[[use]]
from = "../../shared/org-stela"           # from = "pkg:github/acme/org-stela@v3.1.0"
checks.semgrep = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]

[[use]]
from = "../../shared/backend-stela"       # from = "pkg:github/acme/backend-stela@v2.3.0"
checks.semgrep = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]

# Maven has no lock file: the CycloneDX plugin writes the resolved dependencies here.
[facts]
sbom = ["target/bom.json"]
```

Each `checks.semgrep` line lets that source's checks run Semgrep, with these arguments: only this file names a command.

The rest of the folder:

| File | Who writes it |
|---|---|
| `stela.toml` | the team, once |
| `AGENTS.md`, `CLAUDE.md`, `.claude/`, `.github/instructions/`, `.cursor/rules/`, `.agents/skills/` | `stela sync`; committed: they name each guide and where it is, and never copy its text |
| `.stela/` | `stela sync` or `stela install`: the one copy of each shared guide that `AGENTS.md` and the rule files name; not committed, like `node_modules` |
| `stela.lock` | `stela sync`: every stela it read, in the order guidance applies, with the `from` that brought it and a content digest |
| `src/`, `target/bom.json` | the service itself; the Maven build writes the [CycloneDX](https://cyclonedx.org) SBOM that Stela reads dependencies from, because `facts.sbom` names it |

A service with notes of its own, such as [campaign-service](services/campaign-service/stela.toml)'s budget vocabulary, adds an `[[inscription]]` for each. Most need two lines: a `path`, and a `when` that says where it applies.

## 1. A shared rule changes in one place

The backend team adds a line to its migrations guide. Both services see it, and so would the other thirty. Like every command on this page, these run from the root of this repository:

<!-- doctest: cwd=. -->
```console
$ echo "- Name every index idx_<table>_<columns>." >> examples/shared/backend-stela/migrations.md
$ bin/stela lock --check --root examples/services/campaign-service
stela.lock is out of date; run `stela sync`
  pkg:github/acme/backend-stela: its content changed
$ bin/stela lock --check --root examples/services/billing-service
stela.lock is out of date; run `stela sync`
  pkg:github/acme/backend-stela: its content changed
```

(`git checkout examples/shared` undoes the change.)

In real life, the backend team merges this once and tags `v2.4.0`. Each service picks it up in its next dependency update: the new tag in its `from` and the new text arrive in the same pull request, `stela.lock` records the new digest, and `stela diff` (or the GitHub Action, as a comment) shows what agents will read differently. Until then, every service stays on the commit its lock names.

## 2. One library, two versions, the right guide for each

Both dashboards read Acme's packages with the same entry, `from = "pkg:npm/@acme/*"`. The campaign dashboard has `@acme/ui-kit` 2.0, which renamed `AcSelect`'s `options` prop to `items`; the billing dashboard is still on 1.4. Each gets the guide its own version shipped:

```console
$ bin/stela resolve src/modules/campaigns/campaign-filters.vue --root examples/dashboards/campaign-dashboard
target   src/modules/campaigns/campaign-filters.vue  task: -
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

```console
$ bin/stela resolve src/views/invoice-list.vue --root examples/dashboards/billing-dashboard
target   src/views/invoice-list.vue  task: -
imports  @acme/ui-kit 1.4.2

active (4), general → specific
  ● pkg:npm/@acme/ui-kit#index                               package    always     @acme/ui-kit 1.4.2 is installed; path matches **/*.vue
  ● pkg:github/acme/org-stela#principles                     use        always     applies everywhere
  ● pkg:github/acme/org-stela#no-secrets                     use        check      applies everywhere
  ● pkg:github/acme/frontend-stela#vue                       use        always     path matches **/*.vue

excluded (8)
  ○ pkg:github/acme/community-guides#tanstack-query-keys     @tanstack/vue-query is not installed
  ○ pkg:github/acme/community-guides#tanstack-migrate-v4-v5  @tanstack/vue-query is not installed
  ○ pkg:github/acme/community-guides#ag-grid-single-entry    ag-grid-enterprise is not installed
  ○ pkg:github/acme/community-guides#spring-boot-patterns    org.springframework.boot/spring-boot is not installed
  ○ pkg:github/acme/community-guides#arrow-memory            arrow is not installed
  ○ pkg:github/acme/org-stela#review                         only for task review
  ○ pkg:github/acme/frontend-stela#e2e                       path does not match e2e/**
  ○ pkg:github/acme/frontend-stela#no-fixed-waits            path does not match e2e/**
```

The 2.0 guide says `:items`, the 1.4 guide `:options`. When the billing dashboard upgrades, its guidance changes in the same pull request as its `package-lock.json`. TanStack Query's community guide applies to the campaign component because it imports TanStack Query; AG Grid is installed there but not imported, so its guide stays out. The frontend team's end-to-end conventions wait for files under `e2e/`.

## 3. A SQL migration: chosen by path and by the build

```console
$ bin/stela resolve src/main/resources/db/migration/V7__add_invoice_due_date.sql --root examples/services/billing-service
target   src/main/resources/db/migration/V7__add_invoice_due_date.sql  task: -
imports  none

active (3), general → specific
  ● pkg:github/acme/org-stela#principles                     use        always     applies everywhere
  ● pkg:github/acme/org-stela#no-secrets                     use        check      applies everywhere
  ● pkg:github/acme/backend-stela#migrations                 use        always     org.flywaydb/flyway-core 10.20.1; path matches **/db/migration/**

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

SQL has no imports and no package manager of its own. The backend team's migrations guide is selected by the file's path, and by Flyway being in the build: billing-service builds with Maven and Stela reads the SBOM its `facts.sbom` names, campaign-service builds with Gradle and Stela reads its `gradle.lockfile`. Neither `stela.toml` mentions Flyway.

## 4. A Java class: the team replaces the community guide, explicitly

```console
$ bin/stela resolve src/main/java/com/acme/budget/BudgetService.java --task test --root examples/services/campaign-service
target   src/main/java/com/acme/budget/BudgetService.java  task: test
imports  org.springframework/spring-context 6.2.1

active (6), general → specific
  ● pkg:github/acme/org-stela#principles                     use        always     applies everywhere
  ● pkg:github/acme/org-stela#no-secrets                     use        check      applies everywhere
  ● pkg:github/acme/backend-stela#service-layer              use        always     path matches **/*.java
  ● pkg:github/acme/backend-stela#transactional-private      use        check      path matches **/*.java
  ● pkg:github/acme/backend-stela#integration-test           use        always     path matches **/*.java; task is test
  ● pkg:github/acme/campaign-service#budget-domain           workspace  always     applies everywhere

excluded (8)
  ○ pkg:github/acme/community-guides#tanstack-query-keys     @tanstack/vue-query is not installed
  ○ pkg:github/acme/community-guides#tanstack-migrate-v4-v5  @tanstack/vue-query is not installed
  ○ pkg:github/acme/community-guides#ag-grid-single-entry    ag-grid-enterprise is not installed
  ○ pkg:github/acme/community-guides#spring-boot-patterns    overridden by pkg:github/acme/backend-stela#service-layer
  ○ pkg:github/acme/community-guides#arrow-memory            arrow is not installed
  ○ pkg:github/acme/org-stela#review                         only for task review
  ○ pkg:github/acme/backend-stela#migrations                 path does not match **/db/migration/**
  ○ pkg:github/acme/backend-stela#append-only                evals are run, not loaded
```

The backend stela says `overrides = ["pkg:github/acme/community-guides#spring-boot-patterns"]`, so the community's Spring guide is replaced by the team's, and nobody has to guess which one wins. An inscription can only override one declared before it, which is why every service lists the community guides first. Because the task is `test`, the team's integration-test skill is offered too.

## 5. A C++ library: guidance for another version stays out

```console
$ bin/stela resolve src/aggregate.cpp --root examples/report-engine
target   src/aggregate.cpp  task: -
imports  arrow 17.0.0, fmt 11.0.2

active (2), general → specific
  ● pkg:github/acme/org-stela#principles                     use        always     applies everywhere
  ● pkg:github/acme/org-stela#no-secrets                     use        check      applies everywhere

excluded (6)
  ○ pkg:github/acme/community-guides#tanstack-query-keys     @tanstack/vue-query is not installed
  ○ pkg:github/acme/community-guides#tanstack-migrate-v4-v5  @tanstack/vue-query is not installed
  ○ pkg:github/acme/community-guides#ag-grid-single-entry    ag-grid-enterprise is not installed
  ○ pkg:github/acme/community-guides#spring-boot-patterns    org.springframework.boot/spring-boot is not installed
  ○ pkg:github/acme/community-guides#arrow-memory            arrow 17.0.0 is outside >=16|<17
  ○ pkg:github/acme/org-stela#review                         only for task review
```

The community guide for Arrow was written for version 16. The engine uses 17, so the old guidance stays out instead of misleading the agent.

## 6. Written into the files agents already read

The generated files are committed, so in a fresh clone `stela sync` only says that they are up to date. Remove them, and it writes them again:

<!-- doctest: cwd=. -->
```console
$ bin/stela sync --root examples/dashboards/campaign-dashboard
stela.lock and the agent files are up to date
$ (cd examples/dashboards/campaign-dashboard && rm -rf AGENTS.md .claude/rules .claude/skills .github .cursor .agents .stela)
$ bin/stela sync --root examples/dashboards/campaign-dashboard
wrote AGENTS.md
wrote .claude/rules/stela-pkg-npm-acme-ui-kit-index.md
wrote .claude/rules/stela-pkg-github-acme-frontend-stela-vue.md
wrote .claude/rules/stela-pkg-github-acme-frontend-stela-e2e.md
wrote .claude/rules/stela-pkg-github-acme-campaign-dashboard-module-architecture.md
wrote .github/instructions/stela-pkg-npm-acme-ui-kit-index.instructions.md
wrote .github/instructions/stela-pkg-github-acme-frontend-stela-vue.instructions.md
wrote .github/instructions/stela-pkg-github-acme-frontend-stela-e2e.instructions.md
wrote .github/instructions/stela-pkg-github-acme-campaign-dashboard-module-architecture.instructions.md
wrote .cursor/rules/stela-pkg-npm-acme-ui-kit-index.mdc
wrote .cursor/rules/stela-pkg-github-acme-frontend-stela-vue.mdc
wrote .cursor/rules/stela-pkg-github-acme-frontend-stela-e2e.mdc
wrote .cursor/rules/stela-pkg-github-acme-campaign-dashboard-module-architecture.mdc
wrote .agents/skills/migrate-tanstack-query-v4-v5/
wrote .claude/skills/migrate-tanstack-query-v4-v5/
```

The results are committed so you can read them: [AGENTS.md](dashboards/campaign-dashboard/AGENTS.md), [CLAUDE.md](dashboards/campaign-dashboard/CLAUDE.md) (an `@AGENTS.md` import), [stela.lock](dashboards/campaign-dashboard/stela.lock), and the rule and skill folders under `.claude`, `.github`, `.cursor` and `.agents`. They name each guide and where it is: the dashboard's own notes where they are, the shared ones in `.stela/`, where `stela sync` copied each of them once. `.stela/` is not committed. Every repository here has the same.

## 7. Guidance that proves itself

`@acme/ui-kit` ships an [eval](dashboards/campaign-dashboard/node_modules/@acme/ui-kit/agents/evals/select-filter.toml): an agent is asked to build a status filter, and the assertions check that it used `:items`. The library's CI runs it with a real agent before every release:

<!-- doctest: skip: needs a real agent; CI runs the same eval with a stand-in that needs no API key -->
```console
$ bin/stela eval --root examples/dashboards/campaign-dashboard/node_modules/@acme/ui-kit --agent "claude -p --permission-mode acceptEdits {prompt}"
PASS  pkg:npm/@acme/ui-kit#select-filter  (covers index)
      ✓ src/Filters.vue contains 'AcSelect'
      ✓ src/Filters.vue matches /:items=/
      ✓ src/Filters.vue does not match /:options=/
```

If the guide still said `:options`, as if it had not been updated for 2.0, the same eval would fail:

```console
FAIL  pkg:npm/@acme/ui-kit#select-filter  (covers index)
      ✓ src/Filters.vue contains 'AcSelect'
      ✗ src/Filters.vue does not match /:items=/
      ✗ src/Filters.vue matches /:options=/
```

The backend team does the same for its migrations rule: its [eval](shared/backend-stela/evals/append-only.toml) asks for a new column and checks that the agent adds `V2__….sql` instead of editing a merged migration. This repository's own CI runs both evals with [a stand-in agent](../scripts/stand-in-agent.py) that needs no API key.

## 8. Rules that are enforced

Prose can be ignored; checks cannot. With [Semgrep](https://semgrep.dev) installed, the checks run for real. The component in the campaign dashboard passes:

<!-- doctest: skip: needs Semgrep -->
```console
$ bin/stela check --root examples/dashboards/campaign-dashboard src/modules/campaigns/campaign-filters.vue
✓ AcSelect takes :items, not :options (pkg:npm/@acme/ui-kit#select-items) passed: 0 finding(s)
✓ No credentials in source (pkg:github/acme/org-stela#no-secrets) passed: 0 finding(s)
```

A file that still uses the 1.x prop and contains a key fails both:

<!-- doctest: skip: needs Semgrep and a file that is not committed -->
```console
$ bin/stela check --root examples/dashboards/campaign-dashboard src/modules/campaigns/old-filter.vue
✗ AcSelect takes :items, not :options (pkg:npm/@acme/ui-kit#select-items) failed: 1 finding(s)
    error: src/modules/campaigns/old-filter.vue:5 AcSelect takes :items in @acme/ui-kit 2.0; the options prop was removed.
✗ No credentials in source (pkg:github/acme/org-stela#no-secrets) failed: 1 finding(s)
    error: src/modules/campaigns/old-filter.vue:2 Possible AWS access key ID committed to source. Use the secret store instead.
```

(`old-filter.vue` is not committed; create it to try this. These outputs are from Semgrep 1.190.0.) The same works for Java (`@Transactional` on a private method, from the backend stela) and for the frontend team's ban on fixed waits in end-to-end tests. Each check runs only because the dashboard's own `stela.toml` allows it: the `[[use]]` entries for the `@acme/*` packages, the org stela and the frontend stela each list `checks.semgrep`, and every check runs with the arguments given there. A shared stela supplies configuration, never a command line. The org check is `locked`: no repository can override it. Without Semgrep installed, checks are reported as skipped, never as passed.

## 9. Wired into the workflow

Each repository treats Stela like a package manager: `stela.toml`, `stela.lock` and the generated agent files are committed, and `.stela/`, like `node_modules`, is rebuilt from the lock by `stela install`. The dashboards' `package.json` runs `stela sync` after every `npm install`, so `stela.lock` follows the installed packages. The Java services have no install hook; there the dependency-update job runs `stela sync`. CI runs `stela sync --frozen` everywhere, which fails when `stela.lock` is stale.

A session hook runs `stela install`, never `stela sync`: in a fresh clone, before `npm install`, a sync would drop the packages' guidance from the committed files. Install says what it cannot find yet, installs the rest, and changes nothing committed (`git checkout examples` brings `node_modules/` back). With `--hook`, as the session hook runs it, it says the same to the agent, on standard output, and asks it to tell the user:

<!-- doctest: cwd=. -->
```console
$ rm -rf examples/dashboards/campaign-dashboard/node_modules
$ bin/stela install --root examples/dashboards/campaign-dashboard
warning: package.json is here, but there is no node_modules/ or package-lock.json (install dependencies first). Guidance that depends on npm packages is left out.
stela.lock does not match this workspace; .stela/ holds what was found, and no committed file was changed:
  pkg:npm/@acme/ui-kit 2.0.0: in stela.lock, but the package is not installed
3 files that AGENTS.md and the rule files name are not in .stela/, so agents do not get that guidance:
  .stela/pkg-github-acme-community-guides/ag-grid/single-entry.md
  .stela/pkg-github-acme-community-guides/tanstack-query/query-keys.md
  .stela/pkg-npm-acme-ui-kit/agents/index.md
Install dependencies first, or run `stela sync` to update stela.lock and the agent files.
$ bin/stela install --hook --root examples/dashboards/campaign-dashboard
Stela's guidance is not fully installed. 3 files that AGENTS.md and the rule files name are not in .stela/, so agents do not get that guidance:
  .stela/pkg-github-acme-community-guides/ag-grid/single-entry.md
  .stela/pkg-github-acme-community-guides/tanstack-query/query-keys.md
  .stela/pkg-npm-acme-ui-kit/agents/index.md
Why:
  pkg:npm/@acme/ui-kit 2.0.0: in stela.lock, but the package is not installed
Tell the user before you start. Usually dependencies are not installed yet: install them, then run `stela install`.
```

[campaign-dashboard/.claude/settings.json](dashboards/campaign-dashboard/.claude/settings.json) adds two Claude Code hooks: `stela install --hook` when a session starts, which tells the agent what guidance is still missing and why, and `stela check --hook` after every edit, which runs the checks. When one fails, it exits with status 2, and Claude Code shows the findings to the agent:

<!-- doctest: skip: needs Semgrep and a file that is not committed -->
```console
$ echo '{"tool_name":"Edit","tool_input":{"file_path":"src/modules/campaigns/old-filter.vue"}}' | stela check --hook
stela check failed: AcSelect takes :items, not :options (pkg:npm/@acme/ui-kit#select-items)
  error: src/modules/campaigns/old-filter.vue:5 AcSelect takes :items in @acme/ui-kit 2.0; the options prop was removed.
stela check failed: No credentials in source (pkg:github/acme/org-stela#no-secrets)
  error: src/modules/campaigns/old-filter.vue:2 Possible AWS access key ID committed to source. Use the secret store instead.
```

## Where these notes came from

Before Stela, each Acme dashboard had one long `CLAUDE.md` that mixed everything: company rules, a copy of the component library's README (still describing ui-kit 1.x), notes on two open-source libraries, the app's structure and the QA team's conventions. Every dashboard had its own slightly different copy. With Stela, each part moved to whoever owns it:

| In the old `CLAUDE.md` | Now | Owner |
|---|---|---|
| "Run the tests; never commit credentials" | [org-stela](shared/org-stela/stela.toml): principles, and a `locked` check for credentials | the organization |
| "Pass choices to `AcSelect` with `:options`" | [`@acme/ui-kit`'s own stela](dashboards/campaign-dashboard/node_modules/@acme/ui-kit/stela.toml), shipped in the package, versioned with it, with a check and an eval | the library |
| TanStack Query and AG Grid notes | [community guides](shared/community-guides/), only for files that import them; the app's query-key rule stays in the app | the community, the app |
| "Each feature lives in `src/modules/<feature>/`" | [the dashboard's own note](dashboards/campaign-dashboard/docs/agents/module-architecture.md), only for `src/modules/**` | the repository |
| "Use `getByRole`; never wait a fixed time" | [frontend-stela](shared/frontend-stela/stela.toml), only for `e2e/**`, with a check against fixed waits | the frontend team |

[Adopting Stela in an organization](../docs/adopting.md) describes how to do the same sorting.
