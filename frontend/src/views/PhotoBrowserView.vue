<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-center gap-4">
      <BaseButton v-if="!rootPath" @click="chooseRoot">
        <FolderOpen class="size-4" />
        选择照片根目录
      </BaseButton>
      <p v-else class="text-foreground/80 text-sm truncate max-w-md" :title="rootPath">
        根目录：{{ rootPath }}
      </p>
      <BaseButton v-if="rootPath" variant="secondary" @click="chooseRoot">
        更换根目录
      </BaseButton>
    </div>

    <div v-if="rootPath" class="space-y-4">
      <!-- 面包屑 -->
      <nav class="flex flex-wrap items-center gap-2 text-sm">
        <button
          type="button"
          class="text-primary hover:underline"
          @click="navigateTo(rootPath)"
        >
          {{ rootName }}
        </button>
        <template v-for="(part, i) in breadcrumbParts" :key="i">
          <span class="text-foreground/50">/</span>
          <button
            type="button"
            class="text-foreground/90 hover:underline truncate max-w-[120px]"
            @click="navigateTo(breadcrumbPaths[i])"
          >
            {{ part }}
          </button>
        </template>
      </nav>

      <!-- 加载中 / 错误 -->
      <p v-if="loading" class="text-foreground/70">加载中…</p>
      <p v-else-if="error" class="text-interactive">{{ error }}</p>

      <!-- 文件夹 + 图片 -->
      <div v-else class="space-y-6">
        <div v-if="folders.length > 0">
          <h3 class="font-display font-semibold text-foreground mb-3">文件夹</h3>
          <div class="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 gap-3">
            <button
              v-for="f in folders"
              :key="f.path"
              type="button"
              class="flex flex-col items-center gap-2 p-4 rounded-2xl border border-border bg-soft-clay hover:bg-primary/10 transition-colors text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-primary"
              @click="navigateTo(f.path)"
            >
              <Folder class="size-8 text-primary shrink-0" />
              <span class="text-sm text-foreground truncate w-full">{{ f.name }}</span>
            </button>
          </div>
        </div>
        <div v-if="images.length > 0">
          <h3 class="font-display font-semibold text-foreground mb-3">照片（{{ images.length }} 张）</h3>
          <div class="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-5 lg:grid-cols-6 gap-4">
            <div
              v-for="img in images"
              :key="img.path"
              class="rounded-2xl overflow-hidden border border-border bg-soft-clay hover:shadow-soft transition-all"
            >
              <button
                type="button"
                class="block w-full aspect-square overflow-hidden cursor-zoom-in focus:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                @click="openLightbox(img.path)"
              >
                <LazyImage
                  :src="thumbUrl(img.path)"
                  root-margin="100px"
                />
              </button>
              <div class="p-2 truncate text-xs text-foreground/80" :title="img.path">{{ img.name }}</div>
              <div v-if="img.datetime" class="px-2 pb-2 text-xs text-foreground/60">{{ img.datetime }}</div>
            </div>
          </div>
        </div>
        <p v-if="!loading && !error && folders.length === 0 && images.length === 0" class="text-foreground/60 text-sm">
          此文件夹为空
        </p>
      </div>
    </div>

    <p v-else class="text-foreground/60 text-sm">
      选择根目录后，可按文件夹浏览照片；其他功能将基于当前浏览目录或其中子目录。
    </p>

    <ImageLightbox
      :visible="lightboxVisible"
      :image-url="lightboxImageUrl"
      @close="lightboxVisible = false"
    />
  </div>
</template>

<script setup>
import { ref, computed, inject } from 'vue'
import { FolderOpen, Folder } from 'lucide-vue-next'
import BaseButton from '../components/BaseButton.vue'
import LazyImage from '../components/LazyImage.vue'
import ImageLightbox from '../components/ImageLightbox.vue'
import { useApi } from '../composables/useApi'
import { useChooseDir } from '../composables/useChooseDir'

const { BASE } = useApi()
const { chooseDirectory } = useChooseDir()

const browserRootPath = inject('browserRootPath')
const browserCurrentPath = inject('browserCurrentPath')

const rootPath = ref('')
const currentPath = ref('')
const folders = ref([])
const images = ref([])
const loading = ref(false)
const error = ref('')
const lightboxVisible = ref(false)
const lightboxImageUrl = ref('')

const rootName = computed(() => {
  if (!rootPath.value) return '根目录'
  const parts = rootPath.value.replace(/\\/g, '/').split('/').filter(Boolean)
  return parts[parts.length - 1] || rootPath.value
})

const breadcrumbParts = computed(() => {
  if (!rootPath.value || !currentPath.value || currentPath.value === rootPath.value) return []
  const root = rootPath.value.replace(/\\/g, '/').replace(/\/$/, '') + '/'
  const cur = currentPath.value.replace(/\\/g, '/')
  if (!cur.startsWith(root)) return []
  const rel = cur.slice(root.length)
  return rel.split('/').filter(Boolean)
})

const breadcrumbPaths = computed(() => {
  const parts = breadcrumbParts.value
  if (!rootPath.value || parts.length === 0) return []
  const root = rootPath.value.replace(/\\/g, '/').replace(/\/$/, '')
  const out = []
  let acc = root
  for (const p of parts) {
    acc = acc + '/' + p
    out.push(acc)
  }
  return out
})

function thumbUrl(path, size = 200) {
  if (!path) return ''
  return `${BASE}/api/thumbnail?path=${encodeURIComponent(path)}&size=${size}`
}

function previewUrl(path) {
  return thumbUrl(path, 1200)
}

async function chooseRoot() {
  const p = await chooseDirectory('选择照片根目录')
  if (p) {
    rootPath.value = p
    navigateTo(p)
    if (browserRootPath) browserRootPath.value = p
    if (browserCurrentPath) browserCurrentPath.value = p
  }
}

function navigateTo(path) {
  currentPath.value = path
  if (browserCurrentPath) browserCurrentPath.value = path
  loadDir(path)
}

async function loadDir(path) {
  loading.value = true
  error.value = ''
  try {
    const url = `${BASE}/api/browse?path=${encodeURIComponent(path)}`
    const res = await fetch(url)
    const data = await res.json()
    if (!res.ok) {
      error.value = data.error || '加载失败'
      folders.value = []
      images.value = []
      return
    }
    folders.value = data.folders || []
    images.value = data.images || []
  } catch (e) {
    error.value = e.message || String(e)
    folders.value = []
    images.value = []
  } finally {
    loading.value = false
  }
}

function openLightbox(path) {
  lightboxImageUrl.value = previewUrl(path)
  lightboxVisible.value = true
}
</script>
