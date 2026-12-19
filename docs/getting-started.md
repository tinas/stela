# Getting started

This guide sets up Stela for an organization, one step at a time. For a five-minute tour with a single repository, start with the [quickstart](quickstart.md). It works the same for a TypeScript app, a Java service, a Go module or a repository of SQL and Terraform. By the end you have:

- an **org stela**: one git repository with your engineering principles, used by every other repository;
- a **repository** whose agents receive that guidance, plus the repository's own notes;
- **CI** that keeps the guidance fresh, and a **hook** that runs the checks after every agent edit;
- optionally, a **library** that ships its own guidance.

Names such as `your-org` and `billing-service` are placeholders. Every output below is from a real run.

## First, where things live

A stela is always the same thing: a folder with a `stela.toml` and some Markdown files. Only its home differs.

| What | Where it lives | How it is versioned |
|---|---|---|
| Org principles and policy | Its own git repository, for example `github.com/your-org/org-stela` | Git tags (`v1.0.0`); repositories pin a tag |
| A team's conventions (backend, UI, QA) | Its own git repository, for example `github.com/your-org/backend-stela` | Git tags |
| How to use a library | Inside the library, published in its package | The package version |
| Community guides for open-source libraries | A shared guides repository, an ordinary stela | Git tags |
| A repository's own notes | The repository's `stela.toml` | The repository's commits |

Stela works like a package manager. `stela.toml` says what a repository wants and `stela.lock` what it got. The agent files Stela generates (`AGENTS.md`, `CLAUDE.md`, rule files) name each guide and where it is, and never copy its text. Other stelas' guides are copied once into `.stela/`, which, like `node_modules`, is not committed. Three commands matter:

- `stela sync` resolves again, and updates `stela.lock`, the agent files and `.stela/`, like `npm install` or `cargo build`. Run it when you change `stela.toml` or your dependencies.
- `stela install` rebuilds `.stela/` from `stela.lock` and changes no committed file, like `npm ci`. Session hooks and setup steps run it.
- `stela update` does the same as `sync`, but first reads each repository at the commit its tag names now, like `npm update`. Run it when someone moved a tag on purpose.

## 1. Install Stela

You need Python 3.11 or newer and git. Stela does not use Python for anything else, and it works the same for every language.

```bash
pipx install "git+https://github.com/tinas/stela@v0.2.0-alpha.1#subdirectory=impl/python"
stela --version
```

Spec 0.2 is a pre-release: the manifest format may still change before 0.2.0. It is not on PyPI yet.

Without pipx, install it into a virtual environment:

```bash
python3 -m venv ~/.stela-venv
~/.stela-venv/bin/pip install "git+https://github.com/tinas/stela@v0.2.0-alpha.1#subdirectory=impl/python"
~/.stela-venv/bin/stela --version
```

## 2. Create the org stela

Create a repository, `org-stela`, with two files.

`stela.toml`:

```toml
[stela]
spec = "0.2"
id = "pkg:github/your-org/org-stela"      # the purl repositories use it by
description = "Engineering principles for every repository"

[[inscription]]           # every agent reads it before any task
path = "principles.md"
description = "Engineering principles"
```

There is no version key: the version is the git tag that repositories ask for.

`principles.md`:

```markdown
# Engineering principles

- Prove it works: run the code or the tests before you call a change done.
- Fix root causes, not symptoms.
```

Every key is explained in the [`stela.toml` reference](stela-toml.md). Editors with TOML support (Even Better TOML, Taplo, Tombi) validate and complete `stela.toml`, and describe its keys on hover, when its first line points to the schema:

```toml
#:schema https://raw.githubusercontent.com/tinas/stela/main/schema/0.2/stela.schema.json
```

Check the manifest as a stela that other repositories use, then commit, tag and push:

```console
$ stela validate .
ok  pkg:github/your-org/org-stela  1 inscription(s): instructions
$ git add -A && git commit -m "Org principles"
$ git tag v1.0.0 && git push origin main --tags
```

Every later change to the principles is a pull request to this repository and a new tag. A team stela (`backend-stela`, `frontend-stela`) is made the same way. Repositories list it after the org stela: a source declared later wins a conflict, as a later stylesheet does in CSS.

## 3. Add Stela to a repository

In the repository, create `stela.toml` at the root:

```toml
[stela]
spec = "0.2"
id = "pkg:github/your-org/billing-service"

[[use]]                                  # the org stela, at a tag
from = "pkg:github/your-org/org-stela@v1.0.0"

[[inscription]]                          # true for this whole repository
path = "docs/agents/architecture.md"
description = "How this service is put together"

[[inscription]]                          # only for the HTTP API code
path = "docs/agents/api-conventions.md"
description = "Error format and versioning of the public API"
when.paths = ["**/api/**"]
```

`from` names the source by its purl: `pkg:github/your-org/org-stela@v1.0.0` is `https://github.com/your-org/org-stela` at the tag `v1.0.0`. A repository on another host adds `?repository_url=https://gitlab.your-org.internal`; any other git address goes in `?vcs_url=git+https://…`. The repository's own inscriptions come last, so they win over everything it uses.

Write the two Markdown files. If you already keep notes for agents (a notes folder, `.cursor/rules`, a long `CLAUDE.md`), this is where the notes that are truly about this repository go. Notes about a library belong to that library (step 6), notes for a whole team to the team's stela, and notes for the whole company to the org stela. [adopting.md](adopting.md) helps with the sorting.

Run the resolver once:

```console
$ stela sync
wrote .stela/.gitignore
wrote .stela/pkg-github-your-org-org-stela/
wrote AGENTS.md
wrote CLAUDE.md
wrote .claude/rules/stela-pkg-github-your-org-billing-service-api-conventions.md
wrote .github/instructions/stela-pkg-github-your-org-billing-service-api-conventions.instructions.md
wrote .cursor/rules/stela-pkg-github-your-org-billing-service-api-conventions.mdc
wrote stela.lock
```

What happened:

- `stela sync` cloned `org-stela` into `.stela/cache/`, checked out the commit that `v1.0.0` names, and copied `principles.md` into `.stela/pkg-github-your-org-org-stela/`. Git ignores all of `.stela/`.
- `AGENTS.md` got a generated block that names the principles and the architecture note, each as an `@path` import: Claude Code and Copilot's CLI load them on their own, and other agents read them from there. Text you already had in `AGENTS.md` is kept.
- `CLAUDE.md` got an `@AGENTS.md` import, because Claude Code reads guidance through `CLAUDE.md`. If it already imported `AGENTS.md`, nothing changed.
- Claude Code, Copilot and Cursor each got a rule file that loads only for files under an `api/` directory and says to read `docs/agents/api-conventions.md` first.
- `stela.lock` records the `from` you asked for, the commit it resolved to, and a digest of the content. From now on, Stela stays on that commit, even if someone moves the tag.

Check what an agent gets for one file:

```console
$ stela resolve src/api/invoices.ts --task feature
target   src/api/invoices.ts  task: feature
imports  none

active (3), general → specific
  ● pkg:github/your-org/org-stela#principles             use        always     applies everywhere
  ● pkg:github/your-org/billing-service#architecture     workspace  always     applies everywhere
  ● pkg:github/your-org/billing-service#api-conventions  workspace  always     path matches **/api/**
```

Commit `stela.toml`, `stela.lock`, `AGENTS.md`, `CLAUDE.md` and the rule files. Anyone who clones the repository runs `stela install` to rebuild `.stela/` from the lock, and has the same guidance.

If the org stela has checks, the repository decides whether they run: only its own `stela.toml` names a command. Allow the tool, and give its arguments, on the org stela's entry:

```toml
[[use]]
from = "pkg:github/your-org/org-stela@v1.0.0"
checks.semgrep = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]
```

Every repository of the same kind gets the same `stela.toml`: for your next service, copy it and change `id`. Only the notes that are about one repository differ. [examples/](../examples/README.md#a-repository-file-by-file) shows two services and two dashboards that do this.

Guidance can also depend on what the repository uses. `when.deps = ["pkg:npm/@tanstack/vue-query"]` applies only where TanStack Query is a dependency, and `when.imports = ["pkg:npm/@tanstack/vue-query"]` only to files that import it. Stela reads dependencies from installed packages, lock files, or a CycloneDX SBOM that your build writes and `facts.sbom` lists. [ecosystems.md](ecosystems.md) says what it reads for each language. To see it, run `stela facts`.

## 4. Keep it fresh in CI

On GitHub, add the Stela action. It fails when `stela.lock` or the generated files are stale, and can comment on each pull request what agents will read differently:

```yaml
name: stela
on: pull_request
permissions:
  contents: read
  pull-requests: write        # only for comment: true

jobs:
  stela:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      # If guidance depends on your dependencies, make them visible first:
      #   npm ci, ./mvnw -B -q package -DskipTests, ./gradlew assemble, go mod download, ...
      - uses: tinas/stela@v0.2.0-alpha.1   # better: the commit SHA of v0.2.0-alpha.1, as for every action
        with:
          comment: true
```

In any other CI, install Stela as in step 1, run `stela sync --frozen`, and fail when `git status --porcelain` prints anything. When it fails, it says why. Here someone changed `from` to `@v1.1.0` and forgot to sync:

```console
$ stela sync --frozen
error: stela.lock does not match stela.toml and the installed packages:
  pkg:github/your-org/org-stela: from pkg:github/your-org/org-stela@v1.0.0 in stela.lock, pkg:github/your-org/org-stela@v1.1.0 now
  pkg:github/your-org/billing-service: its stela.toml or the files it lists changed
run `stela sync` (or `stela update`) and commit stela.lock
```

If `org-stela` is private, give the job read access first, for example with a token stored as a secret:

```yaml
      - run: git config --global url."https://x-access-token:${{ secrets.ORG_STELA_TOKEN }}@github.com/".insteadOf "https://github.com/"
```

On dependency-update pull requests (Renovate, Dependabot), you may let CI run `stela sync` without `--frozen` and commit the result, so that reviewers see the guidance change next to the version bump.

## 5. Let Stela run on its own

Run `stela sync` where dependencies change. For npm, pnpm and yarn, that is a `postinstall` script; for Maven, Gradle, Cargo and Go, the dependency-update job, or by hand after an upgrade:

```json
{ "scripts": { "postinstall": "stela sync || echo 'stela is not installed: skipping'" } }
```

Run `stela install` where an agent's environment starts: in a cloud agent's setup step (after the install command from step 1), and in Claude Code's session hook. The second hook runs the checks after each edit, in `.claude/settings.json`:

```json
{
  "hooks": {
    "SessionStart": [{ "hooks": [{ "type": "command",
      "command": "if command -v stela >/dev/null; then stela install --hook; else echo 'Stela is not installed, so the guidance that AGENTS.md names under .stela/ is missing from this session. Tell the user: https://github.com/tinas/stela/blob/main/docs/getting-started.md'; fi" }] }],
    "PostToolUse": [{ "matcher": "Edit|MultiEdit|Write", "hooks": [{ "type": "command",
      "command": "if command -v stela >/dev/null; then stela check --hook; fi" }] }]
  }
}
```

Missing guidance is never silent. Claude Code gives the agent what a session-start hook prints, so `stela install --hook` prints nothing when everything is installed, and otherwise names the files that are missing and why, such as a package that is not installed yet; on a machine without Stela, the hook says that instead. Agents without a session hook, such as Codex, Cursor and Copilot in a fresh clone, read the same rule in `AGENTS.md` and the rule files: a file under `.stela/` that is missing means the guidance is not installed, and they tell the user. When a check fails, `stela check --hook` exits with status 2, and Claude Code shows the findings to the agent. A hook never runs `stela sync`: a session can start in a fresh clone, before `npm install` or the first Maven build, and a sync there would remove those dependencies' guidance from the committed files.

## 6. Ship guidance inside a library

For an internal library, the guidance can travel inside the package and match the version each repository installed:

[Library authors](library-authors.md) covers this in full; in short:

1. Add a `stela.toml` whose `id` is the library's own purl, and put the content next to it, for example in `agents/`. Add an eval for the most important rule.
2. Make sure the package includes both:

   | Ecosystem | Where | `id` |
   |---|---|---|
   | npm | the package root, listed in `"files"` | `pkg:npm/@your-org/ui-kit` |
   | Maven, Gradle | `src/main/resources/META-INF/stela/`, so they land in the jar | `pkg:maven/your.group/billing-client` |
   | Cargo | the crate root, included by `cargo package` | `pkg:cargo/billing-client` |
   | Go | the module root | `pkg:golang/github.com/your-org/billing-client` |
   | PyPI | inside the import package (`billing_client/stela.toml`), as package data | `pkg:pypi/billing-client` |

3. Publish as usual.

Each repository that uses the library lists it once, in its `stela.toml`, and decides how the library's checks may run: a package supplies a check's configuration, never its command line. List what others wrote first, so that your own organization's and team's guidance, declared later, wins a conflict:

```toml
[[use]]                                  # your own npm packages, at the versions installed
from = "pkg:npm/@your-org/*"
checks.semgrep = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]

[[use]]
from = "pkg:maven/your.group/*"

[[use]]
from = "pkg:github/your-org/org-stela@v1.0.0"
```

Repositories then get the new guidance with their next dependency update. Each one gets the guidance for the version it has, and the update pull request shows the change in `stela.lock`. [ecosystems.md](ecosystems.md) has the details for each ecosystem. Run the library's evals in its own CI: `stela eval` in the library's repository runs them.

## 7. Change guidance later

- **Org or team guidance:** open a pull request in `org-stela` that changes the guidance, merge it, and tag `v1.1.0`. In each repository, change `from` to `pkg:github/your-org/org-stela@v1.1.0` and run `stela sync`. The pull request shows the new tag and commit in `stela.lock`, and the changed text in `.stela/` and `AGENTS.md`. Agents see the tag next to the guidance (`· use v1.1.0`), and there is no version key to keep in step with it.
- **A source that follows a branch** (`@main`): run `stela update` to move the lock to the branch's latest commit. Until then, Stela stays on the locked commit.
- **Library guidance:** change it in the same pull request as the code it describes. It ships with the next release.
- **The repository's own notes:** edit the Markdown file and run `stela sync`.

## When something looks wrong

`stela facts <file>` shows the dependencies and imports Stela sees; `stela resolve <file> --task <task>` shows what applies to a file and why; `stela lock --check` says how `stela.lock` differs from the sources. [cli.md](cli.md) lists every command.

The worked example in [examples/](../examples/README.md) has all of this in one place, for Java, SQL, TypeScript and C++. There, every repository sits in one folder and points to the others with `from = "../…"`. In a real setup each of them is its own git repository, used by its purl, as in this guide.
