# Getting started

This guide sets up Stela for a real organization, one step at a time. By the end you have:

- an **org stela**: one git repository with your engineering principles, used by every other repository;
- an **application repository** whose agents receive that guidance, plus the application's own notes;
- **CI** that keeps the guidance fresh;
- optionally, a **library** that ships its own guidance and local **hooks** for Claude Code.

Names such as `your-org` and `web-app` are placeholders.

## First, where things live

A stela is always the same thing: a folder with a `stela.toml` and some Markdown files. Only its home differs.

| What | Where it lives | How it is versioned |
|---|---|---|
| Org principles and policy | Its own git repository, for example `github.com/your-org/org-stela` | Git tags (`v1.0.0`); applications pin a tag |
| A team's conventions (backend, QA) | Its own git repository, for example `github.com/your-org/backend-stela` | Git tags |
| How to use a library | Inside the library's repository, published in its package | The package version |
| Community guides for open-source libraries | A shared overlay repository | Git tags |
| An application's own notes | The application repository's `stela.toml` | The application's commits |

Stela works like a package manager. `stela.toml` is your `package.json`, `stela.lock` your `pnpm-lock.yaml`, and `.stela/` your `node_modules`: the first two are committed, the last one is rebuilt by `stela sync`. The agent files it generates (`AGENTS.md`, `CLAUDE.md`, rule files) are committed too.

Who runs Stela:

| Who | Runs Stela? | Why |
|---|---|---|
| CI | Yes | `stela sync --frozen` fails when `stela.lock` or the generated files are stale |
| Developers | After cloning and after dependency updates, like `pnpm install`; usually automatically (step 5) | `.stela/` holds the linked guidance |
| Cloud agents | In their environment's setup step | Same reason |
| Whoever writes guidance | Yes | To try changes with `stela sync` and `stela resolve` |

Always-on guidance is inlined in the committed files, so every agent gets it even before a sync.

## 1. Install Stela (CI, and you while you set things up)

You need Python 3.11 or newer and git.

```bash
pipx install "git+https://github.com/tinas/stela#subdirectory=impl/python"
stela --version
```

Without pipx, install it into a virtual environment:

```bash
python3 -m venv ~/.stela-venv
~/.stela-venv/bin/pip install "git+https://github.com/tinas/stela#subdirectory=impl/python"
~/.stela-venv/bin/stela --version
```

## 2. Create the org stela

Create a new repository, `org-stela`, with two files.

`stela.toml`:

```toml
[stela]
spec = "0.1"
id = "pkg:github/your-org/org-stela"
version = "1.0.0"
description = "Engineering principles for every repository"

[[inscription]]
id = "principles"
kind = "instructions"
path = "principles.md"
summary = "Engineering principles"
load = "always"          # inlined into every agent's context
```

`principles.md`:

```markdown
# Engineering principles

- Prove it works: run the code or the tests before you call a change done.
- Fix root causes, not symptoms.
```

Check the manifest, then commit, tag and push:

```bash
stela validate . --source use
git add -A && git commit -m "Org principles"
git tag v1.0.0 && git push origin main --tags
```

Every later change to the principles is a pull request to this repository and a new tag.

## 3. Add Stela to an application

In the application repository, create `stela.toml` at the root:

```toml
[stela]
spec = "0.1"
id = "pkg:github/your-org/web-app"

[[use]]                                  # the org stela, pinned to a tag
git = "https://github.com/your-org/org-stela"
rev = "v1.0.0"

[render]
targets = ["agents-md", "claude", "copilot", "cursor"]

[[inscription]]                          # a note that belongs to this repository only
id = "module-architecture"
kind = "instructions"
path = "docs/agents/module-architecture.md"
summary = "How feature modules are laid out"
load = "always"
when.paths = ["src/modules/**"]          # only for files under src/modules
```

Write `docs/agents/module-architecture.md`. If you already keep notes for agents (a `brain/` folder, `.cursor/rules`, a long `CLAUDE.md`), this is where the notes that are truly about this repository go. Notes about a library belong to that library (step 6). Notes for the whole company belong to the org stela.

Run the resolver once:

```console
$ stela sync
wrote AGENTS.md
wrote CLAUDE.md
wrote .claude/rules/stela-pkg-github-your-org-web-app-module-architecture.md
wrote .github/instructions/stela-pkg-github-your-org-web-app-module-architecture.instructions.md
wrote .cursor/rules/stela-pkg-github-your-org-web-app-module-architecture.mdc
wrote stela.lock
```

What happened:

- `stela sync` cloned `org-stela` into `.stela/cache/` and checked out the commit that `v1.0.0` names. Everything in `.stela/` is ignored by git, like `node_modules`.
- `AGENTS.md` got a generated block with the principles. Text you already had in `AGENTS.md` is kept.
- `CLAUDE.md` got an `@AGENTS.md` import, because Claude Code reads guidance through `CLAUDE.md`. If it already imported `AGENTS.md`, nothing changed.
- Claude Code, Copilot and Cursor each got a rule file that loads only for `src/modules/**`.
- `stela.lock` records each source: for `org-stela`, the URL, the `rev` you asked for, the commit it resolved to, and a content digest. From now on, `stela sync` stays on that commit, even if someone moves the tag.

Check what an agent will get for one file:

```bash
stela resolve src/modules/billing/invoice-list.vue --task feature
```

Then commit `stela.toml`, `stela.lock`, `AGENTS.md`, `CLAUDE.md` and the rule files. Do not commit `.stela/`; it is already ignored. Anyone who clones the repository runs `stela sync` to rebuild it from the lock, exactly as they would run `pnpm install`.

## 4. Keep it fresh in CI

Add a job that installs Stela and fails when `stela.lock` or the generated files are stale. For GitHub Actions:

```yaml
name: stela
on: pull_request

jobs:
  stela:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      # If libraries ship guidance inside their packages, install dependencies first,
      # for example: pnpm install --frozen-lockfile
      - run: pipx install "git+https://github.com/tinas/stela#subdirectory=impl/python"
      - run: stela sync --frozen    # fails if stela.lock does not match stela.toml and the installed packages
      - run: git diff --exit-code   # fails if the generated agent files are stale
```

If `org-stela` is private, give the job read access before `stela sync`, for example with a token stored as a secret:

```yaml
      - run: git config --global url."https://x-access-token:${{ secrets.ORG_STELA_TOKEN }}@github.com/".insteadOf "https://github.com/"
```

On dependency-update pull requests (Renovate, Dependabot) you may prefer CI to run `stela sync` without `--frozen` and commit `stela.lock` and the generated files. Then reviewers see the guidance change next to the version bump.

Gradle, Maven, Cargo and CMake repositories use the same job. Stela reads their lock files (`gradle.lockfile`, `Cargo.lock`, `conan.lock`, `go.mod`); it needs no install script.

## 5. Let `stela sync` run on its own

Nobody should have to remember the sync. Pick the places that fit your team; each one does nothing on machines without Stela.

After every install, in `package.json` (npm, pnpm, yarn):

```json
{ "scripts": { "postinstall": "stela sync || echo 'stela is not installed: skipping'" } }
```

In a cloud agent's environment (Copilot coding agent, Codex, Claude Code on the web), add the install command from step 1 and `stela sync` to its setup step.

For Claude Code, sync at session start and run the checks after each edit, in `.claude/settings.json`:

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

The `if command -v stela` guard makes both hooks do nothing on machines without Stela. When a check fails, `stela check --hook` exits with status 2, and Claude Code shows the findings to the agent so it can fix them.

Teams that prefer no sync step at all can set `[render] vendor = true` in `stela.toml` and commit `.stela/`, as Go projects commit `vendor/`.

## 6. Ship guidance inside a library

For an internal library, for example a component library published to npm:

1. Add `stela.toml` at the package root. Its `id` is the package's own purl, such as `pkg:npm/@your-org/ui-kit`.
2. Put the content next to it, for example in `agents/`, and add an eval for the most important rule.
3. Include both in the package. In `package.json`: `"files": ["dist", "stela.toml", "agents"]`. For a jar, put them under `META-INF/stela/`.
4. Publish as usual.

Applications get the new guidance on their next dependency update, because CI installs dependencies and runs `stela sync`. Each application gets the guidance for the version it installed, and the update pull request shows the change in `stela.lock`.

Checks that ship inside a library run only if the application allows the tool:

```toml
[checks]
allow = ["semgrep"]
```

## 7. Change guidance later

- **Org or team guidance:** open a pull request in `org-stela`, merge it, tag `v1.1.0`. In each application, change `rev` to `v1.1.0` and run `stela sync`. The pull request shows the new commit and digest in `stela.lock` and the changed text in `AGENTS.md`.
- **A source that follows a branch** (`rev = "main"`): run `stela update` to move the lock to the branch's latest commit. Without it, `stela sync` stays on the locked commit.
- **Library guidance:** change it in the same pull request as the code it describes. It ships with the next release.
- **The application's own notes:** edit the Markdown file and run `stela sync`.

## When something looks wrong

| Command | Shows |
|---|---|
| `stela facts <file>` | The dependencies, language and imports the resolver sees |
| `stela resolve <file> --task <task>` | What applies to that file, what does not, and why |
| `stela lock --check` | Whether `stela.lock` matches the current sources |
| `stela update` | Re-resolves every git `rev` and rewrites `stela.lock` |
| `stela validate <dir>` | Whether a `stela.toml` is valid |

The worked example in [examples/](../examples/README.md) has all of this in one place. There, every repository sits in one folder and points to the others with `path = "../…"`. In a real setup each of them is its own git repository, as in this guide.
