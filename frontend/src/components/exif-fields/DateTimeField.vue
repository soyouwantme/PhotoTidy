<template>
  <div class="space-y-1">
    <label class="block text-xs text-foreground/60">{{ label }}</label>
    <input
      type="datetime-local"
      :value="localValue"
      class="w-full px-2 py-1.5 text-sm bg-background border border-border rounded-md focus:outline-none focus:ring-1 focus:ring-primary"
      @input="handleInput"
    >
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  modelValue: String,
  label: String,
})

const emit = defineEmits(['update:modelValue'])

// EXIF 格式: "2024:01:15 10:30:00"
// datetime-local 格式: "2024-01-15T10:30:00"
const localValue = computed(() => {
  if (!props.modelValue) return ''
  // 将 EXIF 格式转换为 datetime-local 格式
  const match = props.modelValue.match(/(\d{4}):(\d{2}):(\d{2}) (\d{2}):(\d{2}):(\d{2})/)
  if (!match) return ''
  return `${match[1]}-${match[2]}-${match[3]}T${match[4]}:${match[5]}:${match[6]}`
})

function handleInput(e) {
  const val = e.target.value
  if (!val) {
    emit('update:modelValue', '')
    return
  }
  // 将 datetime-local 格式转换回 EXIF 格式
  const match = val.match(/(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})/)
  if (match) {
    const exifValue = `${match[1]}:${match[2]}:${match[3]} ${match[4]}:${match[5]}:${match[6]}`
    emit('update:modelValue', exifValue)
  }
}
</script>
