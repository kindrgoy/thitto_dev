<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { BarChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { shortRupiah } from '../api'

echarts.use([BarChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer])

const props = defineProps({
  labels: Array,
  series: Array, // [{ name, data, color }]
  horizontal: Boolean,
  money: Boolean,
  height: { type: Number, default: 280 },
})
const emit = defineEmits(['select'])
const el = ref(null)
let chart, observer, width

function draw() {
  const format = (v) => (props.money ? 'Rp' + shortRupiah(v) : v)
  const category = {
    type: 'category', data: props.labels, inverse: props.horizontal,
    axisTick: { show: false },
    axisLabel: { color: '#475569', width: props.horizontal ? Math.min(200, el.value.clientWidth * 0.4) : undefined,
      overflow: 'break' },
  }
  const value = {
    type: 'value', minInterval: 1,
    splitLine: { lineStyle: { color: '#e2e8f0' } },
    axisLabel: { color: '#64748b', formatter: format, hideOverlap: true },
  }
  const stacked = props.series.length > 1
  chart.setOption({
    grid: { left: 4, right: 16, top: stacked ? 32 : 8, bottom: 4, containLabel: true },
    legend: { show: stacked, top: 0 },
    tooltip: {
      trigger: 'axis', axisPointer: { type: 'shadow' }, confine: true,
      formatter: (items) => [`<b>${items[0].name}</b>`,
        ...items.map((i) => `${i.marker} ${i.seriesName}: ${format(i.value)}`),
        '<small>Click to see the jobs</small>'].join('<br>'),
    },
    xAxis: props.horizontal ? value : category,
    yAxis: props.horizontal ? category : value,
    series: props.series.map((s) => ({
      name: s.name, data: s.data, type: 'bar', barMaxWidth: 22,
      stack: stacked ? 'total' : undefined,
      itemStyle: {
        color: s.color || '#2a78d6',
        borderColor: '#fff', borderWidth: stacked ? 1 : 0,
        borderRadius: stacked ? 0 : props.horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0],
      },
    })),
  }, true)
}

onMounted(() => {
  chart = echarts.init(el.value)
  chart.on('click', (p) => emit('select', { index: p.dataIndex, series: p.seriesIndex }))
  observer = new ResizeObserver(() => {
    chart.resize()
    if (el.value.clientWidth !== width) { width = el.value.clientWidth; draw() }
  })
  observer.observe(el.value)
  draw()
})
// Compare contents: parent re-renders create new arrays and must not restart the animation.
watch(() => JSON.stringify([props.labels, props.series]), draw)
onBeforeUnmount(() => { observer.disconnect(); chart.dispose() })
</script>

<template><div ref="el" :style="{ height: height + 'px' }" /></template>
