<template>
  <div class="h-screen bg-background text-foreground flex overflow-hidden">
    <!-- Paper grain overlay -->
    <div class="paper-grain" aria-hidden="true" />

    <!-- 左侧功能入口：两级菜单 -->
    <aside
      class="relative z-10 w-56 shrink-0 border-r border-border bg-soft-clay/50 flex flex-col"
      role="navigation"
      aria-label="功能菜单"
    >
      <header class="p-5 border-b border-border">
        <h1 class="font-display font-semibold text-xl text-foreground tracking-tight">
          照片整理工具
        </h1>
      </header>
      <nav class="flex-1 overflow-y-auto py-3">
        <div
          v-for="group in menuGroups"
          :key="group.label"
          class="mb-1"
        >
          <button
            type="button"
            class="sidebar-group-btn w-full flex items-center justify-between gap-2 px-4 py-2.5 text-left text-sm font-medium text-foreground hover:bg-primary/10 transition-colors duration-300"
            :aria-expanded="openGroupIds.includes(group.label)"
            :aria-controls="`menu-${group.id}`"
            @click="toggleGroup(group.label)"
          >
            <span>{{ group.label }}</span>
            <ChevronDown
              class="size-4 shrink-0 transition-transform duration-300"
              :class="openGroupIds.includes(group.label) ? 'rotate-180' : ''"
            />
          </button>
          <div
            :id="`menu-${group.id}`"
            class="overflow-hidden transition-all duration-300 ease-out"
            :class="openGroupIds.includes(group.label) ? 'max-h-96' : 'max-h-0'"
          >
            <button
              v-for="item in group.children"
              :key="item.id"
              type="button"
              class="sidebar-item w-full text-left px-4 py-2 pl-7 text-sm text-foreground/90 hover:bg-primary/10 hover:text-foreground transition-colors border-l-2"
              :class="activeTab === item.id ? 'sidebar-item-active bg-primary/15 text-foreground border-primary' : 'border-transparent'"
              @click="setActive(item.id)"
            >
              {{ item.label }}
            </button>
          </div>
        </div>
      </nav>
    </aside>

    <!-- 右侧内容区 -->
    <main
      class="relative z-0 flex-1 min-w-0 overflow-auto"
      role="main"
    >
      <div class="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8 md:py-12">
        <section
          v-show="activeTab === 'browser'"
          id="panel-browser"
          class="panel"
          role="tabpanel"
        >
          <PhotoBrowserView />
        </section>
        <section
          v-show="activeTab === 'fix-time'"
          id="panel-fix-time"
          class="panel"
          role="tabpanel"
        >
          <FixTimeView />
        </section>
        <section
          v-show="activeTab === 'rename'"
          id="panel-rename"
          class="panel"
          role="tabpanel"
        >
          <RenameView />
        </section>
        <section
          v-show="activeTab === 'verify'"
          id="panel-verify"
          class="panel"
          role="tabpanel"
        >
          <VerifyView />
        </section>
        <section
          v-show="activeTab === 'blur'"
          id="panel-blur"
          class="panel"
          role="tabpanel"
        >
          <BlurView />
        </section>
        <section
          v-show="activeTab === 'duplicate'"
          id="panel-duplicate"
          class="panel"
          role="tabpanel"
        >
          <DuplicateView />
        </section>
        <section
          v-show="activeTab === 'similar'"
          id="panel-similar"
          class="panel"
          role="tabpanel"
        >
          <SimilarView />
        </section>
        <section
          v-show="activeTab === 'exif-check'"
          id="panel-exif-check"
          class="panel"
          role="tabpanel"
        >
          <ExifCheckView />
        </section>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, provide, onMounted, onBeforeUnmount } from 'vue'
import { ChevronDown } from 'lucide-vue-next'
import PhotoBrowserView from './views/PhotoBrowserView.vue'
import FixTimeView from './views/FixTimeView.vue'
import RenameView from './views/RenameView.vue'
import VerifyView from './views/VerifyView.vue'
import BlurView from './views/BlurView.vue'
import DuplicateView from './views/DuplicateView.vue'
import SimilarView from './views/SimilarView.vue'
import ExifCheckView from './views/ExifCheckView.vue'

const browserRootPath = ref('')
const browserCurrentPath = ref('')
provide('browserRootPath', browserRootPath)
provide('browserCurrentPath', browserCurrentPath)

const menuGroups = [
  {
    id: 'browse',
    label: '浏览',
    children: [
      { id: 'browser', label: '照片浏览' },
    ],
  },
  {
    id: 'time',
    label: '时间与命名',
    children: [
      { id: 'fix-time', label: '修正时间' },
      { id: 'rename', label: '批量重命名' },
    ],
  },
  {
    id: 'quality',
    label: '照片质量',
    children: [
      { id: 'verify', label: '验证损坏' },
      { id: 'blur', label: '模糊检测' },
      { id: 'exif-check', label: 'EXIF 缺失检测' },
    ],
  },
  {
    id: 'dedup',
    label: '去重',
    children: [
      { id: 'duplicate', label: '重复检测' },
      { id: 'similar', label: '相似检测' },
    ],
  },
]

const allIds = menuGroups.flatMap((g) => g.children.map((c) => c.id))
const defaultId = 'browser'

function getTabFromHash() {
  const hash = window.location.hash.slice(1) || ''
  return allIds.includes(hash) ? hash : defaultId
}

const activeTab = ref(getTabFromHash())
const openGroupIds = ref(menuGroups.map((g) => g.label))

function setActive(id) {
  activeTab.value = id
  window.location.hash = id
}

function toggleGroup(label) {
  if (openGroupIds.value.includes(label)) {
    openGroupIds.value = openGroupIds.value.filter((l) => l !== label)
  } else {
    openGroupIds.value = [...openGroupIds.value, label]
  }
}

function onHashChange() {
  activeTab.value = getTabFromHash()
}
onMounted(() => {
  window.addEventListener('hashchange', onHashChange)
  onHashChange()
})
onBeforeUnmount(() => {
  window.removeEventListener('hashchange', onHashChange)
})
</script>

<style scoped>
.sidebar-group-btn {
  @apply focus:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-inset rounded-r-lg;
}
.sidebar-item {
  @apply focus:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-inset rounded-r-lg;
}
.panel {
  animation: panel-fade-in 0.5s ease-out;
}
@keyframes panel-fade-in {
  from {
    opacity: 0;
    transform: translateY(0.25rem);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
