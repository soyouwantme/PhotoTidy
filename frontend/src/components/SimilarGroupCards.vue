<template>
  <div>
  <TransitionGroup tag="div" name="group-fade" class="relative space-y-3">
    <div
      v-for="(group, idx) in sortedGroups"
      :key="group[0]?.path || idx"
      :data-group-key="group[0]?.path || idx"
      class="relative rounded-xl border border-border bg-white p-3"
    >
      <!-- 保留/取消保留按钮（右上角） -->
      <button
        v-if="isIgnored && sortedGroupHashes[idx]"
        type="button"
        class="absolute top-2 right-2 z-10 flex items-center gap-1 rounded-md border border-border/50 bg-background/90 px-2 py-1 text-[11px] text-interactive hover:border-interactive hover:text-interactive transition-colors"
        title="取消保留，该组将重新出现在未处理列表中"
        @click.stop="emit('unignore-group', { hash: sortedGroupHashes[idx] })"
      >
        <Eye class="size-3" />
        取消保留
      </button>
      <button
        v-else-if="sortedGroupHashes[idx]"
        type="button"
        class="absolute top-2 right-2 z-10 flex items-center gap-1 rounded-md border border-border/50 bg-background/90 px-2 py-1 text-[11px] text-foreground/50 hover:border-border hover:text-foreground/80 transition-colors"
        title="标记为保留，后续扫描不再提示（组内成员增加时重新显示）"
        @click.stop="emit('ignore-group', { hash: sortedGroupHashes[idx], count: group.length })"
      >
        <EyeOff class="size-3" />
        保留
      </button>
      <!-- 共同字段：组内所有图片相同的数据统一显示在上方 -->
      <div
        v-if="someFieldIsCommon(groupCommons[idx])"
        class="mb-2 pb-1.5 border-b border-border/40 flex flex-wrap gap-x-4 gap-y-0.5 text-[11px] text-foreground/55"
      >
        <span v-if="groupCommons[idx].datetime !== undefined">
          <span class="text-foreground/35">时间</span>
          {{ groupCommons[idx].datetime || '无时间信息' }}
        </span>
        <span v-if="groupCommons[idx].file_size !== undefined">
          <span class="text-foreground/35">大小</span>
          {{ formatSize(groupCommons[idx].file_size) }}
        </span>
        <span v-if="groupCommons[idx].filename !== undefined">
          <span class="text-foreground/35">文件名</span>
          {{ groupCommons[idx].filename }}
        </span>
        <span v-if="groupCommons[idx].folder !== undefined">
          <span class="text-foreground/35">目录</span>
          {{ groupCommons[idx].folder || '根目录' }}
        </span>
      </div>
      <TransitionGroup tag="div" name="card-move" class="relative grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-2">
        <div
          v-for="(item, i) in group"
          :key="item.path || i"
          class="relative transition-all duration-300"
          :class="deletingSet.has(item.path) ? 'opacity-0 scale-95' : ''"
        >
          <div
            class="rounded-lg overflow-hidden border bg-soft-clay cursor-pointer select-none"
            :class="modelValue.includes(item.path) ? 'border-primary ring-2 ring-primary/40' : 'border-border'"
            @click="toggleSelected(item.path)"
          >
            <!-- 图片区域 -->
            <div class="aspect-square relative w-full bg-soft-clay overflow-hidden">
              <LazyImage
                v-if="!loadFailed[item.path]"
                :src="thumbUrl(item.path)"
                root-margin="80px"
                @error="markFailed(item.path)"
              />
              <div
                v-else
                class="absolute inset-0 flex items-center justify-center text-foreground/70 text-sm"
              >
                加载失败
              </div>
              <!-- 放大镜按钮（右下角） -->
              <button
                type="button"
                class="absolute bottom-1 right-1 z-10 rounded-md bg-black/40 p-1 text-white/90 hover:bg-black/60 transition-colors focus:outline-none"
                title="查看大图"
                @click.stop="openLightbox(item.path)"
              >
                <ZoomIn class="size-3.5" />
              </button>
              <!-- 已选中遮罩 -->
              <div
                v-if="modelValue.includes(item.path)"
                class="absolute inset-0 bg-primary/15 pointer-events-none"
              />
            </div>
            <!-- 信息区（仅展示差异字段） -->
            <div class="px-2 py-1 space-y-0.5">
              <p
                v-if="groupCommons[idx]?.datetime === undefined"
                class="text-xs inline-block"
                :class="groupMinDatetime(group) && item.datetime === groupMinDatetime(group) && groupHasDiffDatetime(group)
                  ? 'bg-green-500 text-white px-1 rounded' : 'text-foreground/80'"
              >{{ item.datetime || '无时间信息' }}</p>
              <p
                v-if="groupCommons[idx]?.filename === undefined"
                class="text-foreground/70 text-[11px] truncate"
                :title="item.path"
              >{{ displayName(item.path) }}</p>
              <p
                v-if="groupCommons[idx]?.file_size === undefined"
                class="text-[11px] inline-block"
                :class="item.file_size === groupMaxSize(group) && groupHasDiffSize(group)
                  ? 'bg-green-500 text-white px-1 rounded' : 'text-foreground/60'"
              >{{ formatSize(item.file_size) }}</p>
              <p
                v-if="groupCommons[idx]?.folder === undefined"
                class="text-foreground/50 text-[10px] leading-snug break-all line-clamp-1"
                :title="item.path"
              >{{ relativePath(item.path) }}</p>
              <!-- 大文件选中警告 -->
              <p
                v-if="selectedLargeFiles.has(item.path)"
                class="text-[10px] font-bold text-interactive bg-interactive/10 px-1.5 py-0.5 rounded mt-1"
              >
                警告：这是组内最大的文件，建议保留
              </p>
            </div>
          </div>
        </div>
      </TransitionGroup>
    </div>
  </TransitionGroup>
  <ImageViewerLightbox
    :visible="lightboxVisible"
    :items="lightboxItems"
    :start-index="lightboxIndex"
    @close="lightboxVisible = false"
    @delete="handleDelete"
    @show-info="handleShowInfo"
  />
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { ZoomIn, EyeOff, Eye } from 'lucide-vue-next'
import { useApi } from '../composables/useApi'
import LazyImage from './LazyImage.vue'
import ImageViewerLightbox from './ImageViewerLightbox.vue'

const props = defineProps({
  groups: { type: Array, default: () => [] },
  groupHashes: { type: Array, default: () => [] },
  groupLabel: { type: String, default: '组' },
  basePath: { type: String, default: '' },
  modelValue: { type: Array, default: () => [] },
  deletingPaths: { type: Array, default: () => [] },
  isIgnored: { type: Boolean, default: false },
})

const emit = defineEmits(['delete-one', 'show-info', 'update:modelValue', 'ignore-group', 'unignore-group'])

const { BASE } = useApi()
const loadFailed = ref({})
const lightboxVisible = ref(false)
const lightboxItems = ref([])
const lightboxIndex = ref(0)

const deletingSet = computed(() => new Set(props.deletingPaths))

// 计算选中的大文件路径（如果选中了组内最大的文件）
const selectedLargeFiles = computed(() => {
  const largeFiles = new Set()
  for (const group of sortedGroups.value) {
    const maxSize = Math.max(...group.map((it) => it.file_size || 0))
    const selectedInGroup = group.filter((it) => props.modelValue.includes(it.path))
    for (const item of selectedInGroup) {
      // 如果选中了组内最大的文件，且组内有大小差异
      if (item.file_size === maxSize && group.some((it) => (it.file_size || 0) < maxSize)) {
        largeFiles.add(item.path)
      }
    }
  }
  return largeFiles
})

// 对每组内的图片进行排序：文件大的在前，EXIF信息完整（有datetime）的在前
const sortedGroups = computed(() => {
  return props.groups.map((group) => {
    return [...group].sort((a, b) => {
      // 1. 文件大小降序（大的在前）
      const sizeA = a.file_size || 0
      const sizeB = b.file_size || 0
      if (sizeB !== sizeA) {
        return sizeB - sizeA
      }
      // 2. EXIF 信息完整度：有 datetime 的在前
      const hasDtA = !!a.datetime
      const hasDtB = !!b.datetime
      if (hasDtA !== hasDtB) {
        return hasDtA ? -1 : 1
      }
      return 0
    })
  })
})

// 排序后的 groupHashes 索引映射
const sortedGroupHashes = computed(() => {
  return props.groups.map((_, idx) => props.groupHashes[idx])
})

// 计算每组中各字段是否完全相同：undefined = 存在差异，其他值 = 所有图片相同
const groupCommons = computed(() =>
  sortedGroups.value.map((group) => {
    const datetimes = group.map((it) => it.datetime || '')
    const filenames = group.map((it) => displayName(it.path))
    const sizes = group.map((it) => it.file_size ?? 0)
    const folders = group.map((it) => {
      const rel = relativePath(it.path)
      const lastSlash = Math.max(rel.lastIndexOf('/'), rel.lastIndexOf('\\'))
      return lastSlash >= 0 ? rel.slice(0, lastSlash) : ''
    })
    return {
      datetime: new Set(datetimes).size === 1 ? datetimes[0] : undefined,
      filename: new Set(filenames).size === 1 ? filenames[0] : undefined,
      file_size: new Set(sizes).size === 1 ? sizes[0] : undefined,
      folder: new Set(folders).size === 1 ? folders[0] : undefined,
    }
  })
)

function someFieldIsCommon(common) {
  if (!common) return false
  return (
    common.datetime !== undefined ||
    common.file_size !== undefined ||
    common.filename !== undefined ||
    common.folder !== undefined
  )
}

function markFailed(p) {
  loadFailed.value = { ...loadFailed.value, [p]: true }
}

function thumbUrl(path, size = 200) {
  if (!path) return ''
  return `${BASE}/api/thumbnail?path=${encodeURIComponent(path)}&size=${size}`
}

function previewUrl(path) {
  return thumbUrl(path, 1200)
}

// 组内对比辅助函数
function groupMaxSize(group) {
  return Math.max(...group.map((it) => it.file_size || 0))
}

function groupHasDiffSize(group) {
  const sizes = group.map((it) => it.file_size || 0)
  return new Set(sizes).size > 1
}

function groupMinDatetime(group) {
  const times = group.map((it) => it.datetime).filter(Boolean)
  if (!times.length) return null
  return times.reduce((min, t) => (t < min ? t : min))
}

function groupHasDiffDatetime(group) {
  const times = group.map((it) => it.datetime || '').filter(Boolean)
  return new Set(times).size > 1
}

function openLightbox(path) {
  const groupIndex = props.groups.findIndex((g) => Array.isArray(g) && g.some((it) => it.path === path))
  if (groupIndex === -1) {
    lightboxItems.value = [{ url: previewUrl(path), path }]
    lightboxIndex.value = 0
  } else {
    const group = props.groups[groupIndex]
    const items = group
      .filter((it) => it && it.path)
      .map((it) => ({ url: previewUrl(it.path), path: it.path, datetime: it.datetime || '' }))
    const idx = items.findIndex((it) => it.path === path)
    lightboxItems.value = items
    lightboxIndex.value = idx === -1 ? 0 : idx
  }
  lightboxVisible.value = true
}

function displayName(path) {
  if (!path) return ''
  return path.split(/[/\\]/).pop() || path
}

function relativePath(path) {
  if (!path) return ''
  const base = props.basePath
  if (base && path.startsWith(base)) {
    const rel = path.slice(base.length)
    return rel.startsWith('/') || rel.startsWith('\\') ? rel.slice(1) : rel
  }
  return path
}

function formatSize(bytes) {
  if (!bytes && bytes !== 0) return ''
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

function toggleSelected(path) {
  const idx = props.modelValue.indexOf(path)
  if (idx === -1) {
    emit('update:modelValue', [...props.modelValue, path])
  } else {
    emit('update:modelValue', props.modelValue.filter((p) => p !== path))
  }
}

function handleDelete(item) {
  if (!item || !item.path) return
  emit('delete-one', item)
}

watch(
  () => props.groups,
  (newGroups) => {
    if (!lightboxVisible.value) return
    const allPaths = new Set(newGroups.flatMap((g) => g.map((it) => it.path)))
    const newItems = lightboxItems.value.filter((it) => allPaths.has(it.path))
    if (newItems.length === 0) {
      lightboxVisible.value = false
    } else {
      lightboxItems.value = newItems
    }
  },
  { deep: true }
)

function handleShowInfo(item) {
  if (!item || !item.path) return
  emit('show-info', item)
}
</script>

<style scoped>
.group-fade-leave-active {
  transition: all 0.3s ease;
  position: absolute;
  left: 0;
  right: 0;
}
.group-fade-leave-to {
  opacity: 0;
  transform: scale(0.97);
}
.group-fade-move {
  transition: transform 0.3s ease;
}
.card-move-leave-active {
  position: absolute;
  pointer-events: none;
}
.card-move-move {
  transition: transform 0.3s ease;
}
</style>
