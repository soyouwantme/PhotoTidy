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
      <span class="text-foreground">忽略缓存，全量扫描</span>
    </label>
    <div class="field-group">
      <label class="field-label">模糊阈值（得分低于此值的视为模糊，建议 50～200）</label>
      <input
        v-model.number="threshold"
        type="number"
        min="1"
        max="500"
        step="10"
        class="input-number rounded-2xl bg-soft-clay border border-border px-4 py-3 text-foreground focus:outline-none focus:border-primary transition-colors w-24"
      />
    </div>
    <p class="text-foreground/70 text-sm">
      基于 Laplacian 方差检测模糊照片，得分越低越模糊。扫描后可多选将模糊照片移至回收站。
    </p>
    <div class="flex flex-wrap gap-4">
      <BaseButton :disabled="scanning" @click="startScan">扫描</BaseButton>
    </div>
    <div class="space-y-2">
      <progress
        :value="progressCurrent"
        :max="progressTotal || 100"
        class="w-full h-2 rounded-full bg-soft-clay overflow-hidden [&::-webkit-progress-bar]:bg-soft-clay [&::-webkit-progress-value]:bg-primary [&::-moz-progress-bar]:bg-primary"
      />
      <p class="text-foreground/80 text-sm">{{ summary }}</p>
    </div>
    <div v-if="blurred.length > 0" class="space-y-4">
      <ul class="space-y-2 max-h-80 overflow-y-auto rounded-3xl border border-border bg-soft-clay p-4">
        <li
          v-for="(item, idx) in blurred"
          :key="item.path"
          class="flex items-center gap-3"
        >
          <input
            v-model="selectedPaths"
            :value="item.path"
            type="checkbox"
            class="rounded border-border text-primary focus:ring-primary shrink-0"
          />
          <div class="flex items-center gap-3 flex-1 min-w-0">
            <button
              type="button"
              class="w-16 h-16 rounded-xl overflow-hidden bg-soft-clay shrink-0 cursor-zoom-in focus:outline-none focus-visible:ring-2 focus-visible:ring-primary"
              @click="openLightbox(idx)"
            >
              <LazyImage
                :src="thumbUrl(item.path)"
                root-margin="80px"
              />
            </button>
            <div class="flex-1 min-w-0">
              <div class="text-foreground text-xs break-all" :title="item.path">{{ item.path }}</div>
              <div class="text-foreground/70 text-xs mt-0.5">得分 {{ item.score }}</div>
            </div>
          </div>
        </li>
      </ul>
      <div class="flex flex-wrap gap-4">
        <BaseButton
          :disabled="selectedPaths.length === 0"
          variant="secondary"
          @click="moveSelectedToTrash"
        >
          选中移至回收站
        </BaseButton>
        <BaseButton variant="danger" @click="moveAllToTrash">全部移至回收站</BaseButton>
      </div>
    </div>
    <!-- 放大预览 -->
    <Teleport to="body">
      <div
        v-if="lightboxVisible && currentItem"
        class="fixed inset-0 z-[100] flex items-center justify-center bg-black/80 backdrop-blur-sm"
        role="dialog"
        aria-modal="true"
        aria-label="查看模糊照片"
        @click.self="closeLightbox"
      >
        <button
          type="button"
          class="absolute top-4 right-4 z-10 rounded-full p-2 text-white/90 hover:bg-white/20 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
          aria-label="关闭"
          @click="closeLightbox"
        >
          ✕
        </button>
        <button
          v-if="hasPrev"
          type="button"
          class="absolute left-4 md:left-8 z-10 rounded-full px-3 py-2 text-white/90 bg-white/10 hover:bg-white/20 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
          @click.stop="prevImage"
        >
          上一张
        </button>
        <button
          v-if="hasNext"
          type="button"
          class="absolute right-4 md:right-8 z-10 rounded-full px-3 py-2 text-white/90 bg-white/10 hover:bg-white/20 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
          @click.stop="nextImage"
        >
          下一张
        </button>
        <div class="max-w-[90vw] max-h-[90vh] flex flex-col items-center gap-3 p-4">
          <img
            :src="previewUrl(currentItem.path)"
            alt=""
            class="max-w-full max-h-[75vh] w-auto h-auto object-contain rounded-lg shadow-2xl"
            @click.stop
          />
          <div class="flex flex-wrap items-center gap-3 text-xs text-white/80 max-w-[90vw]">
            <span class="truncate max-w-[60vw]" :title="currentItem.path">{{ currentItem.path }}</span>
            <span>得分 {{ currentItem.score }}</span>
            <BaseButton variant="danger" @click.stop="deleteCurrentInLightbox">删除当前（回收站）</BaseButton>
          </div>
        </div>
      </div>
    </Teleport>
    <OutputBox :text="output" :is-error="outputError" />
  </div>
</template>

<script setup>
import { ref, computed, inject, onMounted, watch } from 'vue'
import PathField from '../components/PathField.vue'
import BaseButton from '../components/BaseButton.vue'
import OutputBox from '../components/OutputBox.vue'
import LazyImage from '../components/LazyImage.vue'
import { useApi } from '../composables/useApi'
import { useChooseDir } from '../composables/useChooseDir'
import { useAppConfig } from '../composables/useAppConfig'

const browserCurrentPath = inject('browserCurrentPath', ref(''))
const { api, BASE: base } = useApi()
const { chooseDirectory } = useChooseDir()
const cfg = useAppConfig('blur')

const path = ref(cfg.get('path'))
function useBrowserPath() {
  if (browserCurrentPath?.value) path.value = browserCurrentPath.value
}
onMounted(() => {
  if (!path.value && browserCurrentPath?.value) path.value = browserCurrentPath.value
})
watch(path, v => cfg.set('path', v))
const ignoreCache = ref(false)
const threshold = ref(100)
const scanning = ref(false)
const progressCurrent = ref(0)
const progressTotal = ref(100)
const summary = ref('')
const blurred = ref([])
const selectedPaths = ref([])
const output = ref('')
const outputError = ref(false)

function thumbUrl(path, size = 200) {
  if (!path) return ''
  return `${base}/api/thumbnail?path=${encodeURIComponent(path)}&size=${size}`
}

const lightboxVisible = ref(false)
const lightboxIndex = ref(0)
const currentItem = computed(() => blurred.value[lightboxIndex.value] || null)
const hasPrev = computed(() => lightboxIndex.value > 0)
const hasNext = computed(() => lightboxIndex.value < blurred.value.length - 1)

function previewUrl(path, size = 1200) {
  if (!path) return ''
  return `${base}/api/thumbnail?path=${encodeURIComponent(path)}&size=${size}`
}

function openLightbox(index) {
  lightboxIndex.value = index
  lightboxVisible.value = true
}

function closeLightbox() {
  lightboxVisible.value = false
}

function prevImage() {
  if (hasPrev.value) lightboxIndex.value -= 1
}

function nextImage() {
  if (hasNext.value) lightboxIndex.value += 1
}

async function onChooseDir() {
  const p = await chooseDirectory('选择目录（模糊检测）')
  if (p) path.value = p
}

function startScan() {
  if (!path.value.trim()) {
    summary.value = '请先点击「选择目录」选择要扫描的文件夹'
    blurred.value = []
    return
  }
  summary.value = '扫描中… 0/?'
  progressCurrent.value = 0
  progressTotal.value = 100
  scanning.value = true
  blurred.value = []
  output.value = ''
  outputError.value = false
  const th = Math.max(1, Math.min(500, Number(threshold.value) || 100))
  fetch(base + '/api/blur/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      paths: [path.value],
      threshold: th,
      ignore_cache: ignoreCache.value,
    }),
  })
    .then((res) => {
      if (!res.ok) return res.text().then((t) => Promise.reject(new Error(t || '请求失败')))
      return res.body.getReader()
    })
    .then((reader) => {
      const decoder = new TextDecoder()
      let buffer = ''
      const processLine = (line) => {
        line = line.trim()
        if (!line) return
        try {
          const data = JSON.parse(line)
          if (data.type === 'progress') {
            summary.value = `已扫描 ${data.current} / ${data.total}`
            progressTotal.value = data.total
            progressCurrent.value = data.current
          } else if (data.type === 'result') {
            scanning.value = false
            progressCurrent.value = progressTotal.value
            const arr = (data.result || []).slice().sort((a, b) => (a.score || 0) - (b.score || 0))
            blurred.value = arr
            selectedPaths.value = blurred.value.map((r) => r.path)
            summary.value = `扫描完成。模糊照片: ${blurred.value.length} 张`
          }
        } catch (_) {}
      }
      const read = () =>
        reader.read().then(({ value, done }) => {
          if (done) {
            scanning.value = false
            return
          }
          buffer += decoder.decode(value, { stream: true })
          const lines = buffer.split('\n')
          buffer = lines.pop() || ''
          lines.forEach(processLine)
          return read()
        })
      return read()
    })
    .catch((e) => {
      scanning.value = false
      progressCurrent.value = 0
      summary.value = '扫描失败'
      blurred.value = []
      output.value = e?.message || String(e)
      outputError.value = true
    })
}

async function moveSelectedToTrash() {
  const paths = selectedPaths.value
  if (paths.length === 0) {
    output.value = '请先勾选要移至回收站的文件'
    outputError.value = true
    return
  }
  if (!confirm(`确定将选中的 ${paths.length} 张模糊照片移至回收站？（可从回收站恢复）`)) return
  try {
    const data = await api('POST', '/api/verify/delete', { paths })
    const lines = (data.result || []).map((r) => `${r.path}: ${r.success ? '已移至回收站' : r.error}`)
    output.value = lines.join('\n')
    outputError.value = (data.result || []).some((r) => !r.success)
    startScan()
  } catch (e) {
    output.value = e.message || String(e)
    outputError.value = true
  }
}

async function moveAllToTrash() {
  if (blurred.value.length === 0) return
  if (!confirm(`确定将全部 ${blurred.value.length} 张模糊照片移至回收站？（可从回收站恢复）`)) return
  try {
    const data = await api('POST', '/api/verify/delete', {
      paths: blurred.value.map((r) => r.path),
    })
    const lines = (data.result || []).map((r) => `${r.path}: ${r.success ? '已移至回收站' : r.error}`)
    output.value = lines.join('\n')
    outputError.value = (data.result || []).some((r) => !r.success)
    startScan()
  } catch (e) {
    output.value = e.message || String(e)
    outputError.value = true
  }
}

async function deleteCurrentInLightbox() {
  const item = currentItem.value
  if (!item) return
  if (!confirm('确定删除当前这张模糊照片？（将移至回收站，可恢复）')) return
  try {
    const data = await api('POST', '/api/verify/delete', { paths: [item.path] })
    const lines = (data.result || []).map((r) => `${r.path}: ${r.success ? '已移至回收站' : r.error}`)
    output.value = lines.join('\n')
    outputError.value = (data.result || []).some((r) => !r.success)
    // 从列表中移除
    blurred.value = blurred.value.filter((x) => x.path !== item.path)
    selectedPaths.value = selectedPaths.value.filter((p) => p !== item.path)
    if (lightboxIndex.value >= blurred.value.length) {
      lightboxIndex.value = Math.max(0, blurred.value.length - 1)
    }
    if (!blurred.value.length) {
      lightboxVisible.value = false
    }
  } catch (e) {
    output.value = e.message || String(e)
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
