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

    <p class="text-foreground/70 text-sm">
      扫描指定目录下所有照片，检测 EXIF 信息缺失情况。扫描完成后可按缺失字段筛选结果。
    </p>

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

    <!-- 筛选器 -->
    <div v-if="allResults.length > 0" class="space-y-3">
      <p class="text-foreground font-medium text-sm">按缺失字段筛选：</p>
      <div class="flex flex-wrap gap-2">
        <button
          v-for="f in availableFields"
          :key="f.key"
          type="button"
          class="px-3 py-1.5 rounded-full text-xs border transition-colors"
          :class="activeFilters.includes(f.key)
            ? 'bg-primary text-white border-primary'
            : 'bg-soft-clay text-foreground/80 border-border hover:border-primary'"
          @click="toggleFilter(f.key)"
        >
          {{ f.label }}
          <span class="ml-1 opacity-70">({{ countByField(f.key) }})</span>
        </button>
      </div>
      <p class="text-foreground/60 text-xs">
        {{ activeFilters.length === 0 ? '显示全部缺失任意字段的照片' : '显示同时缺失所选字段的照片' }}
      </p>
    </div>

    <!-- 结果列表 -->
    <div v-if="filtered.length > 0" class="space-y-3">
      <p class="text-foreground/80 text-sm">共 {{ filtered.length }} 张照片</p>
      <ul class="space-y-2 max-h-96 overflow-y-auto rounded-3xl border border-border bg-soft-clay p-4">
        <li
          v-for="item in filtered"
          :key="item.path"
          class="space-y-1 py-1 border-b border-border/40 last:border-0"
        >
          <div class="text-foreground text-xs break-all" :title="item.path">{{ item.path }}</div>
          <div class="flex flex-wrap gap-1">
            <span
              v-if="item.no_exif"
              class="px-2 py-0.5 rounded-full text-xs bg-interactive/20 text-interactive"
            >无 EXIF</span>
            <span
              v-for="key in item.missing"
              :key="key"
              class="px-2 py-0.5 rounded-full text-xs bg-primary/15 text-foreground/80"
            >{{ labelOf(key) }}</span>
          </div>
        </li>
      </ul>
    </div>

    <div v-else-if="allResults.length > 0 && filtered.length === 0" class="text-foreground/60 text-sm">
      当前筛选条件下无匹配照片。
    </div>

    <OutputBox :text="output" :is-error="outputError" />
  </div>
</template>

<script setup>
import { ref, computed, inject, onMounted, watch } from 'vue'
import PathField from '../components/PathField.vue'
import BaseButton from '../components/BaseButton.vue'
import OutputBox from '../components/OutputBox.vue'
import { useApi } from '../composables/useApi'
import { useChooseDir } from '../composables/useChooseDir'
import { useAppConfig } from '../composables/useAppConfig'

const browserCurrentPath = inject('browserCurrentPath', ref(''))
const { BASE: base } = useApi()
const { chooseDirectory } = useChooseDir()
const cfg = useAppConfig('exifcheck')

const path = ref(cfg.get('path'))
function useBrowserPath() {
  if (browserCurrentPath?.value) path.value = browserCurrentPath.value
}
onMounted(() => {
  if (!path.value && browserCurrentPath?.value) path.value = browserCurrentPath.value
})
watch(path, v => cfg.set('path', v))

const scanning = ref(false)
const progressCurrent = ref(0)
const progressTotal = ref(100)
const summary = ref('')
const allResults = ref([])
const fieldList = ref([])
const activeFilters = ref([])
const output = ref('')
const outputError = ref(false)

let abortController = null

const availableFields = computed(() => {
  const seen = new Set(allResults.value.flatMap((r) => r.missing))
  return fieldList.value.filter((f) => seen.has(f.key))
})

const filtered = computed(() => {
  if (activeFilters.value.length === 0) return allResults.value
  return allResults.value.filter((r) =>
    activeFilters.value.every((k) => r.missing.includes(k))
  )
})

function countByField(key) {
  return allResults.value.filter((r) => r.missing.includes(key)).length
}

function labelOf(key) {
  return fieldList.value.find((f) => f.key === key)?.label || key
}

function toggleFilter(key) {
  if (activeFilters.value.includes(key)) {
    activeFilters.value = activeFilters.value.filter((k) => k !== key)
  } else {
    activeFilters.value = [...activeFilters.value, key]
  }
}

async function onChooseDir() {
  const p = await chooseDirectory('选择目录（EXIF 检测）')
  if (p) path.value = p
}

function abortScan() {
  abortController?.abort()
  scanning.value = false
  summary.value = `已中止，已扫描 ${progressCurrent.value}/${progressTotal.value}`
}

function startScan() {
  if (!path.value.trim()) {
    summary.value = '请先选择要扫描的文件夹'
    return
  }
  abortController = new AbortController()
  scanning.value = true
  progressCurrent.value = 0
  progressTotal.value = 100
  summary.value = '扫描中… 0/?'
  allResults.value = []
  activeFilters.value = []
  output.value = ''
  outputError.value = false

  fetch(base + '/api/exif-check/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ paths: [path.value] }),
    signal: abortController.signal,
  })
    .then((res) => {
      if (!res.ok) return res.text().then((t) => Promise.reject(new Error(t || '请求失败')))
      return res.body.getReader()
    })
    .then((reader) => {
      const decoder = new TextDecoder()
      let buffer = ''
      function pump() {
        return reader.read().then(({ done, value }) => {
          if (done) {
            scanning.value = false
            return
          }
          buffer += decoder.decode(value, { stream: true })
          const lines = buffer.split('\n')
          buffer = lines.pop()
          for (const line of lines) {
            if (!line.trim()) continue
            try {
              const msg = JSON.parse(line)
              if (msg.type === 'progress') {
                progressCurrent.value = msg.current
                progressTotal.value = msg.total
                summary.value = `扫描中… ${msg.current}/${msg.total}`
              } else if (msg.type === 'result') {
                allResults.value = msg.result || []
                if (msg.fields) fieldList.value = msg.fields
                const n = allResults.value.length
                summary.value = n > 0
                  ? `扫描完成，共 ${msg.total ?? progressTotal.value} 张，其中 ${n} 张存在 EXIF 缺失`
                  : `扫描完成，共 ${msg.total ?? progressTotal.value} 张，EXIF 信息完整`
                scanning.value = false
              }
            } catch (_) {}
          }
          return pump()
        })
      }
      return pump()
    })
    .catch((e) => {
      if (e.name === 'AbortError') return
      output.value = e.message || String(e)
      outputError.value = true
      scanning.value = false
      summary.value = '扫描出错'
    })
}
</script>
