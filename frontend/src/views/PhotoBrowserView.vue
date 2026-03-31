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
      <BaseButton
        v-if="rootPath"
        variant="secondary"
        :class="{ 'bg-primary/20': showExifPanel }"
        @click="toggleExifPanel"
      >
        <PanelRightOpen v-if="!showExifPanel" class="size-4" />
        <PanelRightClose v-else class="size-4" />
        {{ showExifPanel ? '隐藏详情' : '显示详情' }}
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

      <!-- 分栏布局 -->
      <div v-else class="flex gap-4" :class="{ 'flex-col lg:flex-row': showExifPanel }">
        <!-- 左侧：文件夹 + 图片 -->
        <div class="flex-1 min-w-0 space-y-6" :class="{ 'lg:max-w-[calc(100%-420px)]': showExifPanel }">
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
            <div class="grid grid-cols-3 sm:grid-cols-4 md:grid-cols-5 gap-4">
              <div
                v-for="img in images"
                :key="img.path"
                class="rounded-2xl overflow-hidden border transition-all"
                :class="selectedImage === img.path ? 'border-primary ring-2 ring-primary/30' : 'border-border hover:shadow-soft'"
              >
                <button
                  type="button"
                  class="block w-full aspect-square overflow-hidden cursor-zoom-in focus:outline-none"
                  @click="selectImage(img.path)"
                  @dblclick="openLightbox(img.path)"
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

        <!-- 右侧：EXIF 编辑器 -->
        <Transition name="slide">
          <div v-if="showExifPanel" class="w-full lg:w-[400px] shrink-0 h-[calc(100vh-280px)] min-h-[500px]">
            <ExifEditor
              v-if="selectedImage"
              :image-path="selectedImage"
              @close="showExifPanel = false"
              @saved="onExifSaved"
            />
            <div v-else class="h-full flex items-center justify-center bg-soft-clay/30 rounded-xl border border-border">
              <div class="text-center text-foreground/50">
                <ImageIcon class="size-12 mx-auto mb-3 opacity-50" />
                <p class="text-sm">点击左侧图片查看详情</p>
              </div>
            </div>
          </div>
        </Transition>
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
import { FolderOpen, Folder, PanelRightOpen, PanelRightClose, Image as ImageIcon } from 'lucide-vue-next'
import BaseButton from '../components/BaseButton.vue'
import LazyImage from '../components/LazyImage.vue'
import ImageLightbox from '../components/ImageLightbox.vue'
import ExifEditor from '../components/ExifEditor.vue'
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
const selectedImage = ref('')
const showExifPanel = ref(false)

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
  // 切换目录时清空选中
  selectedImage.value = ''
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

function selectImage(path) {
  selectedImage.value = path
  if (!showExifPanel.value) {
    showExifPanel.value = true
  }
}

function toggleExifPanel() {
  showExifPanel.value = !showExifPanel.value
}

function openLightbox(path) {
  lightboxImageUrl.value = thumbUrl(path, 1200)
  lightboxVisible.value = true
}

function onExifSaved() {
  // EXIF 保存成功后刷新图片列表
  if (currentPath.value) {
    loadDir(currentPath.value)
  }
}
</script>

<style scoped>
.slide-enter-active,
.slide-leave-active {
  transition: all 0.3s ease;
}

.slide-enter-from,
.slide-leave-to {
  opacity: 0;
  transform: translateX(20px);
}
</style>
