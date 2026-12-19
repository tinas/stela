# Stela documentation

Every coding agent asks for its own file: `.claude/`, `.cursor/rules`, `.github/instructions`, `AGENTS.md`. Stela asks the people who own the knowledge, your organization, your teams and the libraries you use, to write it once, next to their code. A resolver then delivers it to every agent of every repository that depends on them, at the version each one uses, in the files those agents already read.

```mermaid
flowchart LR
    O["Organization and team stelas<br/>git repositories, pinned"] --> S
    L["Library stelas<br/>inside their packages"] --> S
    C["Community guides<br/>for libraries that ship none yet"] --> S
    R["Your repository<br/>stela.toml"] --> S
    S["stela sync<br/>facts, selection, stela.lock"] --> F["AGENTS.md, CLAUDE.md,<br/>Claude, Copilot and Cursor rules,<br/>skill folders: what to read, and where"]
    F --> A["Every agent"]
```

## Start here

| If you want to… | Read |
|---|---|
| see it work, in five minutes | [Quickstart](quickstart.md) |
| know why it is built this way | [Philosophy](philosophy.md) |
| set it up for a team or a company | [Getting started](getting-started.md), then [adopting it in an organization](adopting.md) |
| ship guidance with your library | [Library authors](library-authors.md) |
| write guidance that agents follow | [Writing guidance](writing-guidance.md) |
| look up a key in `stela.toml` | [`stela.toml` reference](stela-toml.md) |
| know what can go wrong, and what stops it | [Security](security.md) |
| build a resolver or a tool | [SPEC.md](../SPEC.md), [conformance](../conformance/), [schema](../schema/) |

## Everything

**Guides.** [Quickstart](quickstart.md) · [Getting started](getting-started.md) · [Library authors](library-authors.md) · [Writing guidance](writing-guidance.md) · [Adopting it in an organization](adopting.md) · [Ecosystems](ecosystems.md)

**Reference.** [`stela.toml`](stela-toml.md) · [Commands](cli.md) · [The specification](../SPEC.md) · [JSON schemas](../schema/) · [Conformance suite](../conformance/) · [The worked example](../examples/README.md)

**Background.** [Philosophy](philosophy.md) · [Security](security.md) · [Questions](faq.md) · [Decisions](decisions.md) · [Roadmap](roadmap.md) · [Changelog](../CHANGELOG.md)

## Words you will meet

| Word | Meaning |
|---|---|
| **stela** | A folder with a `stela.toml` and the files it lists. An organization, a team, a library or a repository owns one. |
| **inscription** | One unit of guidance in a stela: `instructions` (Markdown), a `skill`, a `check` (a linter configuration) or an `eval`. |
| **source** | How a stela is reached: the **workspace** itself, or through a `from` in `[[use]]`: a repository or folder (**use**), or a package's own stela (**package**). A community guide for a package is an ordinary stela. Nothing else is read. |
| **precedence** | The order of declaration, as in CSS: `[[use]]` entries in order, the workspace's own inscriptions last. The later one wins a conflict. |
| **facts** | What selection runs on: installed dependencies, the file's path and imports, and the task. |
| **resolver** | A program that reads stelas and delivers them, such as the reference resolver `stela`. |
