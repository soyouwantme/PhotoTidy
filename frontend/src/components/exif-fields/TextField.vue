<template>
  <div class="space-y-1">
    <label class="block text-xs text-foreground/60">{{ label }}</label>
    <input
      v-if="!multiline"
      type="text"
      :value="modelValue"
      class="w-full px-2 py-1.5 text-sm bg-background border border-border rounded-md focus:outline-none focus:ring-1 focus:ring-primary"
      @input="handleInput"
    >
    <textarea
      v-else
      :value="modelValue"
      rows="3"
      class="w-full px-2 py-1.5 text-sm bg-background border border-border rounded-md focus:outline-none focus:ring-1 focus:ring-primary resize-none"
      @input="handleInput"
    />
  </div>
</template>

<script setup>
const props = defineProps({
  modelValue: String,
  label: String,
  multiline: Boolean,
})

const emit = defineEmits(['update:modelValue'])

function handleInput(e) {
  emit('update:modelValue', e.target.value)
}
</script>
