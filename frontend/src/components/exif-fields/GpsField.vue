<template>
  <div class="space-y-1">
    <label class="block text-xs text-foreground/60">{{ label }}</label>
    <div class="flex items-center gap-2">
      <div class="flex items-center gap-1">
        <input
          type="number"
          :value="degrees"
          class="w-14 px-1.5 py-1.5 text-sm bg-background border border-border rounded-md focus:outline-none focus:ring-1 focus:ring-primary text-center"
          placeholder="度"
          @input="handleDegreesInput"
        >
        <span class="text-xs text-foreground/40">°</span>
      </div>
      <div class="flex items-center gap-1">
        <input
          type="number"
          :value="minutes"
          class="w-14 px-1.5 py-1.5 text-sm bg-background border border-border rounded-md focus:outline-none focus:ring-1 focus:ring-primary text-center"
          placeholder="分"
          min="0"
          max="59"
          @input="handleMinutesInput"
        >
        <span class="text-xs text-foreground/40">′</span>
      </div>
      <div class="flex items-center gap-1">
        <input
          type="number"
          :value="seconds"
          class="w-14 px-1.5 py-1.5 text-sm bg-background border border-border rounded-md focus:outline-none focus:ring-1 focus:ring-primary text-center"
          placeholder="秒"
          min="0"
          max="59"
          step="0.01"
          @input="handleSecondsInput"
        >
        <span class="text-xs text-foreground/40">″</span>
      </div>
      <select
        :value="refValue"
        class="w-16 px-1.5 py-1.5 text-sm bg-background border border-border rounded-md focus:outline-none focus:ring-1 focus:ring-primary"
        @change="handleRefChange"
      >
        <option value="N">N</option>
        <option value="S">S</option>
        <option value="E">E</option>
        <option value="W">W</option>
      </select>
    </div>
    <div v-if="decimalValue" class="text-xs text-foreground/50">{{ decimalValue }}</div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  modelValue: Array, // [[d,1], [m,1], [s,1]]
  refValue: String,  // N/S/E/W
  label: String,
})

const emit = defineEmits(['update:modelValue', 'update:refValue'])

const degrees = computed(() => props.modelValue?.[0]?.[0] ?? '')
const minutes = computed(() => props.modelValue?.[1]?.[0] ?? '')
const seconds = computed(() => props.modelValue?.[2]?.[0] ?? '')

const decimalValue = computed(() => {
  if (!props.modelValue || props.modelValue.length !== 3) return ''
  const d = props.modelValue[0][0] || 0
  const m = props.modelValue[1][0] || 0
  const s = props.modelValue[2][0] || 0
  const decimal = d + m / 60 + s / 3600
  const ref = props.refValue || ''
  return `${decimal.toFixed(6)}° ${ref}`
})

function updateCoord(deg, min, sec) {
  emit('update:modelValue', [
    [parseInt(deg) || 0, 1],
    [parseInt(min) || 0, 1],
    [parseFloat(sec) || 0, 1],
  ])
}

function handleDegreesInput(e) {
  updateCoord(e.target.value, minutes.value, seconds.value)
}

function handleMinutesInput(e) {
  updateCoord(degrees.value, e.target.value, seconds.value)
}

function handleSecondsInput(e) {
  updateCoord(degrees.value, minutes.value, e.target.value)
}

function handleRefChange(e) {
  emit('update:refValue', e.target.value)
}
</script>
