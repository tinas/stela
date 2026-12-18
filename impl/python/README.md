# stelaproto

Reference resolver for the [Stela protocol](https://github.com/tinas/stela). Python 3.11+, standard library only.

```bash
pipx install stelaproto      # not published yet; from a checkout: pip install ./impl/python
stela resolve src/app.vue --task test
stela sync
stela check src/app.vue
```

From a checkout without installing, use `bin/stela` at the repository root.
