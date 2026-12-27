<script setup>
import { onMounted, ref } from 'vue'
import { rupiah } from '../api'

defineProps({ title: String, jobs: Array })
const emit = defineEmits(['close'])
const dialog = ref(null)
onMounted(() => dialog.value.showModal())
</script>

<template>
  <dialog ref="dialog" class="m-0 ml-auto h-dvh max-h-none w-full max-w-md overflow-y-auto p-4 shadow-xl backdrop:bg-slate-900/40"
    @close="emit('close')" @click.self="dialog.close()">
    <div class="sticky -top-4 -mx-4 -mt-4 flex items-start justify-between gap-3 border-b border-slate-200 bg-white p-4">
      <div>
        <h2 class="font-semibold">{{ title }}</h2>
        <p class="text-sm text-slate-500">{{ jobs.length }} jobs</p>
      </div>
      <button class="control" @click="dialog.close()">Close</button>
    </div>
    <ul>
      <li v-for="(j, n) in jobs" :key="n" class="border-b border-slate-100 py-3 text-sm">
        <p class="font-medium">{{ j.job }}</p>
        <p class="text-slate-500">{{ j.client }} · {{ rupiah(j.value) }}</p>
        <p class="text-xs text-slate-500">Order: {{ j.order_no || '—' }}<br />Report: {{ j.report_no || '—' }}</p>
      </li>
      <li v-if="!jobs.length" class="py-3 text-sm">No jobs.</li>
    </ul>
  </dialog>
</template>
