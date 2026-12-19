# Command reference

`stela` is the reference resolver's command line. Every command takes `--root DIR`, the workspace root, which defaults to the current directory. `stela <command> --help` prints the same options.

| Command | What it does | Changes committed files? |
|---|---|---|
| [`resolve`](#resolve) | What applies to a file and task, and why | No |
| [`facts`](#facts) | The dependencies, languages and imports Stela sees | No |
| [`sync`](#sync) | Resolve; write `.stela/`, the agent files and `stela.lock` | Yes |
| [`install`](#install) | Rebuild `.stela/` from `stela.lock` | No |
| [`update`](#update) | Move git sources to what their `rev` names now, then sync | Yes |
| [`lock`](#lock) | Write or verify `stela.lock` | Yes, without `--check` |
| [`check`](#check) | Run the checks for some files | No |
| [`eval`](#eval) | Run evals with an agent | No |
| [`diff`](#diff) | How guidance changed since a git ref | No |
| [`validate`](#validate) | Validate one `stela.toml` | No |

Errors in a manifest, a lock file or a git source print `error: …` and exit with status 2. Warnings go to standard error and never change the exit status.

## resolve

```
stela resolve [path] [--task TASK] [--json]
```

Lists the active inscriptions for a file and/or task, from general to specific, with the reason each one applies, and the excluded ones with the reason they do not. `path` is relative to the current directory or to the workspace root. `TASK` is `feature`, `fix`, `refactor`, `test`, `review`, `upgrade`, `docs`, or an extension task with a dot. With `--json`, the same as JSON. Exits with 1 when the inscriptions contain an error, such as an override of a locked inscription.

## facts

```
stela facts [path] [--task TASK]
```

Prints, as JSON, the dependencies Stela found (each with its version and the file it came from), a file's languages and imports, and warnings about build files it could not read. [ecosystems.md](ecosystems.md) says where each ecosystem's facts come from.

## sync

```
stela sync [--target T]... [--quiet] [--frozen]
```

Resolves every source, copies other stelas into `.stela/`, writes the generated block in `AGENTS.md`, the `@AGENTS.md` import in `CLAUDE.md`, the rule files for Claude Code, Copilot and Cursor, the skill folders, and `stela.lock`. Git sources stay on the commits in `stela.lock` unless their `rev` changed. Run it when `stela.toml` or your dependencies change; never from a session hook (use `install`).

- `--target T` renders only that target (`agents-md`, `claude`, `copilot`, `cursor`), and may be repeated. The default is `[render] targets`.
- `--quiet` prints nothing but warnings.
- `--frozen` fails with status 2, naming every difference, instead of changing `stela.lock`. For CI, followed by `git diff --exit-code`.

It warns when the always-on guidance is over `[render] budget`, and when a stela leaves the lock because its package is not installed.

## install

```
stela install [--quiet]
```

Rebuilds `.stela/` from `stela.lock`, like `npm ci`, and changes no committed file. Use it in session-start hooks and in cloud agents' setup steps. When `stela.lock` lists something it cannot find, such as a package that is not installed yet, it names each difference and exits with 1; it still installs what it found, except a stela whose content differs from the lock under the same version or commit, which it never installs. With `[render] vendor = true` it only verifies, because `.stela/` is committed. `--quiet` prints nothing unless the lock does not match.

## update

```
stela update [--target T]... [--quiet]
```

Like `sync`, but first moves every git source to the commit its `rev` names now: a branch's latest commit, or a tag that was moved. The change shows up in `stela.lock`.

## lock

```
stela lock [--check]
```

Writes `stela.lock` without rendering anything. With `--check`, writes nothing and exits with 1, naming every difference, when the lock is out of date.

## check

```
stela check [files...] [--changed [REF]] [--hook]
```

Runs the checks that apply to the files, and prints each result: passed, failed with findings, or skipped (the tool is not installed, or `[checks.allow]` does not list it). Tools are looked up in the absolute directories on `PATH`, never in the current directory. A check from a package or an overlay runs with the arguments `[checks.allow]` gives for its tool, never with its own, and never runs a program found inside the workspace, such as one in `node_modules/.bin`. Exits with 1 when a check fails.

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

Shows how guidance changed since `REF` (default `HEAD`): every stela whose version, commit or content changed in `stela.lock`, and the diff of the generated agent files. `--format markdown` writes a pull request comment, and nothing when nothing changed; the GitHub Action posts it.

## validate

```
stela validate PATH [--source workspace|use|dependency|overlay]
```

Loads one `stela.toml` (or the directory that holds it) as the given kind of stela, default `dependency`, and reports its inscriptions or the first error. As a `dependency` or `overlay`, it exits with 1 when an inscription would not be delivered because its text contains hidden characters. Library authors run it before publishing.

## GitHub Action

The repository is also a GitHub Action that runs the resolver of the same version:

```yaml
- uses: tinas/stela@v0.1.0
  with:
    root: .                # the workspace root
    comment: true          # comment `stela diff` on pull requests; needs pull-requests: write
    check-changed: false   # run `stela check --changed` on pull requests; needs fetch-depth: 0
```

It fails when `stela.lock` or the generated agent files are stale.
