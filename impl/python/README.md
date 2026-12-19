# stelaproto

Reference resolver for the [Stela protocol](https://github.com/tinas/stela). Python 3.11+, standard library only.

```bash
pipx install "git+https://github.com/tinas/stela@v0.1.0#subdirectory=impl/python"   # not on PyPI yet
stela resolve src/app.vue --task test   # what applies to a file, and why
stela sync                              # resolve; write .stela/, the agent files and stela.lock
stela install                           # rebuild .stela/ from stela.lock; change no committed file
stela check src/app.vue                 # run the active checks
stela diff origin/main                  # how guidance changed, for review
```

From a checkout without installing, use `bin/stela` at the repository root.
