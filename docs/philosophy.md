# Philosophy

Every coding agent makes the same offer: *put your rules in my folder, and I will read them.* Claude Code reads `.claude/`, Cursor reads `.cursor/rules`, Copilot reads `.github/instructions`, and many read `AGENTS.md`. That offer is made to a repository, about that repository.

Nobody makes it to the people who own the rest of what an agent needs to know: the authors of the libraries it calls, the team whose conventions it follows, the organization whose rules it must keep. Stela makes that offer to them:

> **Write your guidance as a stela and keep it next to your code. Every repository that depends on you will deliver it to every agent, at the version it uses, without running anything of yours.**

The seven ideas below are how that promise is kept. When a design question comes up, these are what we check it against; [decisions.md](decisions.md) has the reasoning behind each choice.

## 1. One owner, one source

Knowledge lives with whoever owns the subject. The library knows the library, the team knows the team, and the repository knows the repository. Each publishes its guidance once, next to its own code, and everyone else depends on it instead of copying it. A copy is the first step towards stale guidance.

## 2. Facts, not guesses

Guidance is selected by what is true in the workspace: the installed dependencies, the file being edited and what it imports, and the task at hand. Facts come from records that tools already keep, such as installed packages, lock files and SBOMs, never from guessing what a build file means. Agent file formats keep changing; these facts do not, and they are the same in TypeScript, Java, SQL and C++.

## 3. Files in, files out

Stela reads files and writes files, and nothing else. Content stays in the format it is written in, Markdown, Agent Skills or a linter's configuration, and its owner adds one `stela.toml` that lists it. Stela writes into the files agents already read. There is no server for agents to call, no plugin per agent, no adapter that reads another tool's format, and nothing that runs between an agent and its files. A check runs your linter as itself. When `stela sync` has finished, Stela is out of the way; delete it, and the files it wrote still work.

## 4. Prove it

Guidance that cannot show that it leads an agent to correct code is a guess. Evals ship with the guidance and run in its owner's CI, so stale guidance is caught by a failing test instead of by a reviewer, or by nobody. Keeping guidance current stops being a matter of discipline and becomes a matter of measurement.

## 5. Secure from the first version

A stela is text and configuration, never code, and that text reaches an agent acting with the developer's permissions. Package managers spent years taking unsafe defaults back, such as install scripts that ran for every dependency. Stela starts where they ended up:

- nothing is read unless the workspace declares it, and a package's guidance only if the workspace names the package;
- only the workspace's own `stela.toml` names a command: any other stela supplies a check's configuration, never its command line or its program;
- nothing a stela ships is ever executed by a resolver;
- text a reviewer cannot see, such as invisible Unicode, is never delivered from outside the workspace;
- every change shows up in the lock file, and so in review.

On top of the defaults, each workspace adds what it needs: signed repositories, labelers it trusts, a frozen lock in CI. The workspace decides whom to believe, and its own rules always win. [security.md](security.md) walks through the threats one by one.

## 6. The workspace decides

Guidance arrives from many owners, but one place decides what reaches the agents: the repository they work in. Its `stela.toml` declares every source it reads, in order, as a web page links its stylesheets: nothing is read unless it is declared, the later source wins a conflict, and the repository's own guidance comes last. Where a file sits never decides what it means. The same file names every package it trusts and every command it lets run, so a reviewer can see all of it in one place. Nothing is followed transitively, and a dependency can never install a hook, lock a rule or override any guidance.

## 7. Small and open

Adopting Stela must stay cheap for everyone it asks something of. A `stela.toml` is three tables: who you are, what you know, and whose guidance you read; everything else has a default. A library writes two of them, and an organization's thirtieth service has the same file as its first. A resolver implements one part of the specification and proves it with the conformance suite, in any language. An agent does nothing. One tool's features stay out of the specification. We build in the open: the specification, the reference resolver, the conformance tests and every decision, with its reasons, are public.

## What Stela will not become

Saying no keeps a protocol small. These are settled, and each one has its reasons in [decisions.md](decisions.md):

| Stela will not be | Because |
|---|---|
| A server, an MCP tool or an agent plugin | Agents already read files. A second channel is a second thing to secure and keep consistent (D6, D13). |
| An adapter for other formats | The owner of a format decides what it means. A package that ships skills or docs lists them in a `stela.toml` (D21). |
| A package manager | Stela reads what your package manager installed. It never installs, builds or resolves packages (D16). |
| A runtime for code from packages | Hooks come only from the workspace, and checks run only tools the workspace allows (D7, D22). |
| A central registry or approval board | Stelas live with their owners; anyone can label them, and each workspace picks whom to believe (D8, D24). |
| A memory store, or a protocol between agents | Stela answers one question: what should an agent know before it touches this file? |
