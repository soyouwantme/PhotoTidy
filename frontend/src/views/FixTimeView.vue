<template>
  <div class="space-y-8">
    <div class="space-y-2">
      <PathField
        v-model="path"
        label="路径"
        placeholder="选择目录或拖入路径"
        @choose="onChooseDir"
      />
      <div v-if="browserCurrentPath?.value" class="flex items-center gap-2">
        <BaseButton variant="secondary" @click="useBrowserPath">
          使用当前浏览目录
        </BaseButton>
      </div>
    </div>
    <div class="field-group">
      <label class="field-label">模式</label>
      <select
        v-model="mode"
        class="input-select rounded-2xl bg-soft-clay border border-border px-4 py-3 text-foreground focus:outline-none focus:border-primary transition-colors"
      >
        <option value="offset">偏移量</option>
        <option value="from_filename">从文件名解析</option>
        <option value="manual">手动指定</option>
      </select>
    </div>
    <div v-show="mode === 'offset'" class="field-group">
      <label class="field-label">偏移（如 +2h, -30m, +1d）</label>
      <input
        v-model="offset"
        type="text"
        class="input-text"
        placeholder="+2h"
      />
    </div>
    <div v-show="mode === 'from_filename'" class="field-group">
      <label class="field-label">正则（两组：8位日期+6位时间）</label>
      <input
        v-model="pattern"
        type="text"
        class="input-text"
        placeholder="(\d{8})_(\d{6})"
      />
    </div>
    <div v-show="mode === 'manual'" class="field-group">
      <label class="field-label">指定时间（YYYY-MM-DD HH:MM:SS）</label>
      <input
        v-model="setDatetime"
        type="text"
        class="input-text"
        placeholder="2024-03-15 14:30:00"
      />
    </div>
    <div class="flex flex-wrap gap-4">
      <BaseButton @click="preview">预览</BaseButton>
      <BaseButton variant="secondary" @click="execute">执行</BaseButton>
    </div>
    <OutputBox :text="output" :is-error="outputError" />
  </div>
</template>

<script setup>
import { ref, inject, onMounted, watch } from 'vue'
import PathField from '../components/PathField.vue'
import BaseButton from '../components/BaseButton.vue'
import OutputBox from '../components/OutputBox.vue'
import { useApi } from '../composables/useApi'
import { useChooseDir } from '../composables/useChooseDir'
import { useAppConfig } from '../composables/useAppConfig'

const browserCurrentPath = inject('browserCurrentPath', ref(''))
const { api } = useApi()
const { chooseDirectory } = useChooseDir()
const cfg = useAppConfig('fixtime')

const path = ref(cfg.get('path'))
function useBrowserPath() {
  if (browserCurrentPath?.value) path.value = browserCurrentPath.value
}
onMounted(() => {
  if (!path.value && browserCurrentPath?.value) path.value = browserCurrentPath.value
})
watch(path, v => cfg.set('path', v))
const mode = ref('offset')
const offset = ref('+0h')
const pattern = ref('')
const setDatetime = ref('')
const output = ref('')
const outputError = ref(false)

async function onChooseDir() {
  const p = await chooseDirectory('选择目录（修正时间）')
  if (p) path.value = p
}

function buildBody() {
  const body = { paths: [path.value], mode: mode.value }
  if (mode.value === 'offset') body.offset = offset.value.trim() || '+0h'
  if (mode.value === 'from_filename') body.pattern = pattern.value.trim()
  if (mode.value === 'manual') body.set_datetime = setDatetime.value.trim()
  return body
}

async function preview() {
  if (!path.value.trim()) {
    output.value = '请先选择目录或文件'
    outputError.value = true
    return
  }
  try {
    const data = await api('POST', '/api/fix-time/preview', buildBody())
    if (data.error) {
      output.value = data.error
      outputError.value = true
      return
    }
    const lines = (data.preview || []).map(
      (r) => `${r.path}  ${r.old_time || '-'} -> ${r.new_time || r.error || '-'}`
    )
    output.value = lines.join('\n')
    outputError.value = false
  } catch (e) {
    output.value = e.message || String(e)
    outputError.value = true
  }
}

async function execute() {
  if (!path.value.trim()) {
    output.value = '请先选择目录或文件'
    outputError.value = true
    return
  }
  try {
    const data = await api('POST', '/api/fix-time/execute', buildBody())
    if (data.error) {
      output.value = data.error
      outputError.value = true
      return
    }
    const lines = (data.result || []).map((r) => `${r.path}: ${r.success ? '成功' : r.error}`)
    output.value = lines.join('\n')
    outputError.value = (data.result || []).some((r) => !r.success)
  } catch (e) {
    output.value = e.message || String(e)
    outputError.value = true
  }
}
</script>

<style scoped>
.field-group {
  @apply flex flex-col gap-2;
}
.field-label {
  @apply text-foreground font-medium text-sm;
}
.input-text {
  @apply rounded-2xl bg-soft-clay border-b-2 border-border px-4 py-3 text-foreground placeholder:text-foreground/50 focus:outline-none focus:border-primary transition-colors duration-300 w-full max-w-md;
}
</style>
