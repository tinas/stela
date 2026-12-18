<script setup lang="ts">
import { computed, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { AcButton, AcSelect } from '@acme/ui-kit'
import { campaignKeys, fetchCampaignStatuses } from '@/api/campaigns'

const status = ref<string | null>(null)
const { data: statuses } = useQuery({ queryKey: campaignKeys.statuses(), queryFn: fetchCampaignStatuses })
const items = computed(() => (statuses.value ?? []).map(s => ({ value: s.id, label: s.name })))
</script>

<template>
  <div class="campaign-filters">
    <AcSelect v-model="status" :items="items" label="Status" />
    <AcButton variant="ghost" @click="status = null">Clear</AcButton>
  </div>
</template>
