# Architecture

- HTTP handlers live in `src/api/`, business rules in `src/domain/`. Handlers never query the database.
- Run `npm test` before you call a change done.
