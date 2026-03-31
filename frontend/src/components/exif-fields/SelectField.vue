<template>
  <div class="space-y-1">
    <label class="block text-xs text-foreground/60">{{ label }}</label>
    <select
      :value="modelValue"
      class="w-full px-2 py-1.5 text-sm bg-background border border-border rounded-md focus:outline-none focus:ring-1 focus:ring-primary"
      @change="handleChange"
    >
      <option v-for="(label, value) in options" :key="value" :value="parseInt(value)">
        {{ label }}
      </option>
    </select>
  </div>
</template>

<script setup>
const props = defineProps({
  modelValue: Number,
  label: String,
  options: Object, // { value: label }
})

const emit = defineEmits(['update:modelValue'])

function handleChange(e) {
  emit('update:modelValue', parseInt(e.target.value))
}
</script>
