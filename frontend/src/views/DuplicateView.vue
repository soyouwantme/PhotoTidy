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
    <p class="text-foreground/70 text-sm">检测内容完全相同的图片（文件名、EXIF 时间可不同）。</p>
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
    <div class="result-section space-y-4">
      <h2 class="font-display font-semibold text-foreground text-lg mb-2">检测结果</h2>
      <div v-if="groups.length > 0" class="space-y-6">
        <!-- 上方：分组缩略图 -->
        <SimilarGroupCards
          :groups="displayedGroups"
          group-label="重复组"
          :base-path="path"
          @delete-one="deleteOneFromLightbox"
          @show-info="showInfoFromLightbox"
        />
        <div
          v-if="hasMoreGroups"
          ref="loadMoreSentinelRef"
          class="h-10 flex items-center justify-center text-foreground/50 text-xs"
        >
          滑动加载更多…
        </div>
        <p v-else-if="groups.length > groupBatch" class="text-center text-foreground/60 text-xs pt-1">
          已全部加载
        </p>

        <!-- 下方：路径列表与删除操作 -->
        <div v-if="flatImages.length" class="space-y-3">
          <h3 class="font-display font-semibold text-foreground text-base">文件列表</h3>
          <ul class="space-y-1 max-h-64 overflow-y-auto rounded-3xl border border-border bg-soft-clay/60 p-3">
            <li
              v-for="img in flatImages"
              :key="img.path"
              class="flex items-start gap-2 text-xs"
            >
              <input
                v-model="selectedPaths"
                :value="img.path"
                type="checkbox"
                class="mt-0.5 rounded border-border text-primary focus:ring-primary shrink-0"
              />
              <div class="flex-1 min-w-0">
                <div class="text-foreground/90 truncate" :title="img.path">
                  {{ img.path }}
                </div>
              </div>
            </li>
          </ul>
          <div class="flex flex-wrap gap-3">
            <BaseButton
              variant="secondary"
              :disabled="selectedPaths.length === 0"
              @click="deleteSelected"
            >
              删除选中重复
            </BaseButton>
            <BaseButton
              variant="danger"
              :disabled="flatImages.length === 0"
              @click="deleteAll"
            >
              删除全部重复
            </BaseButton>
          </div>
        </div>
      </div>
      <div
        v-else-if="!loading && hasFinalResult && groups.length === 0"
        class="rounded-3xl border border-border bg-soft-clay/50 p-8 text-center text-foreground/70"
      >
        暂无重复组。
      </div>
      <div
        v-else-if="!loading && !summary"
        class="rounded-3xl border border-border bg-soft-clay/50 p-8 text-center text-foreground/70"
      >
        选择目录并点击「扫描」后，重复组将显示于此。
      </div>
    </div>
    <OutputBox :text="output" :is-error="outputError" />
  </div>
</template>

<script setup>
import { ref, computed, inject, onMounted } from 'vue'
import PathField from '../components/PathField.vue'
import BaseButton from '../components/BaseButton.vue'
import OutputBox from '../components/OutputBox.vue'
import SimilarGroupCards from '../components/SimilarGroupCards.vue'
import { useApi } from '../composables/useApi'
import { useChooseDir } from '../composables/useChooseDir'
import { useIntersectionObserver } from '../composables/useIntersectionObserver'

const GROUP_BATCH = 15

const browserCurrentPath = inject('browserCurrentPath', ref(''))
const { api, BASE: base } = useApi()
const { chooseDirectory } = useChooseDir()

const path = ref('')
function useBrowserPath() {
  if (browserCurrentPath?.value) path.value = browserCurrentPath.value
}
onMounted(() => {
  if (!path.value && browserCurrentPath?.value) path.value = browserCurrentPath.value
})
const ignoreCache = ref(false)
const loading = ref(false)
const progressCurrent = ref(0)
const progressTotal = ref(100)
const summary = ref('')
const groups = ref([]) // [[{path, datetime}, ...], ...]
const hasFinalResult = ref(false)
const displayedGroupCount = ref(GROUP_BATCH)
const selectedPaths = ref([])
const output = ref('')
const outputError = ref(false)

const groupBatch = GROUP_BATCH
const displayedGroups = computed(() => groups.value.slice(0, displayedGroupCount.value))
const hasMoreGroups = computed(() => displayedGroupCount.value < groups.value.length)

const flatImages = computed(() => {
  const out = []
  for (const g of groups.value) {
    if (Array.isArray(g)) {
      for (const item of g) {
        if (item && item.path) out.push({ path: item.path })
      }
    }
  }
  return out
})

function loadMoreGroups() {
  displayedGroupCount.value = Math.min(displayedGroupCount.value + GROUP_BATCH, groups.value.length)
}

const { sentinelRef: loadMoreSentinelRef } = useIntersectionObserver(() => {
  if (hasMoreGroups.value && !loading.value) loadMoreGroups()
}, { rootMargin: '150px' })

async function onChooseDir() {
  const p = await chooseDirectory('选择目录（重复检测）')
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
  hasFinalResult.value = false
  output.value = ''
  outputError.value = false
  try {
    const res = await fetch(base + '/api/similar/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ paths: [path.value], threshold: 0, ignore_cache: ignoreCache.value }),
    })
    if (!res.ok) throw new Error(await res.text() || '请求失败')
    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    const applyResult = (data) => {
      const g = Array.isArray(data.groups) ? data.groups : []
      const total = g.reduce((s, gr) => s + (Array.isArray(gr) ? gr.length : 0), 0)
    summary.value = `共发现 ${g.length} 个重复组，涉及 ${total} 张图片`
      groups.value = g.slice()
      displayedGroupCount.value = Math.min(GROUP_BATCH, g.length)
    loading.value = false
    hasFinalResult.value = true
      progressCurrent.value = progressTotal.value
    }
    const processLine = (line) => {
      line = line.trim()
      if (!line) return
      try {
        const data = JSON.parse(line)
        if (data.type === 'progress') {
          summary.value = `已计算 ${data.current} / ${data.total}`
          progressTotal.value = data.total
          progressCurrent.value = data.current === data.total ? data.total - 1 : data.current
        } else if (data.type === 'comparing') {
          summary.value = '正在比对中，请稍候…'
        } else if (data.type === 'result') {
          applyResult(data)
        }
      } catch (_) {}
    }
    const read = async () => {
      const { value, done } = await reader.read()
      if (value) buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      lines.forEach(processLine)
      if (buffer.trim()) {
        try {
          const data = JSON.parse(buffer.trim())
          if (data.type === 'result') {
            applyResult(data)
            buffer = ''
          }
        } catch (_) {}
      }
      if (done) {
        if (buffer.trim()) processLine(buffer)
        if (!hasFinalResult.value) {
          loading.value = false
        }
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

async function deleteOneFromLightbox(item) {
  const p = item?.path
  if (!p) return
  if (!confirm(`确定将该重复文件移至回收站？\n\n${p}`)) return
  try {
    const data = await api('POST', '/api/verify/delete', { paths: [p] })
    const result = (data.result || [])[0]
    output.value = result
      ? `${result.path}: ${result.success ? '已移至回收站' : result.error || '删除失败'}`
      : '删除结果未知'
    outputError.value = !result || !result.success
    // 删除后重新扫描刷新结果
    runScan()
  } catch (e) {
    output.value = e?.message || String(e)
    outputError.value = true
  }
}

function showInfoFromLightbox(item) {
  if (!item || !item.path) return
  const lines = [
    `路径: ${item.path}`,
    item.datetime ? `时间: ${item.datetime}` : '',
  ].filter(Boolean)
  // 先用最简单的 alert 展示，后续可以换为专门的信息面板
  window.alert(lines.join('\n'))
}

async function deleteSelected() {
  const paths = selectedPaths.value
  if (!paths.length) {
    output.value = '请先勾选要删除的重复文件'
    outputError.value = true
    return
  }
  if (!confirm(`确定将选中的 ${paths.length} 个重复文件移至回收站？（可从回收站恢复）`)) return
  try {
    const data = await api('POST', '/api/verify/delete', { paths })
    const lines = (data.result || []).map((r) => `${r.path}: ${r.success ? '已移至回收站' : r.error}`)
    output.value = lines.join('\n')
    outputError.value = (data.result || []).some((r) => !r.success)
    // 重新扫描以刷新结果
    runScan()
  } catch (e) {
    output.value = e.message || String(e)
    outputError.value = true
  }
}

async function deleteAll() {
  const paths = flatImages.value.map((i) => i.path)
  if (!paths.length) return
  if (!confirm(`确定将全部 ${paths.length} 个重复文件移至回收站？（可从回收站恢复）`)) return
  try {
    const data = await api('POST', '/api/verify/delete', { paths })
    const lines = (data.result || []).map((r) => `${r.path}: ${r.success ? '已移至回收站' : r.error}`)
    output.value = lines.join('\n')
    outputError.value = (data.result || []).some((r) => !r.success)
    runScan()
  } catch (e) {
    output.value = e.message || String(e)
    outputError.value = true
  }
}
</script>
