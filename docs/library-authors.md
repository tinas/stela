# Ship guidance with your library

You released `@acme/ui-kit` 2.0 and renamed `AcSelect`'s `options` prop to `items`. The models your users' agents run on learned 1.x, so they keep writing `:options`, and every one of your users has to discover the fix and copy it into their own `AGENTS.md`, `CLAUDE.md` and rule files. You cannot edit those files. You can ship the fix with your package.

With a `stela.toml` in your package:

- **Each user gets the guide for the version they installed.** Users still on 1.x get the 1.x guide; users on 2.0 get the 2.0 one. Nobody gets advice for a version they do not have.
- **It reaches every agent**, in the files each agent already reads, and only where it applies: Vue files, or files that import your library.
- **It changes in review.** When a user upgrades, their dependency update's pull request shows that your guidance changed, next to the version bump.
- **You can prove it works.** An eval in your own CI runs a real agent on a small task with your guide, and fails when the guide goes stale.
- **None of your code runs on their machines.** A stela is text and configuration. That is what makes it cheap for users to trust you.

It takes three steps. The `@acme/ui-kit` package in [examples/](../examples/dashboards/campaign-dashboard/node_modules/@acme/ui-kit/) is the finished result.

## 1. Write the guide and a `stela.toml`

Put the guide next to your code, for example in `agents/index.md`. Start it with the version it describes, say what to do, and name the wrong form that models were trained on ([writing guidance](writing-guidance.md#5-write-for-an-agent)):

```markdown
# @acme/ui-kit 2.0

- Pass choices to `AcSelect`, `AcRadioGroup` and `AcTabs` with `:items`, an array of `{ value, label }`. The `options` prop was removed in 2.0.
```

Then list it in a `stela.toml` at the package root ([every key](stela-toml.md)). Its `id` is your package's own [purl](https://github.com/package-url/purl-spec):

```toml
[stela]
spec = "0.2"
id = "pkg:npm/@acme/ui-kit"

[[guide]]
path = "agents/index.md"      # its id is "index", from the file name
description = "Ac* component index and prop conventions"
when.paths = ["**/*.vue"]     # or when.imports = ["pkg:npm/@acme/ui-kit"]: only files that import it
```

That is a complete `stela.toml`. There is no version key: every repository that reads your package gets the guide of the version it installed, in every agent, but only for its Vue files.

Content you already ship, such as an Agent Skills folder or bundled docs, stays where it is: list it with its current `path`.

## 2. Publish it inside the package

| Ecosystem | Where `stela.toml` goes | Make sure the package includes it |
|---|---|---|
| npm | the package root | `"files": ["dist", "stela.toml", "agents"]` in `package.json` |
| Maven, Gradle | `src/main/resources/META-INF/stela/` | it lands in the jar under `META-INF/stela/` |
| PyPI | inside your import package, such as `acme_billing/stela.toml` | package data in setuptools, `include` in Hatch |
| Cargo | the crate root | `include` in `Cargo.toml`, if you use it |
| Go | the module root | the module zip includes it |
| Dart, Flutter | the package root | `dart pub publish` includes it |

[Ecosystems](ecosystems.md) has the details for each. Validate before you publish. The finished example also has the eval from step 3 and a check (below), so it lists three guides:

<!-- doctest: cwd=examples/dashboards/campaign-dashboard/node_modules/@acme/ui-kit -->
```console
$ stela validate .
ok  pkg:npm/@acme/ui-kit  3 guide(s): check, eval, instructions
```

`stela validate` also fails on text that a resolver would refuse to deliver, such as invisible Unicode characters.

## 3. Prove it with an eval

An eval is a small task, a starting fixture and assertions about the files the agent leaves behind ([writing guidance](writing-guidance.md#7-prove-it-with-an-eval)). Write it next to the guide, in `agents/evals/select-filter.toml`, with the starting files in `agents/evals/fixture/`:

```toml
[eval]
task = "feature"
fixture = "fixture"           # copied as the agent's starting workspace
prompt = """
In src/Filters.vue, add a status filter using AcSelect from @acme/ui-kit with the choices Active, Paused and Archived.
"""

[[assert]]
path = "src/Filters.vue"
contains = "AcSelect"

[[assert]]
path = "src/Filters.vue"
regex = ':items='

[[assert]]
path = "src/Filters.vue"
not-regex = ':options='
```

List it in `stela.toml`, and say which guide it tests:

```toml
[[guide]]
kind = "eval"
path = "agents/evals/select-filter.toml"
covers = ["index"]            # the eval's agent gets this guide, and a failure names it
```

Run it in your CI with the agent your users use:

<!-- doctest: skip: needs a real agent; this repository's CI runs the same eval with a stand-in that needs no API key -->
```console
$ stela eval --agent "claude -p --permission-mode acceptEdits {prompt}"
PASS  pkg:npm/@acme/ui-kit#select-filter  (covers index)
      ✓ src/Filters.vue contains 'AcSelect'
      ✓ src/Filters.vue matches /:items=/
      ✓ src/Filters.vue does not match /:options=/
```

If the guide still said `:options`, this would fail before the release does.

## Tell your users

Your users read your guidance only if they name your package in a `[[use]]` entry: by default, Stela reads no package's stela. Tell them in your README, for example:

```markdown
### For coding agents

This package ships guidance for coding agents as a [stela](https://github.com/tinas/stela),
versioned with the package. To give it to your agents, add it to your `stela.toml` and run `stela sync`:

    [[use]]
    from = "pkg:npm/@acme/ui-kit"
```

You can also show it with a badge: [![agent guidance: stela](https://img.shields.io/badge/agent_guidance-stela-4b5563)](https://github.com/tinas/stela)

```markdown
[![agent guidance: stela](https://img.shields.io/badge/agent_guidance-stela-4b5563)](https://github.com/tinas/stela)
```

## What a package's stela can and cannot do

Users trust you with text that reaches an agent acting with their permissions, so the protocol keeps that text to what it says it is ([security](security.md)):

- A **check** in your stela supplies a linter configuration, such as a Semgrep rule. Only a user's own `stela.toml` names a command: each user decides whether the tool runs, and with which arguments, in `checks` on the `[[use]]` entry that names your package. The `args` you write are what your own repository runs; a user's resolver does not run them, and shows them to the user as a suggestion to read and copy:

  ```toml
  [[guide]]
  kind = "check"
  path = "agents/checks/select-items.yml"
  description = "AcSelect takes :items, not :options"
  tool = "semgrep"
  args = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]   # for your own CI
  when.paths = ["**/*.vue"]
  ```
- Your **evals** run in your CI, never on a user's machine unless they ask for them by name.
- Your **own repository's agents** can read your organization's guidance too: add `[[use]]` entries to the same `stela.toml`. They apply only in your repository. A user's resolver ignores them, as npm ignores a dependency's `devDependencies`, so your users never inherit your sources.
- You cannot **lock** or **override** anything: a package's stela only adds guidance. Users who list their own organization's and team's sources after yours see those win a conflict, and their repository's own rules always come last.
- Text with **hidden characters** is not delivered. Instructions to disable checks, run scripts or fetch URLs are a red flag too: a labeler your users follow can mark a stela that has them `suspicious`, which excludes it.

## Not your library?

If a library you depend on ships nothing yet, write a [guide](writing-guidance.md#writing-a-guide-for-a-package-that-ships-none) for it, and offer it upstream as the library's own `stela.toml`. A good guide is the easiest first pull request.
