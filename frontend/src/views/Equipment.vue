<script setup>
import { computed, ref } from 'vue'
import { me, refreshTick, useApi } from '../api'
import EquipmentForm from '../components/EquipmentForm.vue'

const tab = ref('calibration')
const search = ref('')
const levelFilter = ref('')
const form = ref(null) // { kind, prefill }
const notice = ref('')
const { data, error, loading } = useApi('/api/equipment', () => ({}))

const canEdit = computed(() => ['editor', 'admin'].includes(me.value?.role))
const LEVELS = {
  bad: { icon: '✕', text: 'text-red-800', bg: 'bg-red-50 border-red-200', label: 'Expired' },
  warn: { icon: '!', text: 'text-amber-800', bg: 'bg-amber-50 border-amber-200', label: 'Due soon' },
  ok: { icon: '✓', text: 'text-green-800', bg: 'bg-green-50 border-green-200', label: 'OK' },
  unknown: { icon: '?', text: 'text-slate-700', bg: 'bg-slate-100 border-slate-200', label: 'Incomplete' },
}
const section = computed(() => data.value?.[tab.value])
const rows = computed(() => {
  const q = search.value.trim().toLowerCase()
  return (section.value?.items || []).filter((i) =>
    (!levelFilter.value || i.level === levelFilter.value) &&
    (!q || [i.name, i.device, i.kind, i.owner, i.sk_number].join(' ').toLowerCase().includes(q)))
})
const fmt = (iso) => (iso ? new Date(iso + 'T00:00:00').toLocaleDateString('id-ID', { day: '2-digit', month: 'short', year: 'numeric' }) : '—')
const days = (n) => (n == null ? '—' : n < 0 ? `${-n} days overdue` : `${n} days`)

function open(kind, item) {
  const prefill = !item ? undefined : kind === 'calibration'
    ? { name: item.name, owner: item.owner, months: item.months || 12 }
    : { kind: item.kind, device: item.device, owner: item.owner }
  form.value = { kind, prefill }
}
function saved(row) {
  form.value = null
  notice.value = `Saved to row ${row}.`
  refreshTick.value++
}
</script>

<template>
  <p v-if="error" class="card mb-4 !border-red-200 !bg-red-50 text-sm text-red-800" role="alert">{{ error }}</p>
  <p v-if="notice" class="card mb-4 !border-green-200 !bg-green-50 text-sm text-green-800" role="status">{{ notice }}</p>

  <div class="mb-4 flex flex-wrap items-center gap-2">
    <div class="flex rounded-lg border border-slate-300 bg-white p-0.5" role="tablist">
      <button v-for="[key, label] in [['calibration', 'Calibration'], ['tera', 'Tera Ditmet']]" :key="key"
        role="tab" :aria-selected="tab === key" class="rounded-md px-3 py-1.5 text-sm"
        :class="tab === key ? 'bg-slate-900 text-white' : 'text-slate-600'" @click="tab = key; levelFilter = ''; notice = ''">{{ label }}</button>
    </div>
    <button v-if="canEdit" class="ml-auto rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white" @click="open(tab)">+ Add {{ tab === 'calibration' ? 'calibration' : 'Tera' }}</button>
  </div>

  <p v-if="section?.tab_missing" class="card text-sm text-slate-600">
    The tab for this data does not exist in the equipment spreadsheet yet.
    <span v-if="canEdit">It is created automatically when you add the first record.</span>
  </p>

  <template v-else-if="section">
    <div class="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
      <button v-for="(meta, key) in LEVELS" :key="key" class="card border text-left" :class="[meta.bg, levelFilter === key ? 'ring-2 ring-slate-900' : '']"
        :aria-pressed="levelFilter === key" @click="levelFilter = levelFilter === key ? '' : key">
        <span class="text-sm" :class="meta.text"><span aria-hidden="true" class="mr-1 font-bold">{{ meta.icon }}</span>{{ meta.label }}</span>
        <span class="block text-2xl font-semibold">{{ section.summary[key] }}</span>
      </button>
    </div>

    <div class="mb-3 flex flex-wrap gap-2">
      <input v-model="search" type="search" placeholder="Search name, owner, SK…" class="control w-full md:w-72" aria-label="Search" />
      <button v-if="levelFilter" class="control" @click="levelFilter = ''">Clear filter</button>
    </div>

    <div class="card overflow-x-auto !p-0">
      <table>
        <thead>
          <tr v-if="tab === 'calibration'"><th>Instrument</th><th>Owner</th><th>Last calibration</th><th>Due</th><th>Remaining</th><th>Status</th><th v-if="canEdit" /></tr>
          <tr v-else><th>Device</th><th>Type</th><th>Last Tera</th><th>Valid until</th><th>Remaining</th><th>Status</th><th>SK</th><th v-if="canEdit" /></tr>
        </thead>
        <tbody>
          <tr v-for="i in rows" :key="(i.name || i.kind + i.device)">
            <template v-if="tab === 'calibration'">
              <td class="font-medium">{{ i.name }}</td><td>{{ i.owner || '—' }}</td><td>{{ fmt(i.last_date) }}</td><td>{{ fmt(i.due_date) }}</td>
            </template>
            <template v-else>
              <td class="font-medium">{{ i.device }}</td><td>{{ i.kind || '—' }}</td><td>{{ fmt(i.tera_date) }}</td><td>{{ fmt(i.due_date) }}</td>
            </template>
            <td>{{ days(i.days_left) }}</td>
            <td><span class="whitespace-nowrap rounded-full border px-2 py-0.5 text-xs" :class="[LEVELS[i.level].bg, LEVELS[i.level].text]"><span aria-hidden="true">{{ LEVELS[i.level].icon }}</span> {{ i.status }}</span></td>
            <td v-if="tab === 'tera'">{{ i.sk_number || '—' }}</td>
            <td v-if="canEdit"><button class="text-sm text-blue-700 underline" @click="open(tab, i)">Renew</button></td>
          </tr>
          <tr v-if="!rows.length"><td colspan="8" class="text-center text-slate-500">{{ loading ? 'Loading…' : 'No records.' }}</td></tr>
        </tbody>
      </table>
    </div>
    <p class="mt-2 text-xs text-slate-500">Status is calculated from the dates (window: {{ data.warn_days }} days, today {{ fmt(data.today) }}). Only the latest record per instrument is shown.</p>
  </template>

  <EquipmentForm v-if="form" :kind="form.kind" :prefill="form.prefill" @saved="saved" @close="form = null" />
</template>
