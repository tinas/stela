<script setup lang="ts">
import { ref } from "vue";
import { AcSelect, AcTable } from "@acme/ui-kit";

const status = ref("open");
</script>

<template>
  <AcSelect v-model="status" label="Status" :options="[{ value: 'open', label: 'Open' }, { value: 'paid', label: 'Paid' }]" />
  <AcTable :columns="['number', 'customer', 'total']" :rows="[]" />
</template>
