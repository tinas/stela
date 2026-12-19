# Database migrations

Migrations under `db/migration` are applied by Flyway and recorded with a checksum.

- Never edit a migration that has been merged. Add a new `V<next>__<description>.sql` file instead.
- One logical change per migration. Do not mix schema changes and data backfills.
- Every new column on a large table is nullable or has a default, so the migration does not lock the table.
