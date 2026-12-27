<script setup>
import { computed, reactive, watch } from 'vue'
import { rupiah, useApi } from '../api'

const filters = reactive({ search: '', client: '', month: '', sort: 'report_date', order: 'desc', page: 1 })
const { data, error, loading } = useApi('/api/jobs', () => ({ ...filters }))
const options = useApi('/api/dashboard', () => ({})).data
const pages = computed(() => Math.max(1, Math.ceil((data.value?.total || 0) / 25)))

watch(() => [filters.search, filters.client, filters.month], () => (filters.page = 1))

function sortBy(key) {
  filters.order = filters.sort === key && filters.order === 'asc' ? 'desc' : 'asc'
  filters.sort = key
  filters.page = 1
}
const arrow = (key) => (filters.sort === key ? (filters.order === 'asc' ? ' ↑' : ' ↓') : '')
const done = (job) => Object.values(job.documents).filter((v) => v === true).length
</script>

<template>
  <p v-if="error" class="card mb-4 border-red-300 text-red-700" role="alert">{{ error }}</p>
  <div class="mb-3 flex flex-wrap gap-2">
    <input v-model="filters.search" class="control min-w-0 flex-1" placeholder="Search job, client, order or report no." aria-label="Search" />
    <select v-model="filters.client" class="control max-w-full" aria-label="Client">
      <option value="">All clients</option>
      <option v-for="c in options?.client_options" :key="c">{{ c }}</option>
    </select>
    <select v-model="filters.month" class="control" aria-label="Report month">
      <option value="">All months</option>
      <option v-for="m in options?.monthly" :key="m.month">{{ m.month }}</option>
    </select>
  </div>
  <div v-if="data" class="card">
    <div class="overflow-x-auto" :class="{ 'opacity-50': loading }">
      <table>
        <thead>
          <tr>
            <th><button @click="sortBy('job')">Job{{ arrow('job') }}</button></th>
            <th><button @click="sortBy('client')">Client{{ arrow('client') }}</button></th>
            <th>Order / report no.</th>
            <th><button @click="sortBy('report_date')">Report date{{ arrow('report_date') }}</button></th>
            <th><button @click="sortBy('value')">Value{{ arrow('value') }}</button></th>
            <th>Docs done</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(j, n) in data.items" :key="n">
            <td class="min-w-64">{{ j.job }}</td>
            <td>{{ j.client }}</td>
            <td class="text-slate-500">{{ j.order_no || '—' }}<br />{{ j.report_no }}</td>
            <td class="whitespace-nowrap">{{ j.report_date || '—' }}</td>
            <td class="whitespace-nowrap">{{ rupiah(j.value) }}</td>
            <td>{{ done(j) }}/{{ Object.keys(j.documents).length }}</td>
          </tr>
          <tr v-if="!data.items.length"><td colspan="6">No jobs match these filters.</td></tr>
        </tbody>
      </table>
    </div>
    <div class="mt-3 flex items-center justify-between gap-2 text-sm">
      <span>{{ data.total }} jobs · page {{ filters.page }} of {{ pages }}</span>
      <span class="flex gap-2">
        <button class="control" :disabled="filters.page <= 1" @click="filters.page--">Previous</button>
        <button class="control" :disabled="filters.page >= pages" @click="filters.page++">Next</button>
      </span>
    </div>
  </div>
  <p v-else-if="loading" class="text-sm text-slate-500">Loading…</p>
</template>
