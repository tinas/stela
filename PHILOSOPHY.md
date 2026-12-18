# Philosophy

Stela treats agent guidance like a dependency. Everything else in this repository follows from six ideas. When a design question comes up, these are what we check it against. The detailed reasoning behind each design choice is in [DECISIONS.md](DECISIONS.md).

## 1. One owner, one source

Knowledge lives with whoever owns the subject. The library knows the library, the team knows the team, and the repository knows the repository. Each publishes its guidance once, next to its own code, and everyone else depends on it instead of copying it. A copy is the first step towards stale guidance.

## 2. Facts, not formats

Guidance is selected by what is true in the workspace: the installed dependencies, the file being edited, its language, its imports, and the task at hand. File formats for agents keep changing (rules, skills, memories, whatever comes next), but these facts do not. Building on facts is also what makes Stela work the same in Java, SQL, C++ and TypeScript.

## 3. Wrap, don't replace

People already write Markdown, Agent Skills and linter rules, and agents already read `AGENTS.md`, `CLAUDE.md` and their own rule files. Stela describes what exists and writes into what agents already read. Nobody has to rewrite their guidance, and no agent vendor has to adopt anything for it to work.

## 4. Prove it

Guidance that cannot show that it leads an agent to correct code is a guess. Evals ship with the guidance and run in CI, so stale guidance is caught by a failing test instead of by a reviewer, or by nobody. Keeping guidance current stops being a matter of discipline and becomes a matter of measurement.

## 5. Safe by default

A dependency's text can be wrong, but its code must never run because of Stela. Checks call tools the workspace allows and only pass them configuration. Precedence is explicit, overrides are named, and organization policy can be locked. Every change to guidance shows up in the lock file, and so in code review.

## 6. Small and open

The specification should be small enough to implement in an afternoon, in any language. Successful standards such as EditorConfig and Standard Schema spread because adopting them was cheap. We build in the open from the first day: the spec, the reference resolver, the conformance tests and every decision, with its reasons, are public.
