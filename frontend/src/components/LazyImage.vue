<template>
  <div ref="containerRef" class="w-full h-full min-h-[100px] relative bg-soft-clay">
    <img
      v-if="shouldLoad"
      :src="src"
      :alt="alt"
      class="w-full h-full object-cover transition-transform duration-700 hover:scale-105"
      @error="$emit('error')"
    />
    <div
      v-else
      class="absolute inset-0 flex items-center justify-center text-foreground/50 text-sm"
    >
      加载中
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'

const props = defineProps({
  src: { type: String, default: '' },
  alt: { type: String, default: '' },
  rootMargin: { type: String, default: '100px' },
})
defineEmits(['error'])

const containerRef = ref(null)
const shouldLoad = ref(false)
let observer = null

onMounted(() => {
  if (!props.src || !containerRef.value) return
  observer = new IntersectionObserver(
    (entries) => {
      for (const e of entries) {
        if (e.isIntersecting) {
          shouldLoad.value = true
          observer?.unobserve(e.target)
          break
        }
      }
    },
    { rootMargin: props.rootMargin, threshold: 0.01 }
  )
  observer.observe(containerRef.value)
})

onBeforeUnmount(() => {
  if (observer && containerRef.value) {
    observer.unobserve(containerRef.value)
  }
})
</script>
