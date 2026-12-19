# Community guides

Guides for open-source packages that ship no stela of their own yet. This is an ordinary stela: each inscription says which package it is about, and for which versions, with `when.imports` or `when.deps` and `versions`. Repositories read it with one `[[use]]` entry: `from = "../../shared/community-guides"` here, `from = "pkg:github/acme/community-guides@v1.0.0"` in real life. When a package starts shipping its own stela, narrow the guide's `versions`, or drop it: nothing is replaced behind your back.
