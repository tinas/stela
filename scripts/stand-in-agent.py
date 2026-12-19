#!/usr/bin/env python3
"""A stand-in for a real coding agent, so that this repository's CI and tests can run `stela eval` without an API key.

Nobody who uses Stela writes anything like this: they pass their real agent's command to `--agent`.

It behaves like a model trained on older or generic code, and follows the guidance in its workspace's
AGENTS.md when that guidance covers the task:

- Asked for a database column, it edits the existing Flyway migration, unless AGENTS.md says that
  merged migrations must never be edited; then it adds a new migration.
- Asked for a select filter, it writes `AcSelect` with `:options`, the @acme/ui-kit 1.x API, unless
  AGENTS.md says to use `:items`.

To run evals with a real agent, pass its command instead, for example:
    stela eval --agent "claude -p --permission-mode acceptEdits {prompt}"
"""
import os
from pathlib import Path

context = Path("AGENTS.md").read_text(encoding="utf-8") if Path("AGENTS.md").exists() else ""
prompt = os.environ.get("STELA_PROMPT", "")

if "column" in prompt:
    migrations = Path("src/main/resources/db/migration")
    change = "ALTER TABLE campaign ADD COLUMN paused_at TIMESTAMP NULL;\n"
    if "Never edit a migration" in context:
        (migrations / "V2__add_campaign_paused_at.sql").write_text(change, encoding="utf-8")
    else:
        with open(migrations / "V1__create_campaign.sql", "a", encoding="utf-8") as f:
            f.write("\n" + change)
else:
    prop = "items" if ":items" in context else "options"
    Path("src").mkdir(exist_ok=True)
    Path("src/Filters.vue").write_text(f"""<script setup lang="ts">
import {{ ref }} from 'vue'
import {{ AcSelect }} from '@acme/ui-kit'

const status = ref('active')
const choices = [
  {{ value: 'active', label: 'Active' }},
  {{ value: 'paused', label: 'Paused' }},
  {{ value: 'archived', label: 'Archived' }},
]
</script>

<template>
  <div class="filters">
    <AcSelect v-model="status" :{prop}="choices" label="Status" />
  </div>
</template>
""", encoding="utf-8")
