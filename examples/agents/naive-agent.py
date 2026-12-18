#!/usr/bin/env python3
"""A stand-in for a real coding agent, used to demonstrate `stela eval` without an API key.

It behaves like a model trained on older code: it writes `AcSelect` with `:options`, the 1.x API.
If the AGENTS.md in its workspace says to use `:items`, it follows that instead.

To run evals with a real agent, pass its command instead, for example:
    stela eval --agent "claude -p --permission-mode acceptEdits {prompt}"
"""
from pathlib import Path

context = Path("AGENTS.md").read_text(encoding="utf-8") if Path("AGENTS.md").exists() else ""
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
