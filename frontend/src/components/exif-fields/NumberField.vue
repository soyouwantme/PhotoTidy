<template>
  <div class="space-y-1">
    <label class="block text-xs text-foreground/60">{{ label }}</label>
    <input
      type="number"
      :value="modelValue"
      class="w-full px-2 py-1.5 text-sm bg-background border border-border rounded-md focus:outline-none focus:ring-1 focus:ring-primary"
      @input="handleInput"
    >
  </div>
</template>

<script setup>
const props = defineProps({
  modelValue: Number,
  label: String,
})

const emit = defineEmits(['update:modelValue'])

function handleInput(e) {
  const val = parseInt(e.target.value)
  emit('update:modelValue', isNaN(val) ? 0 : val)
}
</script>
