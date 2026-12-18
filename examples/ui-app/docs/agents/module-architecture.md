# Module architecture

Each feature lives in `src/modules/<feature>/` with `components/`, `composables/` and `api/`. A module imports another module only through that module's `index.ts`.
