# Ship guidance with your library

You released `@acme/ui-kit` 2.0 and renamed `AcSelect`'s `options` prop to `items`. The models your users' agents run on learned 1.x, so they keep writing `:options`, and every one of your users has to discover the fix and copy it into their own `AGENTS.md`, `CLAUDE.md` and rule files. You cannot edit those files. You can ship the fix with your package.

With a `stela.toml` in your package:

- **Each user gets the guide for the version they installed.** Users still on 1.x get the 1.x guide; users on 2.0 get the 2.0 one. Nobody gets advice for a version they do not have.
- **It reaches every agent**, in the files each agent already reads, and only where it applies: Vue files, or files that import your library.
- **It changes in review.** When a user upgrades, their dependency update's pull request shows that your guidance changed, next to the version bump.
- **You can prove it works.** An eval in your own CI runs a real agent on a small task with your guide, and fails when the guide goes stale.
- **None of your code runs on their machines.** A stela is text and configuration. That is what makes it cheap for users to trust you.

It takes three steps. The `@acme/ui-kit` package in [examples/](../examples/ui-app/node_modules/@acme/ui-kit/) is the finished result.

## 1. Write the guide and a `stela.toml`

Put the guide next to your code, for example in `agents/index.md`. Start it with the version it describes, say what to do, and name the wrong form that models were trained on ([writing guidance](writing-guidance.md#5-write-for-an-agent)):

```markdown
# @acme/ui-kit 2.0

- Pass choices to `AcSelect`, `AcRadioGroup` and `AcTabs` with `:items`, an array of `{ value, label }`. The `options` prop was removed in 2.0.
```

Then list it in a `stela.toml` at the package root ([every key](stela-toml.md)). Its `id` is your package's own [purl](https://github.com/package-url/purl-spec):

```toml
[stela]
spec = "0.1"
id = "pkg:npm/@acme/ui-kit"

[[inscription]]
id = "index"
kind = "instructions"
path = "agents/index.md"
summary = "Ac* component index and prop conventions"
load = "always"
when.langs = ["vue"]          # or when.imported = true: only files that import the library
```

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

[Ecosystems](ecosystems.md) has the details for each. Validate before you publish:

<!-- doctest: cwd=examples/ui-app/node_modules/@acme/ui-kit -->
```console
$ stela validate .
ok  pkg:npm/@acme/ui-kit  3 inscription(s): check, eval, instructions
```

`stela validate` also fails on text that a resolver would refuse to deliver, such as invisible Unicode characters.

## 3. Prove it with an eval

An eval is a small task, a starting fixture and assertions about the result ([writing guidance](writing-guidance.md#7-prove-it-with-an-eval)). Run it in your CI with the agent your users use, for example `--agent "claude -p --permission-mode acceptEdits {prompt}"`. Here, with the example's stand-in agent:

<!-- doctest: cwd=examples/ui-app/node_modules/@acme/ui-kit -->
```console
$ stela eval --agent "python3 $PWD/../../../../agents/naive-agent.py"
PASS  pkg:npm/@acme/ui-kit#select-filter  (covers index)
      ✓ src/Filters.vue contains 'AcSelect'
      ✓ src/Filters.vue matches /:items=/
      ✓ src/Filters.vue does not match /:options=/
```

If the guide still said `:options`, this would fail before the release does.

## Tell your users

Your users read your guidance only if they trust your package: by default, Stela reads no package's stela. Tell them in your README, for example:

```markdown
### For coding agents

This package ships guidance for coding agents as a [stela](https://github.com/tinas/stela),
versioned with the package. To give it to your agents, trust it in your `stela.toml` and run `stela sync`:

    [trust]
    packages = ["pkg:npm/@acme/ui-kit"]
```

You can also show it with a badge: [![agent guidance: stela](https://img.shields.io/badge/agent_guidance-stela-4b5563)](https://github.com/tinas/stela)

```markdown
[![agent guidance: stela](https://img.shields.io/badge/agent_guidance-stela-4b5563)](https://github.com/tinas/stela)
```

## What a package's stela can and cannot do

Users trust you with text that reaches an agent acting with their permissions, so the protocol keeps that text to what it says it is ([security](security.md)):

- A **check** in your stela supplies a linter configuration, such as a Semgrep rule. Each user decides whether the tool runs, and with which arguments, in their own `[checks.allow]`.
- Your **evals** run in your CI, never on a user's machine unless they ask for them by name.
- You cannot **lock** your guidance or **override** theirs: their own rules always win.
- Text with **hidden characters** is not delivered. Instructions to disable checks, run scripts or fetch URLs are a red flag too: a labeler your users follow can mark a stela that has them `suspicious`, which excludes it.

## Not your library?

If a library you depend on ships nothing yet, write an [overlay](writing-guidance.md#writing-an-overlay) for it, and offer it upstream as the library's own `stela.toml`. A good overlay is the easiest first pull request.
