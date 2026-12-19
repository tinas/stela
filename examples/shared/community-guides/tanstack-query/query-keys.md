# TanStack Query (Vue) 5

- v5 accepts only the object form: `useQuery({ queryKey, queryFn })`. The positional forms from v4 were removed.
- Query keys are arrays, from general to specific: `['campaigns', campaignId, 'budget']`. Keep key construction in one factory per resource.
- After a mutation, invalidate the narrowest key that covers the changed data: `queryClient.invalidateQueries({ queryKey: ['campaigns', id] })`.
- `cacheTime` is now `gcTime`, and `isLoading` for an idle query is `isPending`.
