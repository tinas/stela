# Command reference

`stela` is the reference resolver's command line. Every command takes `--root DIR`, the workspace root, which defaults to the current directory. Except `facts`, `diff` and `validate`, a command refuses to run where the root has no `stela.toml`, and names the nearest folder above that has one. `stela <command> --help` prints the same options.

| Command | What it does | Changes committed files? |
|---|---|---|
| [`resolve`](#resolve) | What applies to a file and task, and why | No |
| [`facts`](#facts) | The dependencies and imports Stela sees | No |
| [`sync`](#sync) | Resolve; write the agent files, `stela.lock` and `.stela/` | Yes |
| [`install`](#install) | Rebuild `.stela/` from `stela.lock` | No |
| [`update`](#update) | Read each repository at the commit its tag names now, then sync | Yes |
| [`lock`](#lock) | Write or verify `stela.lock` | Yes, without `--check` |
| [`check`](#check) | Run the checks for some files | No |
| [`eval`](#eval) | Run evals with an agent | No |
| [`diff`](#diff) | How guidance changed since a git ref | No |
| [`validate`](#validate) | Validate one `stela.toml` | No |

Errors in a manifest, a lock file or a repository print `error: …` and exit with status 2. Warnings go to standard error and never change the exit status.

## resolve

```
stela resolve [path] [--task TASK] [--json]
```

Lists the active inscriptions for a file and/or task, from general to specific, with the reason each one applies, and the excluded ones with the reason they do not. `path` is relative to the current directory or to the workspace root. `TASK` is `feature`, `fix`, `refactor`, `test`, `review`, `upgrade`, `docs`, or an extension task with a dot. With `--json`, the same as JSON. Exits with 1 when the inscriptions contain an error, such as an override of a locked inscription.

## facts

```
stela facts [path] [--task TASK]
```

Prints, as JSON, the dependencies Stela found (each with its version and the file it came from), the dependencies a file imports, and warnings about build files it could not read. [ecosystems.md](ecosystems.md) says where each ecosystem's facts come from.

## sync

```
stela sync [--quiet] [--frozen]
```

Resolves every source the workspace declares, and writes the generated block in `AGENTS.md`, the `@AGENTS.md` import in `CLAUDE.md`, the rule files for Claude Code, Copilot and Cursor, the skill folders, and `stela.lock`. Those name each guide and where it is, and never copy its text. It copies each file of another stela that they name into `.stela/`, once, and nothing else; `.stela/` is not committed. Commit the rest. It prints each committed file it wrote or removed, and only those: when nothing changed, it says that everything is up to date. Repositories stay on the commits in `stela.lock` unless their `from` changed.

Run it when `stela.toml` or your dependencies change, by hand or from a `postinstall` script. Never run it from an agent's session hook: a session can start before dependencies are installed, and a sync there would remove their guidance. Hooks run `stela install`.

- `--quiet` prints nothing but warnings.
- `--frozen` fails with status 2, naming every difference, such as content that changed under the same version, instead of changing `stela.lock`. For CI, followed by `git status --porcelain`, which must print nothing: it also shows generated files that are new and not committed.

It warns when the always-on guidance is over `render.budget`, and when a stela leaves the lock because its package is not installed.

## install

```
stela install [--quiet] [--hook]
```

Rebuilds `.stela/` from `stela.lock`, like `npm ci`, and changes no committed file. Use it in session-start hooks and in cloud agents' setup steps. When `stela.lock` lists something it cannot find, such as a package that is not installed yet, it says so, names every file that `AGENTS.md` and the rule files point to and that is still not in `.stela/`, and exits with status 1, but still installs what it found. It never installs content that differs from `stela.lock` under the same version and commit.

- `--quiet` prints nothing unless something is missing.
- `--hook` is for an agent's session-start hook, whose output the agent reads: it always exits with status 0, prints nothing when every file is in place, and otherwise prints, on standard output, the files that are missing and why, and asks the agent to tell the user.

## update

```
stela update [--quiet]
```

Like `sync`, but first reads every repository at the commit its tag names now: a tag that was moved, or a branch's latest commit. The change shows up in `stela.lock`. To move to a new release, change the tag in `from` instead, and run `stela sync`.

## lock

```
stela lock [--check]
```

Writes `stela.lock` without rendering anything. With `--check`, writes nothing and exits with 1, naming every difference, when the lock is out of date.

## check

```
stela check [files...] [--changed [REF]] [--hook]
```

Runs the checks that apply to the files, and prints each result: passed, failed with findings, or skipped (the tool is not installed, or the `checks` of its `[[use]]` entry do not list it). Tools are looked up in the absolute directories on `PATH`, never in the current directory. Only the workspace's own `stela.toml` names a command: a check from any other stela, a package's or your organization's, runs with the arguments that `checks` on its `[[use]]` entry gives for its tool, never with its own, and never runs a program found inside the workspace, such as one in `node_modules/.bin`. Exits with 1 when a check fails.

- `--changed [REF]` adds the files changed since `REF`'s merge base with `HEAD`, committed or not, and new untracked files. Without `REF`, the uncommitted changes. In CI: `--changed origin/main`, with the base branch's history fetched.
- `--hook` reads the edited file from a coding agent's hook payload on standard input (Claude Code's `tool_input.file_path`), and exits with 2 when a check fails, so that the findings go back to the agent. Files outside the workspace are ignored.

## eval

```
stela eval --agent CMD [--only REF] [--keep]
```

Runs the workspace's own evals (SPEC §5.2): copies the fixture into a temporary directory, writes the covered guidance into its `AGENTS.md`, runs `CMD` there, and checks the assertions. In `CMD`, `{prompt}`, `{prompt_file}` and `{workdir}` are replaced, and the environment has `STELA_PROMPT` and `STELA_TASK`. Exits with 1 when an eval fails, or when there are none.

- `--only REF` runs the evals of one stela id, or one eval ref. It is the only way to run another stela's evals, such as a package's: an eval's prompt goes to an agent that acts with your permissions.
- `--keep` keeps the eval directories and prints where they are.

## diff

```
stela diff [REF] [--format text|markdown]
```

Shows how guidance changed since `REF` (default `HEAD`): every stela that was added or removed, or whose version, `from`, commit or content changed in `stela.lock`, and the diff of the generated agent files and of `.stela/`, where the text of linked guidance is. `--format markdown` writes a pull request comment, and nothing when nothing changed; the GitHub Action posts it.

## validate

```
stela validate PATH
```

Loads one `stela.toml` (or the directory that holds it) and reports its inscriptions and labels, or the first error. It does not guess what the stela is for: it checks it for every role it can have, as a repository's own stela, which reads both halves of the file ([SPEC §4.1](../SPEC.md#41-what-a-stela-publishes-and-how-its-repository-reads)), and as a source others use, which reads its labels. It exits with 1 when an inscription's text contains hidden characters, because such text is never delivered where another repository uses the stela. Library and organization authors run it before publishing.

## GitHub Action

The repository is also a GitHub Action that runs the resolver of the same version:

```yaml
- uses: tinas/stela@v0.2.0-alpha.1
  with:
    root: .                # the workspace root
    comment: true          # comment `stela diff` on pull requests; needs pull-requests: write
    check-changed: false   # run `stela check --changed` on pull requests; needs fetch-depth: 0
```

It fails when `stela.lock` or the generated agent files are stale, or new and not committed.
