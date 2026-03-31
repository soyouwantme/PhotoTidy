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
      <p v-if="timing" class="text-foreground/50 text-xs font-mono">
        哈希 {{ timing.hashing }}s · 比对 {{ timing.grouping }}s · 元数据 {{ timing.meta }}s · 合计 {{ timing.total }}s
      </p>
    </div>
    <!-- 检测结果：分批展示 + 懒加载缩略图 -->
    <div v-if="hasFinalResult || groups.length > 0" class="result-section space-y-4">
      <!-- Tab 切换 -->
      <div class="sticky top-0 z-20 bg-background py-2 space-y-3">
        <div class="flex items-center justify-between">
          <h2 class="font-display font-semibold text-foreground text-lg">检测结果</h2>
          <BaseButton
            v-if="selectedPaths.length > 0 && activeTab === 'pending'"
            variant="secondary"
            @click="deleteSelected"
          >
            删除选中 {{ selectedPaths.length }} 张
          </BaseButton>
        </div>
        <div class="flex gap-1 p-1 bg-soft-clay rounded-lg">
          <button
            type="button"
            class="flex-1 px-4 py-2 text-sm font-medium rounded-md transition-colors"
            :class="activeTab === 'pending' ? 'bg-white text-foreground shadow-sm' : 'text-foreground/60 hover:text-foreground'"
            @click="activeTab = 'pending'"
          >
            未处理
            <span v-if="groups.length > 0" class="ml-1 text-xs text-foreground/50">({{ groups.length }})</span>
          </button>
          <button
            type="button"
            class="flex-1 px-4 py-2 text-sm font-medium rounded-md transition-colors"
            :class="activeTab === 'ignored' ? 'bg-white text-foreground shadow-sm' : 'text-foreground/60 hover:text-foreground'"
            @click="switchToIgnoredTab"
          >
            已保留
            <span v-if="ignoredGroups.length > 0" class="ml-1 text-xs text-foreground/50">({{ ignoredGroups.length }})</span>
          </button>
        </div>
      </div>

      <!-- 未处理 Tab -->
      <div v-if="activeTab === 'pending'" class="space-y-6">
        <div v-if="groups.length > 0" class="space-y-6">
          <SimilarGroupCards
            v-model="selectedPaths"
            :groups="displayedGroups"
            :group-hashes="displayedGroupHashes"
            :deleting-paths="deletingPaths"
            group-label="重复组"
            :base-path="path"
            @delete-one="deleteOneFromLightbox"
            @show-info="showInfoFromLightbox"
            @ignore-group="ignoreGroup"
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
        </div>
        <div
          v-else
          class="rounded-3xl border border-border bg-soft-clay/50 p-8 text-center text-foreground/70"
        >
          暂无重复组。
        </div>
      </div>

      <!-- 已保留 Tab -->
      <div v-else-if="activeTab === 'ignored'" class="space-y-6">
        <div v-if="loadingIgnored" class="text-center text-foreground/60 py-8">
          加载中…
        </div>
        <div v-else-if="ignoredGroups.length > 0" class="space-y-6">
          <SimilarGroupCards
            v-model="ignoredSelectedPaths"
            :groups="displayedIgnoredGroups"
            :group-hashes="displayedIgnoredGroupHashes"
            group-label="已保留组"
            :base-path="path"
            :is-ignored="true"
            @show-info="showInfoFromLightbox"
            @unignore-group="unignoreGroup"
          />
          <div
            v-if="hasMoreIgnoredGroups"
            ref="loadMoreIgnoredSentinelRef"
            class="h-10 flex items-center justify-center text-foreground/50 text-xs"
          >
            滑动加载更多…
          </div>
          <p v-else-if="ignoredGroups.length > groupBatch" class="text-center text-foreground/60 text-xs pt-1">
            已全部加载
          </p>
        </div>
        <div
          v-else
          class="rounded-3xl border border-border bg-soft-clay/50 p-8 text-center text-foreground/70"
        >
          暂无已保留的重复组。
        </div>
      </div>
    </div>
    <div
      v-else-if="!loading && !summary"
      class="rounded-3xl border border-border bg-soft-clay/50 p-8 text-center text-foreground/70"
    >
      选择目录并点击「扫描」后，重复组将显示于此。
    </div>
    <OutputBox :text="output" :is-error="outputError" />

    <!-- 删除中遮罩 -->
    <Teleport to="body">
      <div
        v-if="isDeleting"
        class="fixed inset-0 z-50 flex flex-col items-center justify-center bg-black/60"
      >
        <div class="animate-spin rounded-full h-12 w-12 border-4 border-primary border-t-transparent mb-4"></div>
        <p class="text-white text-lg font-medium">正在删除中...</p>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, computed, inject, onMounted, nextTick } from 'vue'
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
const groupHashes = ref([]) // group_hashes 与 groups 平行
const hasFinalResult = ref(false)
const displayedGroupCount = ref(GROUP_BATCH)
const selectedPaths = ref([])
const deletingPaths = ref([])
const output = ref('')
const outputError = ref(false)
const timing = ref(null)
const isDeleting = ref(false)

// Tab 状态
const activeTab = ref('pending') // 'pending' | 'ignored'

// 已保留组相关状态
const ignoredGroups = ref([])
const ignoredGroupHashes = ref([])
const ignoredSelectedPaths = ref([])
const loadingIgnored = ref(false)
const displayedIgnoredGroupCount = ref(GROUP_BATCH)

const displayedIgnoredGroups = computed(() => ignoredGroups.value.slice(0, displayedIgnoredGroupCount.value))
const displayedIgnoredGroupHashes = computed(() => ignoredGroupHashes.value.slice(0, displayedIgnoredGroupCount.value))
const hasMoreIgnoredGroups = computed(() => displayedIgnoredGroupCount.value < ignoredGroups.value.length)

function loadMoreIgnoredGroups() {
  displayedIgnoredGroupCount.value = Math.min(displayedIgnoredGroupCount.value + GROUP_BATCH, ignoredGroups.value.length)
}

const { sentinelRef: loadMoreIgnoredSentinelRef } = useIntersectionObserver(() => {
  if (hasMoreIgnoredGroups.value && !loadingIgnored.value) loadMoreIgnoredGroups()
}, { rootMargin: '150px' })

// 切换到已保留 Tab
async function switchToIgnoredTab() {
  activeTab.value = 'ignored'
  if (ignoredGroups.value.length === 0) {
    await loadIgnoredGroups()
  }
}

// 加载已保留组列表
async function loadIgnoredGroups() {
  loadingIgnored.value = true
  try {
    const data = await api('GET', '/api/similar/ignored')
    ignoredGroups.value = data.groups || []
    ignoredGroupHashes.value = data.group_hashes || []
    displayedIgnoredGroupCount.value = Math.min(GROUP_BATCH, ignoredGroups.value.length)
  } catch (e) {
    console.error('加载已保留组失败:', e)
    output.value = '加载已保留组失败'
    outputError.value = true
  } finally {
    loadingIgnored.value = false
  }
}

const groupBatch = GROUP_BATCH
const displayedGroups = computed(() => groups.value.slice(0, displayedGroupCount.value))
const displayedGroupHashes = computed(() => groupHashes.value.slice(0, displayedGroupCount.value))
const hasMoreGroups = computed(() => displayedGroupCount.value < groups.value.length)


function loadMoreGroups() {
  displayedGroupCount.value = Math.min(displayedGroupCount.value + GROUP_BATCH, groups.value.length)
}

const { sentinelRef: loadMoreSentinelRef } = useIntersectionObserver(() => {
  if (hasMoreGroups.value && !loading.value) loadMoreGroups()
}, { rootMargin: '150px' })

function findScrollAnchorKey(scrollEl) {
  if (!scrollEl) return null
  const containerTop = scrollEl.getBoundingClientRect().top
  const cards = scrollEl.querySelectorAll('[data-group-key]')
  for (const el of cards) {
    if (el.getBoundingClientRect().top >= containerTop) return el.dataset.groupKey
  }
  return null
}

function getGroupOffset(key, scrollEl) {
  if (!key || !scrollEl) return null
  const containerTop = scrollEl.getBoundingClientRect().top
  const cards = scrollEl.querySelectorAll('[data-group-key]')
  for (const el of cards) {
    if (el.dataset.groupKey === key) {
      return el.getBoundingClientRect().top - containerTop + scrollEl.scrollTop
    }
  }
  return null
}

async function restoreScroll(scrollEl, anchorKey, beforeOffset, nextUndeletedKey = null) {
  if (!scrollEl) return
  await nextTick()
  if (nextUndeletedKey) {
    const offset = getGroupOffset(nextUndeletedKey, scrollEl)
    if (offset !== null) scrollEl.scrollTo({ top: offset, behavior: 'smooth' })
    return
  }
  if (anchorKey === null || beforeOffset === null) return
  const afterOffset = getGroupOffset(anchorKey, scrollEl)
  if (afterOffset !== null) scrollEl.scrollTop += afterOffset - beforeOffset
}

function findNextUndeletedKey(anchorKey, deletedPaths, allGroups) {
  let atAnchor = false
  for (const g of allGroups) {
    if (!atAnchor) {
      if (g[0]?.path === anchorKey) atAnchor = true
      else continue
    }
    if (g.filter((img) => !deletedPaths.has(img.path)).length >= 2) return g[0]?.path || null
  }
  return null
}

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
  groupHashes.value = []
  hasFinalResult.value = false
  output.value = ''
  outputError.value = false
  timing.value = null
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
      groupHashes.value = Array.isArray(data.group_hashes) ? data.group_hashes.slice() : []
      displayedGroupCount.value = Math.min(GROUP_BATCH, g.length)
      loading.value = false
      hasFinalResult.value = true
      progressCurrent.value = progressTotal.value
      timing.value = data.timing || null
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
  isDeleting.value = true
  const scrollEl = document.querySelector('main')
  const anchorKey = findScrollAnchorKey(scrollEl)
  const beforeOffset = getGroupOffset(anchorKey, scrollEl)
  try {
    const data = await api('POST', '/api/verify/delete', { paths: [p] })
    const result = (data.result || [])[0]
    output.value = result
      ? `${result.path}: ${result.success ? '已移至回收站' : result.error || '删除失败'}`
      : '删除结果未知'
    outputError.value = !result || !result.success
    if (result?.success) {
      const anchorGroup = groups.value.find((g) => g[0]?.path === anchorKey)
      const anchorWillBeRemoved = anchorGroup
        ? anchorGroup.filter((img) => img.path !== p).length < 2
        : false
      const nextUndeletedKey = anchorWillBeRemoved
        ? findNextUndeletedKey(anchorKey, new Set([p]), groups.value)
        : null
      deletingPaths.value = [p]
      await new Promise((r) => setTimeout(r, 350))
      const newGroups = []
      const newHashes = []
      groups.value.forEach((g, i) => {
        const filtered = g.filter((img) => img.path !== p)
        if (filtered.length > 1) { newGroups.push(filtered); newHashes.push(groupHashes.value[i] ?? null) }
      })
      groups.value = newGroups
      groupHashes.value = newHashes
      selectedPaths.value = selectedPaths.value.filter((sp) => sp !== p)
      deletingPaths.value = []
      setTimeout(() => restoreScroll(scrollEl, anchorKey, beforeOffset, nextUndeletedKey), 350)
    }
  } catch (e) {
    output.value = e?.message || String(e)
    outputError.value = true
  } finally {
    isDeleting.value = false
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

async function ignoreGroup({ hash, count }) {
  const scrollEl = document.querySelector('main')
  const anchorKey = findScrollAnchorKey(scrollEl)
  const beforeOffset = getGroupOffset(anchorKey, scrollEl)

  const anchorIdx = groups.value.findIndex((g) => g[0]?.path === anchorKey)
  let nextKey = null
  if (anchorIdx !== -1 && groupHashes.value[anchorIdx] === hash) {
    for (let i = anchorIdx + 1; i < groups.value.length; i++) {
      if (groupHashes.value[i] !== hash) {
        nextKey = groups.value[i][0]?.path || null
        break
      }
    }
  }

  // 找到当前组的所有 items
  const idx = groupHashes.value.indexOf(hash)
  const items = idx !== -1 ? groups.value[idx] : []

  if (idx !== -1) {
    groups.value = groups.value.filter((_, i) => i !== idx)
    groupHashes.value = groupHashes.value.filter((_, i) => i !== idx)
  }

  setTimeout(() => restoreScroll(scrollEl, anchorKey, beforeOffset, nextKey), 350)
  try {
    await api('POST', '/api/similar/ignore', { hash, count, items })
  } catch (e) {
    console.error('保留组失败:', e)
  }
}

async function unignoreGroup({ hash }) {
  try {
    const data = await api('POST', '/api/similar/unignore', { hash })
    if (data.ok) {
      // 从已保留组列表中移除
      const idx = ignoredGroupHashes.value.indexOf(hash)
      if (idx !== -1) {
        ignoredGroups.value = ignoredGroups.value.filter((_, i) => i !== idx)
        ignoredGroupHashes.value = ignoredGroupHashes.value.filter((_, i) => i !== idx)
      }
      output.value = '已取消保留，该组将在下次扫描时重新显示'
      outputError.value = false
    } else {
      output.value = data.message || '取消保留失败'
      outputError.value = true
    }
  } catch (e) {
    output.value = e?.message || '取消保留失败'
    outputError.value = true
  }
}

async function deleteSelected() {
  const paths = selectedPaths.value
  if (!paths.length) {
    output.value = '请先勾选要删除的重复文件'
    outputError.value = true
    return
  }
  if (!confirm(`确定将选中的 ${paths.length} 个重复文件移至回收站？（可从回收站恢复）`)) return
  isDeleting.value = true
  const scrollEl = document.querySelector('main')
  const anchorKey = findScrollAnchorKey(scrollEl)
  const beforeOffset = getGroupOffset(anchorKey, scrollEl)
  try {
    const data = await api('POST', '/api/verify/delete', { paths })
    const lines = (data.result || []).map((r) => `${r.path}: ${r.success ? '已移至回收站' : r.error}`)
    output.value = lines.join('\n')
    outputError.value = (data.result || []).some((r) => !r.success)
    const deletedPaths = new Set((data.result || []).filter((r) => r.success).map((r) => r.path))
    if (deletedPaths.size > 0) {
      const anchorGroup = groups.value.find((g) => g[0]?.path === anchorKey)
      const anchorWillBeRemoved = anchorGroup
        ? anchorGroup.filter((img) => !deletedPaths.has(img.path)).length < 2
        : false
      const nextUndeletedKey = anchorWillBeRemoved
        ? findNextUndeletedKey(anchorKey, deletedPaths, groups.value)
        : null
      deletingPaths.value = [...deletedPaths]
      await new Promise((r) => setTimeout(r, 350))
      const newGroups = []
      const newHashes = []
      groups.value.forEach((g, i) => {
        const filtered = g.filter((img) => !deletedPaths.has(img.path))
        if (filtered.length > 1) { newGroups.push(filtered); newHashes.push(groupHashes.value[i] ?? null) }
      })
      groups.value = newGroups
      groupHashes.value = newHashes
      selectedPaths.value = selectedPaths.value.filter((p) => !deletedPaths.has(p))
      deletingPaths.value = []
      setTimeout(() => restoreScroll(scrollEl, anchorKey, beforeOffset, nextUndeletedKey), 350)
    }
  } catch (e) {
    output.value = e.message || String(e)
    outputError.value = true
  } finally {
    isDeleting.value = false
  }
}
</script>
