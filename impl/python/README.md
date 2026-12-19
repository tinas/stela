# stelaproto

The reference resolver for [Stela](https://github.com/tinas/stela): guidance for coding agents, managed like dependencies. It reads `stela.toml` files, picks the guidance that applies to each file, pins it in `stela.lock`, and writes it into the files Claude Code, Copilot, Cursor and Codex already read. Python 3.11 or newer and git; no other dependencies, and nothing from your stack.

```bash
pipx install "git+https://github.com/tinas/stela@v0.2.0-alpha.1#subdirectory=impl/python"   # a pre-release; not on PyPI yet
```

```bash
stela sync                              # resolve; write the agent files and stela.lock
stela install                           # rebuild .stela/ from stela.lock; change no committed file
stela resolve src/app.vue --task test   # what applies to a file, and why
stela update                            # read each repository at the commit its tag names now
stela check src/app.vue                 # run the checks that apply
stela diff origin/main                  # how guidance changed, for review
```

Start with the [quickstart](https://github.com/tinas/stela/blob/main/docs/quickstart.md). The [documentation](https://github.com/tinas/stela/blob/main/docs/README.md) covers the rest, and [SPEC.md](https://github.com/tinas/stela/blob/main/SPEC.md) is the protocol. From a checkout of the repository, `bin/stela` runs the resolver without installing it.
