<script setup>
// Common meanings; confirm with your team before publishing.
const terms = {
  BA: 'Berita Acara',
  BAST: 'Berita Acara Serah Terima',
  BAPP: 'Berita Acara Pemeriksaan Pekerjaan',
  BAPK: 'Berita Acara Permintaan Keterangan',
  COA: 'Certificate of Analysis',
  ROA: 'Report of Analysis',
  SPK: 'Surat Perintah Kerja',
  PO: 'Purchase Order',
  SP3: 'Surat Perintah Pelaksanaan Pekerjaan',
  SPH: 'Surat Penawaran Harga',
  SO: 'Service Order',
}
</script>

<template>
  <details class="mt-2 text-xs text-slate-600">
    <summary class="cursor-pointer text-blue-700">Abbreviations</summary>
    <dl class="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
      <template v-for="(meaning, short) in terms" :key="short">
        <dt class="font-semibold">{{ short }}</dt><dd>{{ meaning }}</dd>
      </template>
    </dl>
  </details>
</template>
