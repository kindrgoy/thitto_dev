import { ref, shallowRef, watch } from 'vue'

export const syncedAt = ref(null)
export const refreshTick = ref(0)
export const loggedIn = ref(false)
export const ready = ref(false) // true once /api/me has answered
export const me = ref(null) // { username, role }

export async function loadMe() {
  try {
    const response = await fetch('/api/me')
    me.value = response.ok ? await response.json() : null
  } catch {
    me.value = null
  }
  loggedIn.value = !!me.value
  ready.value = true
}

export const rupiah = (n) => (n == null ? '—' : 'Rp' + Math.round(n).toLocaleString('id-ID'))
export const shortRupiah = (n) =>
  new Intl.NumberFormat('id-ID', { notation: 'compact', maximumFractionDigits: 1 }).format(n)

/** Reloads when params change or Refresh is pressed; late responses are ignored. */
export function useApi(path, params) {
  const data = shallowRef(null)
  const error = ref('')
  const loading = ref(false)
  let latest = 0
  let seenTick = refreshTick.value

  async function load() {
    const id = ++latest
    const query = new URLSearchParams(Object.entries(params()).filter(([, v]) => v !== ''))
    if (seenTick !== refreshTick.value) query.set('refresh', 'true')
    seenTick = refreshTick.value
    loading.value = true
    error.value = ''
    try {
      const response = await fetch(`${path}?${query}`)
      if (response.status === 401) loggedIn.value = false
      const body = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Request failed.')
      if (id !== latest) return
      data.value = body
      syncedAt.value = body.synced_at
    } catch (e) {
      if (id === latest) error.value = e instanceof TypeError ? 'Cannot reach the backend.' : e.message
    } finally {
      if (id === latest) loading.value = false
    }
  }

  watch([() => JSON.stringify(params()), refreshTick], load, { immediate: true })
  return { data, error, loading }
}
