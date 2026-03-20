<template>
  <Teleport to="body">
    <Transition name="lightbox">
      <div
        v-if="visible"
        class="image-lightbox fixed inset-0 z-[100] flex items-center justify-center bg-black/80 backdrop-blur-sm"
        role="dialog"
        aria-modal="true"
        aria-label="查看大图"
        @click.self="handleClose"
      >
        <!-- 关闭按钮 -->
        <button
          type="button"
          class="absolute top-4 right-4 z-10 rounded-full p-2 text-white/90 hover:bg-white/20 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
          aria-label="关闭"
          @click="handleClose"
        >
          <X class="size-6" />
        </button>

        <!-- 左右翻页 -->
        <button
          v-if="canPrev"
          type="button"
          class="absolute left-4 md:left-6 z-10 rounded-full p-2 text-white/90 hover:bg-white/20 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
          aria-label="上一张"
          @click.stop="goPrev"
        >
          <ChevronLeft class="size-7" />
        </button>
        <button
          v-if="canNext"
          type="button"
          class="absolute right-4 md:right-6 z-10 rounded-full p-2 text-white/90 hover:bg-white/20 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
          aria-label="下一张"
          @click.stop="goNext"
        >
          <ChevronRight class="size-7" />
        </button>

        <!-- 图片本体 -->
        <div class="max-w-[90vw] max-h-[88vh] flex flex-col items-center justify-center p-4 gap-3">
          <div class="flex-1 flex items-center justify-center max-h-[78vh]">
            <img
              v-if="currentItem"
              :src="currentItem.url"
              :alt="currentItem.path || ''"
              class="max-w-full max-h-[78vh] w-auto h-auto object-contain rounded-lg shadow-2xl"
              @click.stop
            />
            <div
              v-else-if="visible"
              class="text-white/70 text-sm"
            >
              加载中…
            </div>
          </div>

          <!-- 底部信息 + 工具栏 -->
          <div
            v-if="currentItem"
            class="w-full flex flex-col items-center gap-2 text-white"
          >
            <div class="text-xs md:text-sm text-white/80 max-w-full truncate" :title="currentItem.path">
              {{ currentItem.path }}
            </div>
            <div class="text-[11px] md:text-xs text-white/60">
              {{ currentItem.datetime || '无时间信息' }}
            </div>

            <div class="mt-2 flex items-center justify-center gap-4">
              <button
                type="button"
                class="inline-flex items-center gap-1 rounded-full border border-white/40 px-3 py-1.5 text-xs md:text-sm text-white/90 hover:bg-white/15 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
                @click.stop="emitDelete"
              >
                <Trash2 class="size-4" />
                <span>删除</span>
              </button>
              <button
                type="button"
                class="inline-flex items-center gap-1 rounded-full border border-white/40 px-3 py-1.5 text-xs md:text-sm text-white/90 hover:bg-white/15 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
                @click.stop="emitShowInfo"
              >
                <Info class="size-4" />
                <span>详细信息</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { X, ChevronLeft, ChevronRight, Trash2, Info } from 'lucide-vue-next'
import { computed, onBeforeUnmount, ref, watch } from 'vue'

const props = defineProps({
  visible: { type: Boolean, default: false },
  // items: [{ url, path, datetime }]
  items: { type: Array, default: () => [] },
  startIndex: { type: Number, default: 0 },
})

const emit = defineEmits(['close', 'delete', 'show-info'])

const index = ref(props.startIndex || 0)

watch(
  () => props.items,
  (items) => {
    if (Array.isArray(items) && items.length === 0 && props.visible) {
      emit('close')
    }
  }
)

watch(
  () => props.startIndex,
  (v) => {
    index.value = v || 0
  }
)

const currentItem = computed(() => {
  if (!Array.isArray(props.items) || props.items.length === 0) return null
  const i = Math.min(Math.max(index.value, 0), props.items.length - 1)
  return props.items[i]
})

const canPrev = computed(() => Array.isArray(props.items) && props.items.length > 1 && index.value > 0)
const canNext = computed(
  () => Array.isArray(props.items) && props.items.length > 1 && index.value < props.items.length - 1
)

function handleClose() {
  emit('close')
}

function goPrev() {
  if (!canPrev.value) return
  index.value -= 1
}

function goNext() {
  if (!canNext.value) return
  index.value += 1
}

function emitDelete() {
  if (!currentItem.value) return
  emit('delete', currentItem.value)
}

function emitShowInfo() {
  if (!currentItem.value) return
  emit('show-info', currentItem.value)
}

function onKey(e) {
  if (!props.visible) return
  if (e.key === 'Escape') handleClose()
  if (e.key === 'ArrowLeft') goPrev()
  if (e.key === 'ArrowRight') goNext()
}

watch(
  () => props.visible,
  (v) => {
    if (v) {
      document.addEventListener('keydown', onKey)
      document.body.style.overflow = 'hidden'
    } else {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = ''
    }
  },
  { immediate: true }
)

onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKey)
  document.body.style.overflow = ''
})
</script>

<style scoped>
.lightbox-enter-active,
.lightbox-leave-active {
  transition: opacity 0.25s ease;
}
.lightbox-enter-from,
.lightbox-leave-to {
  opacity: 0;
}
.lightbox-enter-active img,
.lightbox-leave-active img {
  transition: transform 0.25s ease;
}
.lightbox-enter-from img,
.lightbox-leave-to img {
  transform: scale(0.95);
}
</style>

