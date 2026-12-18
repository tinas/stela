# Adopting Stela in an organization

This guide describes how an organization moves from hand-maintained agent files to Stela. It assumes several teams that use different languages and keep agent guidance in different ways. Each step is useful on its own, so you can stop after any of them.

## 1. Sort what you already have

Collect the guidance you already have: `AGENTS.md`, `CLAUDE.md`, `.cursor/rules`, `.github/instructions`, wiki pages, and memory vaults. Sort every piece into one of four groups. The group decides where the piece should live.

| What the guidance is about | Where it belongs | Source kind |
|---|---|---|
| How to use an external library | The library's own stela, or an overlay until it ships one | `dependency` / `overlay` |
| How to use one of your internal libraries | Inside that library's package, versioned with it | `dependency` |
| Principles and policy for the whole organization or one team | An organization or team stela repository | `use` |
| This repository's architecture and local conventions | The repository's own `stela.toml` | `workspace` |

Usually only the last group truly belongs to the repository it sits in today. Notes like "how we use library X" stay in the repository as a *local delta* on top of the library's own guidance.

## 2. Create the organization stela

Create a repository with a `stela.toml` at its root. Put principles and policy in it, and tag releases. Every repository then adds:

```toml
[[use]]
git = "https://github.com/your-org/org-stela"
rev = "v1.0.0"
```

Rules that no repository may override get `locked = true`. Rules that must always hold are written as checks, not prose.

## 3. Move internal library guidance into the libraries

For each internal library, add a `stela.toml` and its content files, and include them in the published package. In npm, add them to `files`. For a jar, put them under `META-INF/stela/`. From then on, every consumer gets the guidance that matches the version it installed, and a breaking change updates the code and the guidance in the same pull request.

## 4. Add team stelae

A backend, data or QA team publishes its conventions the same way as the organization does. Repositories list team stelae after the organization stela in `[[use]]`, so team guidance takes precedence.

## 5. Wire it into the workflow

- Commit `stela.toml`, `stela.lock` and the generated agent files. Leave `.stela/` out of git, like `node_modules`.
- Run `stela sync` wherever dependencies get installed: a postinstall script, a Claude Code session hook, a cloud agent's setup step.
- Run `stela sync --frozen` in CI, so guidance changes cannot slip in unreviewed.
- Run `stela check` on changed files, next to the existing linters.

## 6. Give evals an owner

A QA team is a natural owner for evals: small tasks with assertions that show whether an agent does the right thing when given the guidance. Run them nightly with the agents your teams use. A failing eval means some guidance is stale, and its owner gets the issue.

## 7. Measure before you mandate

Choose about twenty real tasks and run them with and without Stela. Compare eval pass rates and review findings. A standard is easier to adopt when it comes with numbers.

## 8. Give back

Contribute generic overlay guidance for open-source libraries to the public overlay collection. Open pull requests that add a stela to the libraries you depend on. A good overlay is usually the easiest starting point for that pull request.

## Memory systems and Stela

Some teams keep an agent memory, such as a vault of notes that agents read and update. This works well with Stela. The memory is where knowledge is learned quickly and locally. Stela is where knowledge is published, versioned and tested. When a note proves generally useful, promote it: open a pull request that turns it into an inscription in the stela of whoever owns the subject, and add an eval.
