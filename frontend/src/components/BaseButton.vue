<template>
  <button
    type="button"
    :disabled="disabled"
    class="base-btn"
    :class="[variantClass, sizeClass, { 'opacity-60 cursor-not-allowed': disabled }]"
    @click="$emit('click')"
  >
    <slot />
  </button>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  variant: { type: String, default: 'primary' },
  disabled: { type: Boolean, default: false },
  size: { type: String, default: 'md' },
})
defineEmits(['click'])

const variantClass = computed(() => {
  switch (props.variant) {
    case 'secondary':
      return 'btn-secondary'
    case 'danger':
      return 'btn-danger'
    default:
      return 'btn-primary'
  }
})

const sizeClass = computed(() => {
  switch (props.size) {
    case 'sm':
      return 'btn-sm'
    default:
      return 'btn-md'
  }
})
</script>

<style scoped>
.base-btn {
  @apply inline-flex items-center justify-center gap-2 rounded-full font-medium tracking-widest uppercase transition-all duration-300 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:pointer-events-none;
}
.btn-md {
  @apply px-6 py-3 text-sm;
}
.btn-sm {
  @apply px-4 py-2 text-xs;
}
.btn-primary {
  @apply bg-foreground text-background shadow-soft hover:bg-foreground/90 hover:-translate-y-0.5 hover:shadow-soft-md;
}
.btn-secondary {
  @apply bg-transparent border border-primary text-foreground hover:bg-primary/10 hover:border-interactive;
}
.btn-danger {
  @apply bg-interactive/90 text-white border border-interactive hover:bg-interactive hover:shadow-soft;
}
</style>
