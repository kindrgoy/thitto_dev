<script setup>
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { loadMe, loggedIn, me, ready, refreshTick, syncedAt } from './api'
import Login from './components/Login.vue'

const route = useRoute()
onMounted(loadMe)
const updated = computed(() =>
  syncedAt.value ? new Date(syncedAt.value).toLocaleString('id-ID') : 'not synced yet')

async function logout() {
  await fetch('/api/logout', { method: 'POST' })
  syncedAt.value = null
  me.value = null
  loggedIn.value = false
}
</script>

<template>
  <div v-if="!ready" />
  <Login v-else-if="!loggedIn" />
  <div v-else class="md:flex">
    <nav class="flex items-center gap-1 bg-slate-900 p-3 md:sticky md:top-0 md:h-screen md:w-52 md:flex-col md:items-stretch">
      <p class="mr-auto px-3 py-2 font-semibold text-white md:mr-0 md:mb-4">HMPM Monitoring</p>
      <RouterLink to="/" class="rounded-lg px-3 py-2 text-sm text-slate-300" exact-active-class="bg-slate-700 !text-white">Dashboard</RouterLink>
      <RouterLink to="/equipment" class="rounded-lg px-3 py-2 text-sm text-slate-300" exact-active-class="bg-slate-700 !text-white">Equipment</RouterLink>
      <RouterLink to="/data" class="rounded-lg px-3 py-2 text-sm text-slate-300" exact-active-class="bg-slate-700 !text-white">Data</RouterLink>
      <p v-if="me" class="px-3 text-xs text-slate-400 md:mt-auto">Signed in as <b class="text-slate-200">{{ me.username }}</b> ({{ me.role }})</p>
      <button class="rounded-lg px-3 py-2 text-left text-sm text-slate-300" @click="logout">Log out</button>
    </nav>
    <main class="min-w-0 flex-1 p-4 md:p-6">
      <header class="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 class="text-xl font-semibold">{{ route.meta.title }}</h1>
          <p class="text-sm text-slate-500">Last updated: {{ updated }}</p>
        </div>
        <button class="control font-medium" @click="refreshTick++">↻ Refresh</button>
      </header>
      <RouterView />
    </main>
  </div>
</template>
