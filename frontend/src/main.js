import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import App from './App.vue'
import Dashboard from './views/Dashboard.vue'
import Equipment from './views/Equipment.vue'
import Explorer from './views/Explorer.vue'
import './style.css'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', component: Dashboard, meta: { title: 'Dashboard' } },
    { path: '/equipment', component: Equipment, meta: { title: 'Equipment' } },
    { path: '/data', component: Explorer, meta: { title: 'Data Explorer' } },
  ],
})
createApp(App).use(router).mount('#app')
