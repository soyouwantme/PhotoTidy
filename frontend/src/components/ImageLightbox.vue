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
        <button
          type="button"
          class="absolute top-4 right-4 z-10 rounded-full p-2 text-white/90 hover:bg-white/20 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-white"
          aria-label="关闭"
          @click="handleClose"
        >
          <X class="size-6" />
        </button>
        <div class="max-w-[90vw] max-h-[90vh] flex items-center justify-center p-4">
          <img
            v-if="imageUrl"
            :src="imageUrl"
            alt=""
            class="max-w-full max-h-[85vh] w-auto h-auto object-contain rounded-lg shadow-2xl"
            @click.stop
          />
          <div
            v-else-if="visible"
            class="text-white/70 text-sm"
          >
            加载中…
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { X } from 'lucide-vue-next'
import { onBeforeUnmount, watch } from 'vue'

const props = defineProps({
  visible: { type: Boolean, default: false },
  imageUrl: { type: String, default: '' },
})
const emit = defineEmits(['close'])

function handleClose() {
  emit('close')
}

function onEscape(e) {
  if (e.key === 'Escape') handleClose()
}

watch(
  () => props.visible,
  (v) => {
    if (v) {
      document.addEventListener('keydown', onEscape)
      document.body.style.overflow = 'hidden'
    } else {
      document.removeEventListener('keydown', onEscape)
      document.body.style.overflow = ''
    }
  },
  { immediate: true }
)

onBeforeUnmount(() => {
  document.removeEventListener('keydown', onEscape)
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
