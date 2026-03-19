<template>
  <div
    v-if="text"
    class="output-box rounded-3xl px-6 py-4 font-sans text-sm whitespace-pre-wrap break-words"
    :class="isError ? 'output-error' : 'output-success'"
    role="status"
  >
    {{ text }}
  </div>
</template>

<script setup>
defineProps({
  text: { type: String, default: '' },
  isError: { type: Boolean, default: false },
})
</script>

<style scoped>
.output-box {
  @apply border border-border;
}
.output-success {
  @apply bg-soft-clay text-foreground;
}
.output-error {
  @apply bg-interactive/10 text-interactive border-interactive/30;
}
</style>
