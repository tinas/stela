# ui-app

Notes for coding agents. Collected from the wiki and from other repositories; some of it may be out of date.

## How we work

- Run the tests before you say a change is done.
- Never commit credentials. We use the secret store.

## Components (copied from the ui-kit README)

- Pass choices to `AcSelect` with `:options`, an array of `{ value, label }`.
- Use `AcTable` for tables instead of a hand-written `<table>`.

## Data fetching

- TanStack Query 5: use the object syntax, `useQuery({ queryKey, queryFn })`.
- Query keys come from `src/api/keys.ts`; never write a key array inline.

## AG Grid

- Import modules and types only from `ag-grid-enterprise`, never from `ag-grid-community`.

## Structure

- Each feature lives in `src/modules/<feature>/`; modules import each other only through `index.ts`.

## End-to-end tests

- Use `getByRole` and `getByLabel`, never CSS selectors. Never wait a fixed time.
