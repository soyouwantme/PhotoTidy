<template>
  <div class="space-y-12">
    <div
      v-for="(group, idx) in groups"
      :key="idx"
      class="rounded-3xl border border-border bg-white shadow-soft p-6 transition-all duration-500 hover:shadow-soft-md"
    >
      <h3 class="font-display font-semibold text-foreground text-lg mb-4">
        {{ groupLabel }} {{ idx + 1 }}（{{ group.length }} 张）
      </h3>
      <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-6">
        <div
          v-for="(item, i) in group"
          :key="i"
          class="rounded-2xl overflow-hidden border border-border bg-soft-clay transition-all duration-500 hover:-translate-y-1 hover:shadow-soft"
        >
          <button
            type="button"
            class="aspect-square relative w-full bg-soft-clay overflow-hidden cursor-zoom-in focus:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-inset"
            @click="openLightbox(item.path)"
          >
            <LazyImage
              v-if="!loadFailed[item.path]"
              :src="thumbUrl(item.path)"
              root-margin="80px"
              @error="markFailed(item.path)"
            />
            <div
              v-else
              class="similar-load-fail absolute inset-0 flex items-center justify-center text-foreground/70 text-sm"
            >
              加载失败
            </div>
          </button>
          <div class="p-3 space-y-1">
            <p class="text-foreground/90 text-sm font-medium">{{ item.datetime || '无时间信息' }}</p>
            <p class="text-foreground/70 text-xs truncate" :title="item.path">{{ displayName(item.path) }}</p>
            <p class="text-foreground/60 text-xs">{{ formatSize(item.file_size) }}</p>
            <!-- 路径：去掉用户选择的文件夹前缀 -->
            <p
              class="text-foreground/60 text-[11px] leading-snug break-all line-clamp-2"
              :title="item.path"
            >
              {{ relativePath(item.path) }}
            </p>
          </div>
        </div>
      </div>
    </div>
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
import { ref } from 'vue'
import { useApi } from '../composables/useApi'
import LazyImage from './LazyImage.vue'
import ImageViewerLightbox from './ImageViewerLightbox.vue'

const props = defineProps({
  groups: { type: Array, default: () => [] },
  groupLabel: { type: String, default: '组' },
  basePath: { type: String, default: '' },
})

const emit = defineEmits(['delete-one', 'show-info'])

const { BASE } = useApi()
const loadFailed = ref({})
const lightboxVisible = ref(false)
const lightboxItems = ref([])
const lightboxIndex = ref(0)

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

function openLightbox(path) {
  // 以当前所在分组为一个浏览集合，支持左右翻页
  // 找到包含该路径的分组及索引
  const groupIndex = props.groups.findIndex((g) => Array.isArray(g) && g.some((it) => it.path === path))
  if (groupIndex === -1) {
    lightboxItems.value = [{ url: previewUrl(path), path }]
    lightboxIndex.value = 0
  } else {
    const group = props.groups[groupIndex]
    const items = group
      .filter((it) => it && it.path)
      .map((it) => ({
        url: previewUrl(it.path),
        path: it.path,
        datetime: it.datetime || '',
      }))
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

function handleDelete(item) {
  if (!item || !item.path) return
  emit('delete-one', item)
}

function handleShowInfo(item) {
  if (!item || !item.path) return
  emit('show-info', item)
}
</script>
