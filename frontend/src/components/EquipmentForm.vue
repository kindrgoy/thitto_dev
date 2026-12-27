<script setup>
import { computed, reactive, ref, watch } from 'vue'

const props = defineProps({ kind: String, prefill: Object })
const emit = defineEmits(['saved', 'close'])

const today = new Date(Date.now() + 7 * 3600e3).toISOString().slice(0, 10) // Jakarta date
const calibration = computed(() => props.kind === 'calibration')
const form = reactive({})
const error = ref('')
const busy = ref(false)

watch(() => [props.kind, props.prefill], () => {
  Object.keys(form).forEach((k) => delete form[k])
  Object.assign(form, calibration.value
    ? { name: '', owner: '', last_date: today, months: 12 }
    : { kind: '', device: '', tera_date: today, valid_until: '', sk_number: '', owner: '' },
    props.prefill || {})
  error.value = ''
}, { immediate: true })

async function submit() {
  busy.value = true
  error.value = ''
  const body = Object.fromEntries(Object.entries(form).filter(([, v]) => v !== '' && v != null))
  if (calibration.value) body.months = Number(body.months)
  try {
    const response = await fetch(`/api/equipment/${props.kind}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    })
    const data = await response.json().catch(() => ({}))
    if (!response.ok) {
      error.value = typeof data.detail === 'string' ? data.detail
        : response.status === 422 ? 'Check the fields: some values are missing or invalid.' : 'Could not save.'
      return
    }
    emit('saved', data.row)
  } catch {
    error.value = 'Cannot reach the backend.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="fixed inset-0 z-20 grid place-items-center bg-slate-900/50 p-4" @click.self="emit('close')" @keydown.esc="emit('close')">
    <form class="card w-full max-w-md !p-5" role="dialog" aria-modal="true" @submit.prevent="submit">
      <h2 class="mb-3 text-lg font-semibold">{{ calibration ? 'Add calibration' : 'Add Tera Ditmet' }}</h2>
      <p class="mb-3 text-xs text-slate-500">A new row is added to the sheet. Existing rows are never changed; a renewal is stored as a new record and the latest one counts.</p>
      <div class="grid gap-3 text-sm">
        <template v-if="calibration">
          <label>Instrument name *<input v-model="form.name" class="control mt-1 w-full" required minlength="2" maxlength="200" autofocus /></label>
          <label>Owner<input v-model="form.owner" class="control mt-1 w-full" maxlength="200" /></label>
          <div class="grid grid-cols-2 gap-3">
            <label>Last calibration *<input v-model="form.last_date" type="date" :max="today" class="control mt-1 w-full" required /></label>
            <label>Valid (months) *<input v-model="form.months" type="number" min="1" max="120" class="control mt-1 w-full" required /></label>
          </div>
        </template>
        <template v-else>
          <label>Device type (UTTP)<input v-model="form.kind" class="control mt-1 w-full" maxlength="200" /></label>
          <label>Brand / type / serial no. *<input v-model="form.device" class="control mt-1 w-full" required minlength="2" maxlength="300" autofocus /></label>
          <div class="grid grid-cols-2 gap-3">
            <label>Last Tera date<input v-model="form.tera_date" type="date" :max="today" class="control mt-1 w-full" /></label>
            <label>Valid until *<input v-model="form.valid_until" type="date" class="control mt-1 w-full" required /></label>
          </div>
          <label>SK Tera no.<input v-model="form.sk_number" class="control mt-1 w-full" maxlength="200" /></label>
          <label>Owner<input v-model="form.owner" class="control mt-1 w-full" maxlength="200" /></label>
        </template>
      </div>
      <p v-if="error" class="mt-3 text-sm text-red-700" role="alert">{{ error }}</p>
      <div class="mt-4 flex justify-end gap-2">
        <button type="button" class="control" @click="emit('close')">Cancel</button>
        <button class="rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white disabled:opacity-50" :disabled="busy">{{ busy ? 'Saving…' : 'Save' }}</button>
      </div>
    </form>
  </div>
</template>
