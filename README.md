<p align="center">
  <img src="assets/stela-hero.svg" width="100%" alt="Stela: guidance from the org, libraries, teams and the repo flows into one stone stela and out to Claude Code, Copilot, Cursor and AGENTS.md">
</p>

# Stela

**Dependency-managed guidance for coding agents.** Spec draft 0.1.

Libraries, teams and repositories each know things a coding agent needs: how an API is meant to be used, what a team's conventions are, how a codebase is put together. Today that knowledge is copied by hand into `AGENTS.md`, `CLAUDE.md`, `.cursor/rules` and `.github/instructions`. The copies drift away from the code, differ between agents, and stop at the edge of the JavaScript ecosystem.

Stela lets each owner publish guidance **next to its code**, in a small manifest called a *stela*. A resolver then picks the right guidance for the file and task at hand, based on the versions you actually have installed. It locks that choice like any other dependency and writes it into the files your agents already read. It works the same way for npm, Maven, Cargo, Go, Conan, PyPI, and for code with no package manager at all.

> A stela is a stone slab carved with laws and set up in public, as Hammurabi's code was. Guidance in Stela is the same: public, fixed to a version, placed where it applies.

## In 30 seconds

A library ships a stela inside its package:

```toml
# node_modules/@acme/ui-kit/stela.toml
[stela]
spec = "0.1"
id = "pkg:npm/@acme/ui-kit"

[[inscription]]
id = "index"
kind = "instructions"                   # plain Markdown
path = "agents/index.md"
load = "always"
when.langs = ["vue"]

[[inscription]]
id = "select-items"
kind = "check"                          # runs an existing linter, reports SARIF
path = "agents/checks/select-items.yml"
tool = "semgrep"
args = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]

[[inscription]]
id = "select-filter"
kind = "eval"                           # proves agents get it right with this guidance
path = "agents/evals/select-filter.toml"
covers = ["index"]
```

An application says where its other guidance comes from:

```toml
# stela.toml
[stela]
spec = "0.1"
id = "pkg:github/acme/ui-app"

[[use]]                                 # organization and team stelae
git = "https://github.com/acme/org-stela"
rev = "v3.1.0"

[[overlay]]                             # community stelae for packages that ship none yet
git = "https://github.com/tinas/stela-overlays"
rev = "v0.1.0"
```

Ask what applies to a file, and why:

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

excluded (4)
  ○ pkg:npm/@tanstack/vue-query#migrate-v4-v5   only for task upgrade
  ○ pkg:npm/ag-grid-enterprise#single-entry     target does not import ag-grid-enterprise
  ○ pkg:npm/@acme/ui-kit#select-filter          evals are run, not loaded
  ○ pkg:github/acme/org-stela#review            only for task review
```

Write it where agents read it, and lock it:

```console
$ stela sync
wrote AGENTS.md                         # a generated block; your own text is kept
wrote CLAUDE.md                         # imports AGENTS.md for Claude Code
wrote .claude/rules/stela-…md           # path-scoped rules for Claude Code
wrote .github/instructions/stela-….md   # … for GitHub Copilot
wrote .cursor/rules/stela-….mdc         # … for Cursor
wrote stela.lock
```

When `@acme/ui-kit` 2.0 is released, the dependency update pull request also shows that the guidance changed:

```diff
 [[stela]]
 id = "pkg:npm/@acme/ui-kit"
-version = "1.9.0"
-digest = "sha256:5d1e…"
+version = "2.0.0"
+digest = "sha256:4b24…"
```

The library's own CI runs its evals with a real agent. If the guidance goes stale, the eval fails before the release does:

```console
$ stela eval --agent "claude -p --permission-mode acceptEdits {prompt}"
FAIL  pkg:npm/@acme/ui-kit#select-filter  (covers index)
      ✓ src/Filters.vue contains 'AcSelect'
      ✗ src/Filters.vue does not match /:items=/
```

## How it works

| | |
|---|---|
| **Stela** | A `stela.toml` plus the files it points to. It wraps formats you already have: Markdown, [Agent Skills](https://agentskills.io), and linter configurations. |
| **Inscriptions** | Units of guidance: `instructions`, `skill`, `check` and `eval`. Extension kinds are namespaced. |
| **Sources** | A stela is reached in one of four ways: from the **workspace**, through **use** (organization and team stelae over git), as a **dependency** (shipped inside a package), or as an **overlay** (a community stela for a package that ships none). They are listed here from most to least specific. |
| **Facts** | Selection runs on facts, not on any one package manager: installed deps as [purls](https://github.com/package-url/purl-spec), the file path, its language, its imports, and the task. This is why Java, SQL, C++ and TypeScript work alike. |
| **Lock** | `stela.lock` pins every git source to a commit and records a content digest for every stela. Changes in guidance show up in code review, and CI fails when the lock is stale. |
| **Render** | Guidance is written into `AGENTS.md`, Claude Code rules, Copilot instructions and Cursor rules. No vendor has to adopt anything. |
| **Checks** | Deterministic rules run through tools you already use, with SARIF output. A dependency can never make Stela execute code. |
| **Evals** | Evals prove that guidance leads agents to correct code, and catch it when it stops doing so. |

## How agents use it

An agent does not have to run anything to get guidance. Stela works in three layers:

| Layer | Who does it | What happens |
|---|---|---|
| **Read** | Nobody: `stela sync` already wrote the files | Each agent loads the files it always loads: `AGENTS.md`, `CLAUDE.md` (which `stela sync` makes import `AGENTS.md`), and the path-scoped rules in `.claude/rules`, `.github/instructions` and `.cursor/rules`, which load only for matching files. |
| **Ask** | The agent, when it needs to | Conditional guidance shows up as “When …, read …” pointers, and the agent opens the file. It can also run `stela resolve <file> --task <task>` to see exactly what applies. |
| **Enforce** | Hooks and CI, not the agent’s goodwill | `stela check` runs the checks. As a Claude Code hook, a failure exits with status 2 and the findings go back to the agent. In CI, `stela sync --frozen` fails when guidance changed without a sync. |

### Like a package manager

Stela works like the package managers you already use:

| Stela | npm / pnpm | Committed? |
|---|---|---|
| `stela.toml` | `package.json` | Yes: what you want |
| `stela.lock` | `pnpm-lock.yaml` | Yes: exactly what you got (git commits and content digests) |
| `.stela/` | `node_modules/` | No: rebuilt by `stela sync` |
| `AGENTS.md`, `CLAUDE.md`, rule files | generated code | Yes: the generated parts are marked |

So a plain clone already gives every agent the always-on guidance, because it is inlined in the committed files. Guidance that is only linked lives in `.stela/` and arrives with `stela sync`, the way packages arrive with `pnpm install`. Run it by hand, or let it run on its own:

| Where | How |
|---|---|
| npm, pnpm, yarn | `"postinstall": "stela sync \|\| echo 'stela is not installed: skipping'"` |
| Claude Code | a `SessionStart` hook, below |
| Cloud agents | add `stela sync` to the environment's setup step |
| CI, every stack | `stela sync --frozen`, then `git diff --exit-code` |

In CI, `--frozen` fails when `stela.lock` is stale, and `git diff` fails when the committed agent files are:

```yaml
- run: pipx install "git+https://github.com/tinas/stela#subdirectory=impl/python"
- run: stela sync --frozen
- run: git diff --exit-code
```

The lock pins every git source to a commit. If someone moves the `v1.0.0` tag of your org stela, nothing changes until you run `stela update`, and then the change shows up in `stela.lock` for review.

Claude Code hooks (`.claude/settings.json`) that sync at session start and check every edit. They do nothing on machines without Stela:

```json
{
  "hooks": {
    "SessionStart": [{ "hooks": [{ "type": "command",
      "command": "if command -v stela >/dev/null; then stela sync --quiet; fi" }] }],
    "PostToolUse": [{ "matcher": "Edit|MultiEdit|Write", "hooks": [{ "type": "command",
      "command": "if command -v stela >/dev/null; then stela check --hook; fi" }] }]
  }
}
```

Teams that prefer no install step at all can set `[render] vendor = true` and commit `.stela/`, as Go's `vendor/` does. The hooks are always yours: Stela never installs a hook from a dependency. [docs/getting-started.md](docs/getting-started.md) walks through a real setup step by step.

## Try it

The repository contains a worked example: a fictional company with an organization stela, a backend team stela, community overlays, and three applications (Vue, Spring with SQL migrations, and C++). [examples/README.md](examples/README.md) walks through it.

To install the resolver (it is not on PyPI yet):

```bash
pipx install "git+https://github.com/tinas/stela#subdirectory=impl/python"
```

Or run it from a checkout, without installing:

```bash
git clone https://github.com/tinas/stela && cd stela
bin/stela resolve src/main/java/com/acme/budget/BudgetService.java --task test --root examples/campaign-service
bin/stela sync --root examples/ui-app
bin/stela eval --root examples/ui-app --agent "python3 $PWD/examples/agents/naive-agent.py"
python3 -m unittest discover -s impl/python/tests
```

The reference resolver needs Python 3.11 or newer and nothing else.

## Documents

- [PHILOSOPHY.md](PHILOSOPHY.md): the six ideas Stela is built on
- [SPEC.md](SPEC.md): the protocol, draft 0.1
- [DECISIONS.md](DECISIONS.md): every design decision and why it was made
- [ROADMAP.md](ROADMAP.md): what comes next
- [docs/getting-started.md](docs/getting-started.md): set up Stela in a real repository, step by step
- [ADOPTING.md](ADOPTING.md): how an organization adopts Stela, step by step
- [conformance/](conformance/): language-neutral test cases every resolver must pass
- [schema/](schema/): JSON Schemas for `stela.toml` and `stela.lock`

## What Stela is not

Stela does not let agents talk to each other (see A2A), does not call tools (see MCP), and is not a memory store. It answers one question: *what should an agent know before it touches this file?*

## Status

Draft. We are building in the open. The specification, the reference resolver and the decision log change together, and breaking changes are expected before 1.0. Issues and discussion are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[Apache-2.0](LICENSE)
