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
    <div class="flex flex-wrap gap-4 items-center">
      <BaseButton :disabled="scanning" @click="startScan">扫描</BaseButton>
      <BaseButton v-show="scanning" variant="danger" @click="abortScan">中止</BaseButton>
    </div>
    <div class="space-y-2">
      <progress
        :value="progressCurrent"
        :max="progressTotal || 100"
        class="w-full h-2 rounded-full bg-soft-clay overflow-hidden [&::-webkit-progress-bar]:bg-soft-clay [&::-webkit-progress-value]:bg-primary [&::-moz-progress-bar]:bg-primary"
      />
      <p class="text-foreground/80 text-sm">{{ summary }}</p>
    </div>
    <div v-if="corrupted.length > 0" class="space-y-4">
      <ul class="space-y-2 max-h-64 overflow-y-auto rounded-3xl border border-border bg-soft-clay p-4">
        <li
          v-for="item in corrupted"
          :key="item.path"
          class="flex items-start gap-2"
        >
          <input
            v-model="selectedPaths"
            :value="item.path"
            type="checkbox"
            class="mt-1 rounded border-border text-primary focus:ring-primary"
          />
          <span class="text-foreground text-sm break-all flex-1">{{ item.path }}</span>
          <span class="text-interactive text-sm shrink-0">{{ item.error || '' }}</span>
        </li>
      </ul>
      <div class="flex flex-wrap gap-4">
        <BaseButton
          :disabled="selectedPaths.length === 0"
          variant="secondary"
          @click="deleteSelected"
        >
          删除选中
        </BaseButton>
        <BaseButton variant="danger" @click="deleteAll">删除全部</BaseButton>
      </div>
    </div>
    <OutputBox :text="output" :is-error="outputError" />
  </div>
</template>

<script setup>
import { ref, inject, onMounted, watch } from 'vue'
import PathField from '../components/PathField.vue'
import BaseButton from '../components/BaseButton.vue'
import OutputBox from '../components/OutputBox.vue'
import { useApi } from '../composables/useApi'
import { useChooseDir } from '../composables/useChooseDir'
import { useAppConfig } from '../composables/useAppConfig'

const browserCurrentPath = inject('browserCurrentPath', ref(''))
const { api, BASE: base } = useApi()
const { chooseDirectory } = useChooseDir()
const cfg = useAppConfig('verify')

const path = ref(cfg.get('path'))
function useBrowserPath() {
  if (browserCurrentPath?.value) path.value = browserCurrentPath.value
}
onMounted(() => {
  if (!path.value && browserCurrentPath?.value) path.value = browserCurrentPath.value
})
watch(path, v => cfg.set('path', v))
const ignoreCache = ref(false)
const scanning = ref(false)
const progressCurrent = ref(0)
const progressTotal = ref(100)
const summary = ref('')
const corrupted = ref([])
const selectedPaths = ref([])
const output = ref('')
const outputError = ref(false)
let abortController = null

async function onChooseDir() {
  const p = await chooseDirectory('选择目录（验证损坏）')
  if (p) path.value = p
}

async function startScan() {
  if (!path.value.trim()) {
    summary.value = '请先点击「选择目录」选择要扫描的文件夹'
    corrupted.value = []
    return
  }
  summary.value = '扫描中… 0/?'
  progressCurrent.value = 0
  progressTotal.value = 100
  scanning.value = true
  abortController = new AbortController()
  try {
    const res = await fetch(base + '/api/verify/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ paths: [path.value], ignore_cache: ignoreCache.value }),
      signal: abortController.signal,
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
          summary.value = `已扫描 ${data.current} / ${data.total}`
          progressTotal.value = data.total
          progressCurrent.value = data.current
        } else if (data.type === 'result') {
          corrupted.value = (data.result || []).filter((r) => !r.ok)
          summary.value = `扫描完成。损坏: ${corrupted.value.length} 个文件`
          progressCurrent.value = progressTotal.value
          selectedPaths.value = corrupted.value.map((r) => r.path)
          scanning.value = false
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
        scanning.value = false
        return
      }
      return read()
    }
    await read()
  } catch (e) {
    scanning.value = false
    progressCurrent.value = 0
    if (e?.name === 'AbortError') {
      summary.value = '扫描已中止'
      output.value = '已中止'
      outputError.value = false
    } else {
      summary.value = '扫描失败'
      output.value = e?.message || String(e)
      outputError.value = true
    }
    corrupted.value = []
  }
}

function abortScan() {
  if (abortController) abortController.abort()
}

async function deleteSelected() {
  const paths = selectedPaths.value
  if (paths.length === 0) {
    output.value = '请先勾选要删除的文件'
    outputError.value = true
    return
  }
  if (!confirm(`确定将选中的 ${paths.length} 个文件移至回收站？（可从回收站恢复）`)) return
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

async function deleteAll() {
  if (corrupted.value.length === 0) return
  if (!confirm(`确定将全部 ${corrupted.value.length} 个损坏文件移至回收站？（可从回收站恢复）`)) return
  try {
    const data = await api('POST', '/api/verify/delete', {
      paths: corrupted.value.map((r) => r.path),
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
</script>
