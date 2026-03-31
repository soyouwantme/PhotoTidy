<template>
  <div class="space-y-1">
    <label class="block text-xs text-foreground/60">{{ label }}</label>
    <div class="flex items-center gap-2">
      <input
        type="number"
        :value="numerator"
        class="w-20 px-2 py-1.5 text-sm bg-background border border-border rounded-md focus:outline-none focus:ring-1 focus:ring-primary"
        placeholder="分子"
        @input="handleNumeratorInput"
      >
      <span class="text-foreground/40">/</span>
      <input
        type="number"
        :value="denominator"
        class="w-20 px-2 py-1.5 text-sm bg-background border border-border rounded-md focus:outline-none focus:ring-1 focus:ring-primary"
        placeholder="分母"
        @input="handleDenominatorInput"
      >
      <span v-if="displayValue" class="text-xs text-foreground/50 ml-1">≈ {{ displayValue }}</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  modelValue: Array, // [numerator, denominator]
  label: String,
  isExposureTime: Boolean, // 是否是曝光时间（需要特殊显示）
})

const emit = defineEmits(['update:modelValue'])

const numerator = computed(() => props.modelValue?.[0] ?? '')
const denominator = computed(() => props.modelValue?.[1] ?? '')

const displayValue = computed(() => {
  if (!props.modelValue || props.modelValue.length !== 2) return ''
  const [num, den] = props.modelValue
  if (!den) return ''
  const value = num / den

  if (props.isExposureTime) {
    // 曝光时间显示为 1/xxx 或 xxx 秒
    if (num === 1 && den > 1) {
      return `1/${den}秒`
    }
    return `${value.toFixed(3)}秒`
  }

  if (props.label?.includes('光圈')) {
    return `f/${value.toFixed(1)}`
  }

  if (props.label?.includes('焦距')) {
    return `${Math.round(value)}mm`
  }

  return value.toFixed(2)
})

function handleNumeratorInput(e) {
  const val = parseInt(e.target.value) || 0
  emit('update:modelValue', [val, denominator.value || 1])
}

function handleDenominatorInput(e) {
  const val = parseInt(e.target.value) || 1
  emit('update:modelValue', [numerator.value || 0, val])
}
</script>
