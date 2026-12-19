# Conformance

`cases.toml` defines the results every Stela 0.2 resolver must produce, in TOML, so that a resolver written in any language can run it. The workspaces are the examples in `examples/` and the small ones in `workspaces/`, each built for one rule.

A resolver conforms to 0.2 when, for every case:

1. **`[[case]]` with a `path` or `task`**: it reports exactly the `active` refs, in that order, and reports every ref in `excluded` as excluded. The reasons are not normative.
2. **`[[case]]` with `expect`**: its static projection of each listed ref is as stated: `global`, `scoped` with exactly those globs (joined by `,`, in the order the inscription lists them), `conditional`, or `excluded`.
3. **`[[invalid]]`**: written to `stela.toml` in an empty directory, next to the listed `files`, and loaded as a stela of `source` (`workspace`, `use` or `package`), the manifest is rejected.
4. **`[[error]]`**: resolving the workspace reports an error, whether while loading it or while resolving it.

The reference resolver runs these cases in `impl/python/tests/test_stela.py`:

```bash
python3 -m unittest discover -s impl/python/tests
```

When you change the specification in a way that changes results, change `cases.toml` in the same pull request.
