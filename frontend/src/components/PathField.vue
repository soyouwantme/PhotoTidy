<template>
  <div class="field-group">
    <label class="field-label">{{ label }}</label>
    <div class="path-row flex gap-2">
      <input
        type="text"
        :value="modelValue"
        readonly
        :placeholder="placeholder"
        class="path-input"
      />
      <BaseButton variant="secondary" class="shrink-0" @click="$emit('choose')">
        <FolderOpen class="size-4" />
        选择目录
      </BaseButton>
    </div>
  </div>
</template>

<script setup>
import { FolderOpen } from 'lucide-vue-next'
import BaseButton from './BaseButton.vue'

defineProps({
  modelValue: { type: String, default: '' },
  label: { type: String, default: '路径' },
  placeholder: { type: String, default: '选择目录或拖入路径' },
})
defineEmits(['update:modelValue', 'choose'])
</script>

<style scoped>
.field-group {
  @apply flex flex-col gap-2;
}
.field-label {
  @apply text-foreground font-medium text-sm;
}
.path-row {
  @apply flex gap-2 items-stretch;
}
.path-input {
  @apply flex-1 min-w-0 rounded-2xl bg-soft-clay border-b-2 border-border px-4 py-3 text-foreground placeholder:text-foreground/50 focus:outline-none focus:border-primary transition-colors duration-300;
}
</style>
