<script setup>
import { computed, ref } from 'vue'
import { rupiah, useApi } from '../api'
import BarChart from '../components/BarChart.vue'
import Glossary from '../components/Glossary.vue'
import JobPanel from '../components/JobPanel.vue'

const client = ref('')
const panel = ref(null) // { title, jobs }
const { data, error, loading } = useApi('/api/dashboard', () => ({ client: client.value }))

const kpis = computed(() => {
  const k = data.value.kpis
  return [
    { label: 'Jobs', value: k.jobs.toLocaleString('id-ID') },
    { label: 'Known job value', value: rupiah(k.job_value),
      note: `Only ${k.jobs_with_value} of ${k.jobs} jobs (${k.value_coverage_pct}%) have a value` },
    { label: 'Invoice tracker items', value: k.invoice_items },
    { label: 'Invoice fees listed', value: rupiah(k.invoice_fee), note: 'Fee exclude, PLN and retail tabs' },
  ]
})
const monthLabels = computed(() => data.value.monthly.map((m) =>
  new Date(m.month + '-01').toLocaleDateString('en-GB', { month: 'short', year: '2-digit' })))
const topClients = computed(() => data.value.clients.slice(0, 8))
const documentSeries = computed(() => [
  { name: 'Done', color: '#2a78d6', data: data.value.documents.map((d) => d.done) },
  { name: 'Not done', color: '#eb6834', data: data.value.documents.map((d) => d.not_done) },
  { name: 'Blank', color: '#cbd5e1', data: data.value.documents.map((d) => d.unknown) },
])

const show = (title, keep) => (panel.value = { title, jobs: data.value.jobs.filter(keep) })
const byMonth = ({ index }) => {
  const { month } = data.value.monthly[index]
  show(`Jobs reported in ${monthLabels.value[index]}`, (j) => j.month === month)
}
const byClient = ({ index }) => {
  const name = topClients.value[index].client
  show(name, (j) => j.client === name)
}
const byDocument = ({ index, series }) => {
  const name = data.value.documents[index].document
  const state = [true, false, null][series]
  show(`${name}: ${documentSeries.value[series].name}`, (j) => j.documents[name] === state)
}
</script>

<template>
  <p v-if="error" class="card mb-4 border-red-300 text-red-700" role="alert">{{ error }}</p>
  <p v-if="loading" class="mb-2 text-sm text-slate-500">Loading…</p>
  <template v-if="data">
    <select v-model="client" class="control mb-4 max-w-full" aria-label="Filter by client">
      <option value="">All clients</option>
      <option v-for="c in data.client_options" :key="c">{{ c }}</option>
    </select>

    <section class="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <div v-for="k in kpis" :key="k.label" class="card">
        <p class="text-sm text-slate-500">{{ k.label }}</p>
        <p class="mt-1 break-words text-2xl font-semibold">{{ k.value }}</p>
        <p v-if="k.note" class="mt-1 text-xs text-slate-500">{{ k.note }}</p>
      </div>
    </section>

    <section class="grid gap-4 lg:grid-cols-2">
      <div class="card">
        <h2 class="font-medium">Jobs per month</h2>
        <p class="mb-2 text-xs text-slate-500">By report date.
          <button v-if="data.jobs_without_report_date" class="text-blue-700 underline"
            @click="show('Jobs without a report date', (j) => !j.month)">
            {{ data.jobs_without_report_date }} jobs without one (view list)</button></p>
        <BarChart @select="byMonth" :labels="monthLabels" :series="[{ name: 'Jobs', data: data.monthly.map((m) => m.jobs) }]" />
      </div>
      <div class="card">
        <h2 class="font-medium">Known value per month</h2>
        <p class="mb-2 text-xs text-slate-500">Low months may mean missing values, not less work</p>
        <BarChart @select="byMonth" money :labels="monthLabels" :series="[{ name: 'Value', data: data.monthly.map((m) => m.value) }]" />
      </div>
      <div class="card">
        <h2 class="mb-2 font-medium">Top clients by known value</h2>
        <BarChart @select="byClient" horizontal money :height="300" :labels="topClients.map((c) => c.client)"
          :series="[{ name: 'Value', data: topClients.map((c) => c.value) }]" />
      </div>
      <div class="card">
        <h2 class="mb-2 font-medium">Document progress (jobs)</h2>
        <BarChart @select="byDocument" horizontal :height="300" :labels="data.documents.map((d) => d.document)" :series="documentSeries" />
        <Glossary />
      </div>
    </section>

    <section class="card mt-4">
      <h2 class="font-medium">Invoice tracker</h2>
      <div class="my-3 flex flex-wrap gap-2">
        <span v-for="s in data.invoice_status" :key="s.group + s.status" class="rounded-lg bg-slate-100 px-3 py-1 text-xs">
          {{ s.group }} · {{ s.status }}: <b>{{ s.count }}</b> · {{ rupiah(s.fee) }}
        </span>
      </div>
      <Glossary />
      <div class="mt-2 max-h-96 overflow-auto">
        <table>
          <thead><tr><th>Type</th><th>Client</th><th>Job</th><th>Order / report no.</th><th>Status</th><th>Fee</th></tr></thead>
          <tbody>
            <tr v-for="(i, n) in data.invoices" :key="n">
              <td>{{ i.group }}</td><td>{{ i.client }}</td><td class="min-w-56">{{ i.job }}</td>
              <td class="whitespace-nowrap">{{ i.order_no || '—' }}<br /><span class="text-slate-500">{{ i.report_no || 'No report no. found' }}</span></td>
              <td>{{ i.status }}</td><td class="whitespace-nowrap">{{ rupiah(i.fee) }}</td>
            </tr>
            <tr v-if="!data.invoices.length"><td colspan="6">No invoice items for this client.</td></tr>
          </tbody>
        </table>
      </div>
    </section>
    <JobPanel v-if="panel" :title="panel.title" :jobs="panel.jobs" @close="panel = null" />
  </template>
</template>
