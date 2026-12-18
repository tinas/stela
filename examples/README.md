# Worked example: Acme

Acme is a fictional company with the problem Stela solves. Its UI team keeps agent notes in one repository, its backend team keeps different notes in another, and its QA team has a third set. Every library guide is copied into every repository that uses the library, and the copies go stale.

This directory shows Acme after adopting Stela. Every command below runs from the repository root, and the output shown is real.

```
examples/
├── acme-org-stela/        organization stela: principles, a locked secrets check, a review checklist
├── acme-backend-stela/    backend team stela: service layer, migrations, a check, a test-writing skill
├── overlays/              community stelae for packages that ship none (TanStack Query, AG Grid, Spring Boot, Arrow)
├── ui-app/                Vue app; @acme/ui-kit in node_modules ships its own stela
├── campaign-service/      Spring Boot service with Flyway SQL migrations (gradle.lockfile)
├── report-engine/         C++ library (conan.lock)
└── agents/naive-agent.py  a stand-in agent for running evals without an API key
```

The packages under `ui-app/node_modules` are committed as fixtures. In a real project they would come from `npm install`.

**Read this before the rest.** To keep the example in one place, every “repository” here is a folder, and they point to each other with `path = "../acme-org-stela"`. In a real setup, `acme-org-stela`, `acme-backend-stela` and `overlays` are each their own git repository, referenced with `git = "https://…"` and a tagged `rev`. [docs/getting-started.md](../docs/getting-started.md) shows that setup step by step.

## 1. One protocol, four languages

The same org stela reaches every repository. Everything else is selected by facts about the file.

```console
$ bin/stela resolve src/main/resources/db/migration/V42__add_budget_daily_cap.sql --root examples/campaign-service
target   src/main/resources/db/migration/V42__add_budget_daily_cap.sql  [sql]  task: -
imports  none

active (4), general → specific
  ● pkg:github/acme/org-stela#principles                     use        always     applies everywhere
  ● pkg:github/acme/org-stela#no-secrets                     use        check      applies everywhere
  ● pkg:github/acme/backend-stela#migrations                 use        always     org.flywaydb/flyway-core 10.20.1; path matches **/db/migration/**
  ● pkg:github/acme/campaign-service#budget-domain           workspace  always     applies everywhere

excluded (5)
  ○ pkg:maven/org.springframework.boot/spring-boot#patterns  target language is not java or kotlin
  ○ pkg:github/acme/org-stela#review                         only for task review
  ○ pkg:github/acme/backend-stela#service-layer              target language is not java or kotlin
  ○ pkg:github/acme/backend-stela#transactional-private      target language is not java
  ○ pkg:github/acme/backend-stela#integration-test           target language is not java or kotlin
```

SQL has no imports and no package manager of its own. The migrations guidance is selected by the file's path and by Flyway being present in the service's `gradle.lockfile`.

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

The community overlay for Arrow covers version 16. The engine uses 17, so the old guidance stays out.

## 2. Teams override the community, explicitly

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

excluded (3)
  ○ pkg:maven/org.springframework.boot/spring-boot#patterns  overridden by pkg:github/acme/backend-stela#service-layer
  ○ pkg:github/acme/org-stela#review                         only for task review
  ○ pkg:github/acme/backend-stela#migrations                 path does not match **/db/migration/**
```

The backend stela says `overrides = ["pkg:maven/org.springframework.boot/spring-boot#patterns"]`. The generic Spring guide is replaced by the team's, and nobody has to guess which one wins.

## 3. Rendered into the files agents already read

```console
$ bin/stela sync --root examples/ui-app
wrote AGENTS.md
wrote CLAUDE.md
wrote .claude/rules/stela-pkg-npm-acme-ui-kit-index.md
wrote .claude/rules/stela-pkg-github-acme-ui-app-module-architecture.md
wrote .github/instructions/stela-pkg-npm-acme-ui-kit-index.instructions.md
wrote .github/instructions/stela-pkg-github-acme-ui-app-module-architecture.instructions.md
wrote .cursor/rules/stela-pkg-npm-acme-ui-kit-index.mdc
wrote .cursor/rules/stela-pkg-github-acme-ui-app-module-architecture.mdc
wrote stela.lock
```

The results are committed so you can read them: [ui-app/AGENTS.md](ui-app/AGENTS.md), [ui-app/CLAUDE.md](ui-app/CLAUDE.md) (an `@AGENTS.md` import), [ui-app/stela.lock](ui-app/stela.lock), and the rule files under `ui-app/.claude`, `ui-app/.github` and `ui-app/.cursor`. Do the same for [campaign-service](campaign-service/AGENTS.md) and [report-engine](report-engine/AGENTS.md).

## 4. Guidance that proves itself

`@acme/ui-kit` 2.0 renamed `AcSelect`'s `options` prop to `items`. The package ships an eval that asks an agent to build a filter and checks the result:

```console
$ bin/stela eval --root examples/ui-app --agent "python3 $PWD/examples/agents/naive-agent.py"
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

`bin/stela lock --check --root examples/ui-app` fails as well, because the guidance's digest no longer matches `stela.lock`. The naive agent follows guidance when it has it, and otherwise falls back to the old API, the way models trained on older code do. To run the eval with a real agent, pass that agent's command to `--agent`.

## 5. Checks

With [Semgrep](https://semgrep.dev) installed, the checks run for real. The component in the app passes:

```console
$ bin/stela check --root examples/ui-app src/modules/campaigns/campaign-filters.vue
✓ AcSelect takes :items, not :options (pkg:npm/@acme/ui-kit#select-items) passed: 0 finding(s)
✓ No credentials in source (pkg:github/acme/org-stela#no-secrets) passed: 0 finding(s)
```

A file that still uses the 1.x prop and contains a key fails both checks:

```console
$ bin/stela check --root examples/ui-app src/modules/campaigns/old-filter.vue
✗ AcSelect takes :items, not :options (pkg:npm/@acme/ui-kit#select-items) failed: 1 finding(s)
    error: src/modules/campaigns/old-filter.vue:5 AcSelect takes :items in @acme/ui-kit 2.0; the options prop was removed.
✗ No credentials in source (pkg:github/acme/org-stela#no-secrets) failed: 1 finding(s)
    error: src/modules/campaigns/old-filter.vue:2 Possible AWS access key ID committed to source. Use the secret store instead.
```

The ui-kit check runs only because `ui-app/stela.toml` lists `semgrep` under `[checks] allow`. Without that line, a dependency's check is reported as skipped. The org check is `locked`: no repository can override it. Without Semgrep installed, both checks are reported as skipped, never as passed.

## 6. Wiring it into the app

`ui-app` treats Stela like a package manager. `stela.toml`, `stela.lock` and the generated agent files are committed; `.stela/` is not, just like `node_modules`. [ui-app/package.json](ui-app/package.json) runs `stela sync` after every `npm install`, so the linked guidance is always there, and does nothing on machines without Stela. CI runs `stela sync --frozen`, which fails when `stela.lock` is stale.

[ui-app/.claude/settings.json](ui-app/.claude/settings.json) adds two Claude Code hooks: `stela sync --quiet` at session start, and `stela check --hook` after every edit. When a check fails, the hook exits with status 2 and Claude Code shows the findings to the agent:

```console
$ echo '{"tool_name":"Edit","tool_input":{"file_path":"src/modules/campaigns/old-filter.vue"}}' | stela check --hook
stela check failed: AcSelect takes :items, not :options (pkg:npm/@acme/ui-kit#select-items)
  error: src/modules/campaigns/old-filter.vue:5 AcSelect takes :items in @acme/ui-kit 2.0; the options prop was removed.
stela check failed: No credentials in source (pkg:github/acme/org-stela#no-secrets)
  error: src/modules/campaigns/old-filter.vue:2 Possible AWS access key ID committed to source. Use the secret store instead.
```

(`old-filter.vue` is not committed; create it to try this. These outputs are from Semgrep 1.190.0.)
