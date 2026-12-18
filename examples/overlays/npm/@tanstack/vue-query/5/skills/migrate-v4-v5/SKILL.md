---
name: migrate-tanstack-query-v4-v5
description: Upgrade @tanstack/vue-query usage from v4 to v5.
---

# Migrate TanStack Query v4 → v5

1. Convert every `useQuery(key, fn, options)` call to `useQuery({ queryKey: key, queryFn: fn, ...options })`.
2. Rename `cacheTime` to `gcTime`, and `isLoading` checks on idle queries to `isPending`.
3. Replace `keepPreviousData: true` with `placeholderData: keepPreviousData`.
4. Run the type checker; v5 types catch the remaining positional calls.
