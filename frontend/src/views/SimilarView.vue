<template>
  <div class="space-y-8">
    <div class="space-y-2">
      <PathField
        v-model="path"
        label="路径"
        placeholder="选择目录"
        @choose="onChooseDir"
      />
      <div v-if="browserCurrentPath?.value" class="flex items-center gap-2">
        <BaseButton variant="secondary" @click="useBrowserPath">使用当前浏览目录</BaseButton>
      </div>
    </div>
    <label class="flex items-center gap-2 cursor-pointer">
      <input v-model="ignoreCache" type="checkbox" class="rounded border-border text-primary focus:ring-primary" />
      <span class="text-foreground">忽略缓存，全量计算</span>
    </label>
    <div class="field-group">
      <label class="field-label">相似阈值（0～20，越大越宽松，0=仅完全相同）</label>
      <input
        v-model.number="threshold"
        type="number"
        min="0"
        max="20"
        class="input-number rounded-2xl bg-soft-clay border border-border px-4 py-3 text-foreground focus:outline-none focus:border-primary transition-colors w-24"
      />
    </div>
    <p class="text-foreground/70 text-sm">检测近重复图片（同一张图的不同副本、缩略图、轻微裁剪/压缩）。</p>
    <div class="flex flex-wrap gap-4">
      <BaseButton :disabled="loading" @click="runScan">扫描</BaseButton>
    </div>
    <div class="space-y-2">
      <progress
        :value="progressCurrent"
        :max="progressTotal || 100"
        class="w-full h-2 rounded-full bg-soft-clay overflow-hidden [&::-webkit-progress-bar]:bg-soft-clay [&::-webkit-progress-value]:bg-primary [&::-moz-progress-bar]:bg-primary"
      />
      <p class="text-foreground/80 text-sm">{{ summary }}</p>
    </div>
    <!-- 检测结果：分批展示 + 懒加载缩略图 -->
    <div class="result-section">
      <h2 class="font-display font-semibold text-foreground text-lg mb-4">检测结果</h2>
      <div v-if="groups.length > 0" class="space-y-8">
        <SimilarGroupCards :groups="displayedGroups" group-label="相似组" />
        <div
          v-if="hasMoreGroups"
          ref="loadMoreSentinelRef"
          class="h-12 flex items-center justify-center text-foreground/50 text-sm"
        >
          滑动加载更多…
        </div>
        <p v-else-if="groups.length > groupBatch" class="text-center text-foreground/60 text-sm pt-2">
          已全部加载
        </p>
      </div>
      <div
        v-else-if="!loading && summary && summary !== '请先点击「选择目录」选择要扫描的文件夹'"
        class="rounded-3xl border border-border bg-soft-clay/50 p-8 text-center text-foreground/70"
      >
        暂无相似组，或扫描未完成。
      </div>
      <div
        v-else-if="!loading && !summary"
        class="rounded-3xl border border-border bg-soft-clay/50 p-8 text-center text-foreground/70"
      >
        选择目录并点击「扫描」后，相似组将显示于此。
      </div>
    </div>
    <OutputBox :text="output" :is-error="outputError" />
  </div>
</template>

<script setup>
import { ref, computed, inject, onMounted, watch } from 'vue'
import PathField from '../components/PathField.vue'
import BaseButton from '../components/BaseButton.vue'
import OutputBox from '../components/OutputBox.vue'
import SimilarGroupCards from '../components/SimilarGroupCards.vue'
import { useApi } from '../composables/useApi'
import { useChooseDir } from '../composables/useChooseDir'
import { useIntersectionObserver } from '../composables/useIntersectionObserver'
import { useAppConfig } from '../composables/useAppConfig'

const browserCurrentPath = inject('browserCurrentPath', ref(''))
const { BASE: base } = useApi()
const { chooseDirectory } = useChooseDir()
const cfg = useAppConfig('similar')

const GROUP_BATCH = 15

const path = ref(cfg.get('path'))
function useBrowserPath() {
  if (browserCurrentPath?.value) path.value = browserCurrentPath.value
}
onMounted(() => {
  if (!path.value && browserCurrentPath?.value) path.value = browserCurrentPath.value
})
watch(path, v => cfg.set('path', v))
const ignoreCache = ref(false)
const threshold = ref(10)
const loading = ref(false)
const progressCurrent = ref(0)
const progressTotal = ref(100)
const summary = ref('')
const groups = ref([])
const displayedGroupCount = ref(GROUP_BATCH)
const output = ref('')
const outputError = ref(false)

const groupBatch = GROUP_BATCH
const thresholdClamped = computed(() => Math.max(0, Math.min(20, parseInt(threshold.value, 10) || 10)))
const displayedGroups = computed(() => groups.value.slice(0, displayedGroupCount.value))
const hasMoreGroups = computed(() => displayedGroupCount.value < groups.value.length)

function loadMoreGroups() {
  displayedGroupCount.value = Math.min(displayedGroupCount.value + GROUP_BATCH, groups.value.length)
}

const { sentinelRef: loadMoreSentinelRef } = useIntersectionObserver(() => {
  if (hasMoreGroups.value && !loading.value) loadMoreGroups()
}, { rootMargin: '150px' })

async function onChooseDir() {
  const p = await chooseDirectory('选择目录（相似检测）')
  if (p) path.value = p
}

async function runScan() {
  if (!path.value.trim()) {
    summary.value = '请先点击「选择目录」选择要扫描的文件夹'
    groups.value = []
    return
  }
  summary.value = '计算中… 0/?'
  progressCurrent.value = 0
  progressTotal.value = 100
  loading.value = true
  groups.value = []
  output.value = ''
  outputError.value = false
  const th = thresholdClamped.value
  try {
    const res = await fetch(base + '/api/similar/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ paths: [path.value], threshold: th, ignore_cache: ignoreCache.value }),
    })
    if (!res.ok) throw new Error(await res.text() || '请求失败')
    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    const processLine = (line) => {
      line = line.trim()
      if (!line) return
      try {
        const data = JSON.parse(line)
        if (data.type === 'progress') {
          summary.value = `已计算 ${data.current} / ${data.total}`
          progressTotal.value = data.total
          progressCurrent.value = data.current
        } else if (data.type === 'result') {
          loading.value = false
          progressCurrent.value = progressTotal.value
          const g = data.groups || []
          const total = g.reduce((s, gr) => s + gr.length, 0)
          summary.value = `共发现 ${g.length} 个相似组，涉及 ${total} 张图片`
          groups.value = g
          displayedGroupCount.value = Math.min(GROUP_BATCH, g.length)
        }
      } catch (_) {}
    }
    const read = async () => {
      const { value, done } = await reader.read()
      if (value) buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      lines.forEach(processLine)
      if (done) {
        if (buffer.trim()) processLine(buffer)
        loading.value = false
        return
      }
      return read()
    }
    await read()
  } catch (e) {
    loading.value = false
    progressCurrent.value = 0
    summary.value = '扫描失败'
    groups.value = []
    output.value = e?.message || String(e)
    outputError.value = true
  }
}
</script>

<style scoped>
.field-group {
  @apply flex flex-col gap-2;
}
.field-label {
  @apply text-foreground font-medium text-sm;
}
</style>
