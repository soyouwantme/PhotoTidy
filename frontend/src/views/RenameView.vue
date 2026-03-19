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

    <!-- 文件名格式 -->
    <div class="space-y-2">
      <label class="block text-sm font-medium text-foreground">文件名格式</label>
      <input
        v-model="nameFormat"
        type="text"
        class="w-full rounded border border-border bg-background px-3 py-1.5 text-sm text-foreground focus:outline-none focus:ring-1 focus:ring-primary"
        placeholder="留空使用默认格式"
      />
      <div class="text-xs text-muted-foreground space-y-0.5">
        <div>支持：<code>YYYY</code> 四位年 &nbsp;<code>YY</code> 两位年 &nbsp;<code>MM</code> 月 &nbsp;<code>DD</code> 日 &nbsp;<code>HH</code> 时 &nbsp;<code>mm</code> 分 &nbsp;<code>ss</code> 秒</div>
        <div>默认格式：<code>YYYY-MM-DD_HH-MM-ss</code></div>
        <div v-if="formatExample" class="text-foreground">示例：<span class="font-mono">{{ formatExample }}.jpg</span></div>
      </div>
    </div>

    <div class="field-group flex flex-col gap-4">
      <label class="flex items-center gap-2 cursor-pointer">
        <input v-model="keepOriginalName" type="checkbox" class="rounded border-border text-primary focus:ring-primary" />
        <span class="text-foreground">保留原文件名（新名_原文件名.ext）</span>
      </label>
      <label class="flex items-center gap-2 cursor-pointer">
        <input v-model="fallbackMtime" type="checkbox" class="rounded border-border text-primary focus:ring-primary" />
        <span class="text-foreground">无 EXIF 时使用文件修改时间</span>
      </label>
      <label class="flex items-center gap-2 cursor-pointer">
        <input v-model="copyMode" type="checkbox" class="rounded border-border text-primary focus:ring-primary" />
        <span class="text-foreground">复制到新目录（不修改原文件）</span>
      </label>
      <div v-if="copyMode" class="pl-6 space-y-2">
        <PathField
          v-model="copyToDir"
          label="目标目录"
          placeholder="选择目标目录"
          @choose="onChooseCopyDir"
        />
        <p class="text-xs text-muted-foreground">无 EXIF 时间的文件将复制到目标目录下的 <code>no_exif/</code> 子文件夹，保留原文件名不重命名。</p>
      </div>
    </div>

    <div class="flex flex-wrap gap-4">
      <BaseButton v-if="!previewing" :disabled="executing" @click="preview">预览</BaseButton>
      <button
        v-else
        class="px-4 py-1.5 rounded text-sm font-medium bg-red-600 hover:bg-red-700 text-white transition-colors"
        @click="abortPreview"
      >终止预览</button>

      <BaseButton v-if="!executing" variant="secondary" :disabled="previewing" @click="execute">执行</BaseButton>
      <button
        v-else
        class="px-4 py-1.5 rounded text-sm font-medium bg-red-600 hover:bg-red-700 text-white transition-colors"
        @click="abortExecute"
      >终止</button>
    </div>

    <!-- 预览进度条 -->
    <div v-if="previewing || previewProgress.total > 0" class="space-y-1">
      <div class="flex justify-between text-xs text-muted-foreground">
        <span>预览 {{ previewProgress.done }} / {{ previewProgress.total }}</span>
        <span>{{ previewProgressPct }}%</span>
      </div>
      <div class="w-full h-2 rounded bg-border overflow-hidden">
        <div class="h-full bg-primary transition-all duration-150" :style="{ width: previewProgressPct + '%' }" />
      </div>
    </div>

    <!-- 执行阶段进度 -->
    <div v-if="executing || stages.some(s => s.status !== 'pending')" class="space-y-2">
      <div v-for="s in stages" :key="s.key" class="space-y-1">
        <div class="flex items-center justify-between text-xs">
          <span class="flex items-center gap-1.5">
            <span v-if="s.status === 'done'" class="text-green-500">✓</span>
            <span v-else-if="s.status === 'running'" class="text-primary">▶</span>
            <span v-else class="text-muted-foreground">○</span>
            <span :class="s.status === 'pending' ? 'text-muted-foreground' : 'text-foreground'">{{ s.label }}</span>
          </span>
          <span class="text-muted-foreground">
            <span v-if="s.status === 'done'">完成</span>
            <span v-else-if="s.status === 'running'">{{ s.done }} / {{ s.total }}　{{ stagePct(s) }}%</span>
            <span v-else>等待中</span>
          </span>
        </div>
        <div v-if="s.status === 'running'" class="w-full h-1.5 rounded bg-border overflow-hidden">
          <div class="h-full bg-primary transition-all duration-150" :style="{ width: stagePct(s) + '%' }" />
        </div>
        <div v-else-if="s.status === 'done'" class="w-full h-1.5 rounded bg-green-500/30" />
        <div v-else class="w-full h-1.5 rounded bg-border" />
      </div>
    </div>

    <OutputBox :text="output" :is-error="outputError" />
  </div>
</template>

<script setup>
import { ref, inject, onMounted, computed, watch } from 'vue'
import PathField from '../components/PathField.vue'
import BaseButton from '../components/BaseButton.vue'
import OutputBox from '../components/OutputBox.vue'
import { useChooseDir } from '../composables/useChooseDir'
import { useAppConfig } from '../composables/useAppConfig'

const browserCurrentPath = inject('browserCurrentPath', ref(''))
const { chooseDirectory } = useChooseDir()
const cfg = useAppConfig('rename')

const saved = cfg.getAll({ path: '', nameFormat: '', keepOriginalName: false, fallbackMtime: false, copyMode: false, copyToDir: '' })
const path = ref(saved.path)
function useBrowserPath() {
  if (browserCurrentPath?.value) path.value = browserCurrentPath.value
}
onMounted(() => {
  if (!path.value && browserCurrentPath?.value) path.value = browserCurrentPath.value
})

const nameFormat = ref(saved.nameFormat)
const keepOriginalName = ref(saved.keepOriginalName)
const fallbackMtime = ref(saved.fallbackMtime)
const copyMode = ref(saved.copyMode)
const copyToDir = ref(saved.copyToDir)

watch(path, v => cfg.set('path', v))
watch(nameFormat, v => cfg.set('nameFormat', v))
watch(keepOriginalName, v => cfg.set('keepOriginalName', v))
watch(fallbackMtime, v => cfg.set('fallbackMtime', v))
watch(copyMode, v => cfg.set('copyMode', v))
watch(copyToDir, v => cfg.set('copyToDir', v))
const output = ref('')
const outputError = ref(false)
const previewing = ref(false)
const executing = ref(false)
const previewProgress = ref({ done: 0, total: 0 })
let previewAbort = null
let executeAbort = null

const STAGE_DEFS = [
  { key: 'scan',     label: '扫描 EXIF' },
  { key: 'conflict', label: '冲突检测' },
  { key: 'execute',  label: '执行' },
]
const stages = ref(STAGE_DEFS.map(s => ({ ...s, status: 'pending', done: 0, total: 0 })))

function resetStages() {
  stages.value = STAGE_DEFS.map(s => ({ ...s, status: 'pending', done: 0, total: 0 }))
}

function stagePct(s) {
  if (!s.total) return 0
  return Math.round((s.done / s.total) * 100)
}

const previewProgressPct = computed(() => {
  if (!previewProgress.value.total) return 0
  return Math.round((previewProgress.value.done / previewProgress.value.total) * 100)
})

const EXAMPLE_DATE = new Date(2024, 2, 19, 14, 30, 5)
function applyFormat(fmt) {
  const pad = (n) => String(n).padStart(2, '0')
  const yyyy = String(EXAMPLE_DATE.getFullYear())
  const yy = yyyy.slice(-2)
  return fmt
    .replace('YYYY', yyyy)
    .replace('YY',   yy)
    .replace('MM',   pad(EXAMPLE_DATE.getMonth() + 1))
    .replace('DD',   pad(EXAMPLE_DATE.getDate()))
    .replace('HH',   pad(EXAMPLE_DATE.getHours()))
    .replace('mm',   pad(EXAMPLE_DATE.getMinutes()))
    .replace('ss',   pad(EXAMPLE_DATE.getSeconds()))
}
const DEFAULT_FORMAT = 'YYYY-MM-DD_HH-MM-ss'
const formatExample = computed(() => applyFormat(nameFormat.value.trim() || DEFAULT_FORMAT))

async function onChooseDir() {
  const p = await chooseDirectory('选择目录（批量重命名）')
  if (p) path.value = p
}
async function onChooseCopyDir() {
  const p = await chooseDirectory('选择目标目录')
  if (p) copyToDir.value = p
}

function buildPayload() {
  return {
    paths: [path.value],
    keep_original_name: keepOriginalName.value,
    fallback_mtime: fallbackMtime.value,
    copy_to_dir: copyMode.value ? copyToDir.value : null,
    name_format: nameFormat.value.trim() || null,
  }
}

function validate() {
  if (!path.value.trim()) { output.value = '请先选择目录'; outputError.value = true; return false }
  if (copyMode.value && !copyToDir.value.trim()) { output.value = '请先选择目标目录'; outputError.value = true; return false }
  return true
}

async function streamNdjson(url, payload, signal, onItem) {
  const resp = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal,
  })
  if (!resp.ok) {
    const data = await resp.json().catch(() => ({}))
    throw new Error(data.error || '请求失败')
  }
  const reader = resp.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    const parts = buf.split('\n')
    buf = parts.pop()
    for (const part of parts) {
      if (!part.trim()) continue
      try { onItem(JSON.parse(part)) } catch {}
    }
  }
}

function abortPreview() { previewAbort?.abort() }
function abortExecute() { executeAbort?.abort() }

async function preview() {
  if (!validate()) return
  previewing.value = true
  previewProgress.value = { done: 0, total: 0 }
  output.value = ''
  outputError.value = false
  previewAbort = new AbortController()
  const lines = []
  try {
    await streamNdjson('/api/rename/preview', buildPayload(), previewAbort.signal, (item) => {
      if (item.finished) return
      previewProgress.value = { done: item.done, total: item.total }
      const line = item.error ? `${item.path} ${item.error}` : `${item.path} -> ${item.new_path}`
      lines.push(line)
      output.value = lines.join('\n')
    })
    outputError.value = false
  } catch (e) {
    if (e.name === 'AbortError') { lines.push('已终止'); outputError.value = true }
    else { output.value = e.message || String(e); outputError.value = true }
    output.value = lines.join('\n') || output.value
  } finally {
    previewing.value = false
    previewAbort = null
  }
}

async function execute() {
  if (!validate()) return
  executing.value = true
  resetStages()
  output.value = ''
  outputError.value = false
  executeAbort = new AbortController()
  const lines = []
  let hasError = false
  try {
    await streamNdjson('/api/rename/execute', buildPayload(), executeAbort.signal, (item) => {
      if (item.finished) return
      const s = stages.value.find(x => x.key === item.stage)
      if (!s) return
      if (item.phase === 'start') {
        s.status = 'running'
        s.total = item.total
        s.done = 0
      } else if (item.phase === 'done') {
        s.status = 'done'
      } else {
        s.done = item.done
        s.total = item.total
        if (item.stage === 'execute') {
          const line = item.cached
            ? `${item.path}: 已跳过（已复制）`
            : item.no_exif
              ? `${item.path}: 无 EXIF → no_exif/${item.new_path?.split('/').pop()}`
              : `${item.path}: ${item.success ? '成功 ' + (item.new_path || '') : item.error}`
          lines.push(line)
          if (!item.success) hasError = true
          output.value = lines.join('\n')
        }
      }
    })
  } catch (e) {
    if (e.name === 'AbortError') { lines.push('已终止'); outputError.value = true }
    else { output.value = e.message || String(e); outputError.value = true }
    output.value = lines.join('\n') || output.value
  } finally {
    executing.value = false
    executeAbort = null
    outputError.value = hasError || outputError.value
  }
}
</script>

<style scoped>
.field-group {
  @apply flex flex-col gap-2;
}
</style>
