<script setup>
import { ref } from 'vue'
import { loadMe } from '../api'

const username = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)

async function submit() {
  busy.value = true
  error.value = ''
  try {
    const response = await fetch('/api/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: username.value, password: password.value }),
    })
    if (response.ok) await loadMe()
    else error.value = response.status === 401 ? 'Wrong username or password.'
      : response.status === 429 ? 'Too many attempts. Wait 5 minutes.' : 'Login failed. Check the backend.'
  } catch {
    error.value = 'Cannot reach the backend.'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="grid min-h-dvh place-items-center bg-slate-900 p-4">
    <form class="card w-full max-w-sm !p-6" @submit.prevent="submit">
      <h1 class="text-xl font-semibold">HMPM Monitoring</h1>
      <p class="mb-4 text-sm text-slate-500">Log in with your account to continue.</p>
      <label class="text-sm font-medium" for="username">Username</label>
      <input id="username" v-model="username" class="control mt-1 mb-3 w-full" autocomplete="username" required autofocus />
      <label class="text-sm font-medium" for="password">Password</label>
      <input id="password" v-model="password" type="password" class="control mt-1 w-full" autocomplete="current-password" required />
      <p v-if="error" class="mt-2 text-sm text-red-700" role="alert">{{ error }}</p>
      <button class="mt-4 w-full rounded-lg bg-blue-600 px-3 py-2 font-medium text-white disabled:opacity-50" :disabled="busy">
        {{ busy ? 'Checking…' : 'Log in' }}
      </button>
    </form>
  </main>
</template>
