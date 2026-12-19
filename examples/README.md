# Worked example: Acme

Acme is a fictional company with the problem Stela solves. It builds a Vue app on its own component library, and runs Spring services with SQL migrations and a C++ engine. Its UI, backend and QA teams each keep notes for coding agents in their own way, and every guide to a library is copied into every repository that uses the library. The copies drift apart.

This directory shows Acme after adopting Stela. Every command below runs from the root of this repository, and every output shown is real.

```
examples/
├── before/                pre-Stela: the CLAUDE.md the Vue app used to have
├── acme-org-stela/        organization stela: principles, a locked secrets check, a review checklist
├── acme-backend-stela/    backend team: service layer, migrations (with an eval), a check, a test-writing skill
├── acme-qa-stela/         QA team: end-to-end test conventions and a check
├── overlays/              community stelas for packages that ship none: Spring Boot, TanStack Query, AG Grid, Arrow
├── ui-app/                Vue app; the @acme/ui-kit package in node_modules ships its own stela
├── campaign-service/      Spring Boot service with Flyway SQL migrations (gradle.lockfile)
├── report-engine/         C++ library (conan.lock)
└── agents/naive-agent.py  a stand-in agent for running evals without an API key
```

The smallest possible setup, one repository and two notes, is in [quickstart/](quickstart/), which [docs/quickstart.md](../docs/quickstart.md) walks through.

**Read this first.** To keep everything in one place, each "repository" here is a folder, and they point to each other with `path = "../acme-org-stela"`. In a real setup, `acme-org-stela`, `acme-backend-stela`, `acme-qa-stela` and `overlays` are each their own git repository, referenced with `git = "https://…"` and a tagged `rev`, as in [docs/getting-started.md](../docs/getting-started.md). The packages under `ui-app/node_modules` are committed as fixtures; in a real project they come from `npm install`.

## 0. Before: one file that mixes everything

[before/ui-app/CLAUDE.md](before/ui-app/CLAUDE.md) is what the Vue app used to have: company rules, a copy of the component library's README, notes on two open-source libraries, the app's structure and the QA team's conventions, in one file. Every app had its own slightly different copy, and the component notes still describe ui-kit 1.x: `AcSelect` took `:options` then, and takes `:items` since 2.0. With Stela, each part moved to whoever owns it:

| In the old `CLAUDE.md` | Now | Owner |
|---|---|---|
| How we work | [acme-org-stela](acme-org-stela/stela.toml): principles, and a `locked` check for credentials | the organization |
| Components | [`@acme/ui-kit`'s own stela](ui-app/node_modules/@acme/ui-kit/stela.toml), shipped in the package, versioned with it, with a check and an eval | the library |
| Data fetching, AG Grid | [overlays](overlays/) for TanStack Query 5 and AG Grid 36, only for files that import them; the query-key rule stays in the app | the community, the app |
| Structure | [ui-app/docs/agents/module-architecture.md](ui-app/docs/agents/module-architecture.md), only for `src/modules/**` | the app |
| End-to-end tests | [acme-qa-stela](acme-qa-stela/stela.toml), only for `e2e/**`, with a check against fixed waits | the QA team |

Only the structure and the query keys belong to the app. Everything else is written once, by its owner, and reaches every repository that needs it.

## 1. A Vue app: the library ships its own guidance

```console
$ bin/stela resolve src/modules/campaigns/campaign-filters.vue --task feature --root examples/ui-app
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

`@acme/ui-kit` ships [a stela](ui-app/node_modules/@acme/ui-kit/stela.toml) inside its package, so the app gets the guide for the 2.0.0 it installed. TanStack Query's overlay applies because the file imports it; AG Grid is installed but not imported here, so its overlay stays out. The QA team's conventions apply to `e2e/**` instead: try `bin/stela resolve e2e/campaign-filters.spec.ts --task test --root examples/ui-app`.

## 2. A SQL migration: chosen by path and build

```console
$ bin/stela resolve src/main/resources/db/migration/V42__add_budget_daily_cap.sql --root examples/campaign-service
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

SQL has no imports and no package manager of its own. The backend team's migrations guide is selected by the file's path and by Flyway being in the service's `gradle.lockfile`; a Maven service gets the same from a CycloneDX SBOM.

## 3. A Java class: the team replaces the community guide, explicitly

```console
$ bin/stela resolve src/main/java/com/acme/budget/BudgetService.java --task test --root examples/campaign-service
target   src/main/java/com/acme/budget/BudgetService.java  [java]  task: test
imports  org.springframework/spring-context 6.2.1

active (6), general → specific
  ● pkg:github/acme/org-stela#principles                     use        always     applies everywhere
  ● pkg:github/acme/org-stela#no-secrets                     use        check      applies everywhere
  ● pkg:github/acme/backend-stela#service-layer              use        always     lang java
  ● pkg:github/acme/backend-stela#transactional-private      use        check      lang java
  ● pkg:github/acme/backend-stela#integration-test           use        on-demand  lang java; task is test
  ● pkg:github/acme/campaign-service#budget-domain           workspace  always     applies everywhere

excluded (4)
  ○ pkg:maven/org.springframework.boot/spring-boot#patterns  overridden by pkg:github/acme/backend-stela#service-layer
  ○ pkg:github/acme/org-stela#review                         only for task review
  ○ pkg:github/acme/backend-stela#migrations                 path does not match **/db/migration/**
  ○ pkg:github/acme/backend-stela#append-only                evals are run, not loaded
```

The backend stela says `overrides = ["pkg:maven/org.springframework.boot/spring-boot#patterns"]`, so the community's Spring guide is replaced by the team's, and nobody has to guess which one wins. Because the task is `test`, the team's integration-test skill is offered too.

## 4. A C++ engine: guidance for another version stays out

```console
$ bin/stela resolve src/aggregate.cpp --root examples/report-engine
target   src/aggregate.cpp  [cpp]  task: -
imports  arrow 17.0.0, fmt 11.0.2

active (2), general → specific
  ● pkg:github/acme/org-stela#principles  use        always     applies everywhere
  ● pkg:github/acme/org-stela#no-secrets  use        check      applies everywhere

excluded (2)
  ○ pkg:conan/arrow#memory                overlay is for versions >=16|<17, installed 17.0.0
  ○ pkg:github/acme/org-stela#review      only for task review
```

The community overlay for Arrow was written for version 16. The engine uses 17, so the old guidance stays out instead of misleading the agent.

## 5. Rendered into the files agents already read

```console
$ bin/stela sync --root examples/ui-app
wrote AGENTS.md
wrote .claude/rules/stela-pkg-npm-acme-ui-kit-index.md
wrote .claude/rules/stela-pkg-github-acme-qa-stela-e2e.md
wrote .claude/rules/stela-pkg-github-acme-ui-app-module-architecture.md
wrote .github/instructions/stela-pkg-npm-acme-ui-kit-index.instructions.md
wrote .github/instructions/stela-pkg-github-acme-qa-stela-e2e.instructions.md
wrote .github/instructions/stela-pkg-github-acme-ui-app-module-architecture.instructions.md
wrote .cursor/rules/stela-pkg-npm-acme-ui-kit-index.mdc
wrote .cursor/rules/stela-pkg-github-acme-qa-stela-e2e.mdc
wrote .cursor/rules/stela-pkg-github-acme-ui-app-module-architecture.mdc
wrote .agents/skills/migrate-tanstack-query-v4-v5/
wrote .claude/skills/migrate-tanstack-query-v4-v5/
wrote stela.lock
```

The results are committed so you can read them: [AGENTS.md](ui-app/AGENTS.md), [CLAUDE.md](ui-app/CLAUDE.md) (an `@AGENTS.md` import), [stela.lock](ui-app/stela.lock), and the rule and skill folders under `ui-app/.claude`, `.github`, `.cursor` and `.agents`. The same for [campaign-service](campaign-service/AGENTS.md) and [report-engine](report-engine/AGENTS.md).

## 6. Guidance that proves itself

`@acme/ui-kit` ships an [eval](ui-app/node_modules/@acme/ui-kit/agents/evals/select-filter.toml): an agent is asked to build a status filter, and the assertions check that it used `:items`. The library's CI runs it before every release:

```console
$ bin/stela eval --root examples/ui-app/node_modules/@acme/ui-kit --agent "python3 $PWD/examples/agents/naive-agent.py"
PASS  pkg:npm/@acme/ui-kit#select-filter  (covers index)
      ✓ src/Filters.vue contains 'AcSelect'
      ✓ src/Filters.vue matches /:items=/
      ✓ src/Filters.vue does not match /:options=/
```

Now replace `:items` with `:options` in `ui-app/node_modules/@acme/ui-kit/agents/index.md`, as if the guide had not been updated for 2.0, and run it again:

```console
FAIL  pkg:npm/@acme/ui-kit#select-filter  (covers index)
      ✓ src/Filters.vue contains 'AcSelect'
      ✗ src/Filters.vue does not match /:items=/
      ✗ src/Filters.vue matches /:options=/
```

The backend team does the same for its migrations rule: its [eval](acme-backend-stela/evals/append-only.toml) asks for a new column and checks that the agent adds `V2__….sql` instead of editing a merged migration (`bin/stela eval --root examples/acme-backend-stela --agent …`).

The naive agent behaves like a model trained on older or generic code: it follows the guidance when it has it, and otherwise uses the 1.x prop or edits the old migration. To run evals with a real agent, pass its command to `--agent`, for example `"claude -p --permission-mode acceptEdits {prompt}"`. Changing guidance also changes its digest, so `bin/stela lock --check` fails until the change is synced.

## 7. Rules that are enforced

Prose can be ignored; checks cannot. With [Semgrep](https://semgrep.dev) installed, the checks run for real. The component in the app passes:

<!-- doctest: skip: needs Semgrep -->
```console
$ bin/stela check --root examples/ui-app src/modules/campaigns/campaign-filters.vue
✓ AcSelect takes :items, not :options (pkg:npm/@acme/ui-kit#select-items) passed: 0 finding(s)
✓ No credentials in source (pkg:github/acme/org-stela#no-secrets) passed: 0 finding(s)
```

A file that still uses the 1.x prop and contains a key fails both:

<!-- doctest: skip: needs Semgrep and a file that is not committed -->
```console
$ bin/stela check --root examples/ui-app src/modules/campaigns/old-filter.vue
✗ AcSelect takes :items, not :options (pkg:npm/@acme/ui-kit#select-items) failed: 1 finding(s)
    error: src/modules/campaigns/old-filter.vue:5 AcSelect takes :items in @acme/ui-kit 2.0; the options prop was removed.
✗ No credentials in source (pkg:github/acme/org-stela#no-secrets) failed: 1 finding(s)
    error: src/modules/campaigns/old-filter.vue:2 Possible AWS access key ID committed to source. Use the secret store instead.
```

(`old-filter.vue` is not committed; create it to try this. These outputs are from Semgrep 1.190.0.) The same works for Java (`@Transactional` on a private method, from the backend stela) and for the QA team's ban on fixed waits in end-to-end tests. The ui-kit check runs only because `ui-app/stela.toml` trusts `@acme/*` packages and lists `semgrep` under `[checks.allow]`, and it runs with the arguments the app gives there: a package supplies configuration, never a command line. The org check is `locked`: no repository can override it. Without Semgrep installed, checks are reported as skipped, never as passed.

## 8. Wired into the workflow

Each repository treats Stela like a package manager. `stela.toml`, `stela.lock` and the generated agent files are committed; `.stela/` is not. [ui-app/package.json](ui-app/package.json) runs `stela sync` after every `npm install`, so `stela.lock` follows the installed packages. The Java services have no install hook; there the dependency-update job runs `stela sync`. CI runs `stela sync --frozen` everywhere, which fails when `stela.lock` is stale.

[ui-app/.claude/settings.json](ui-app/.claude/settings.json) adds two Claude Code hooks: `stela install --quiet` at session start, and `stela check --hook` after every edit. The session hook only rebuilds `.stela/` from the lock. In a fresh clone, before `npm install`, it reports what is missing instead of removing that guidance from the committed files:

<!-- doctest: cwd=examples/ui-app -->
```console
$ rm -rf node_modules && stela install --quiet
warning: package.json is here, but there is no node_modules/ or package-lock.json (install dependencies first). Guidance that depends on npm packages is left out.
stela.lock does not match this workspace; .stela/ holds what was found, and no committed file was changed:
  pkg:npm/@tanstack/vue-query: in stela.lock, but the package is not installed
  pkg:npm/ag-grid-enterprise: in stela.lock, but the package is not installed
  pkg:npm/@acme/ui-kit 2.0.0: in stela.lock, but the package is not installed
Install dependencies first, or run `stela sync` to update stela.lock and the agent files.
```

The after-edit hook runs the checks. When one fails, it exits with status 2, and Claude Code shows the findings to the agent:

<!-- doctest: skip: needs Semgrep and a file that is not committed -->
```console
$ echo '{"tool_name":"Edit","tool_input":{"file_path":"src/modules/campaigns/old-filter.vue"}}' | stela check --hook
stela check failed: AcSelect takes :items, not :options (pkg:npm/@acme/ui-kit#select-items)
  error: src/modules/campaigns/old-filter.vue:5 AcSelect takes :items in @acme/ui-kit 2.0; the options prop was removed.
stela check failed: No credentials in source (pkg:github/acme/org-stela#no-secrets)
  error: src/modules/campaigns/old-filter.vue:2 Possible AWS access key ID committed to source. Use the secret store instead.
```
