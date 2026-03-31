<template>
  <div class="h-full flex flex-col bg-soft-clay/30 rounded-xl border border-border overflow-hidden">
    <!-- 头部 -->
    <div class="flex items-center justify-between px-4 py-3 border-b border-border">
      <h3 class="font-medium text-sm">EXIF 信息</h3>
      <button
        type="button"
        class="p-1.5 rounded-lg hover:bg-foreground/10 transition-colors"
        @click="$emit('close')"
      >
        <PanelRightClose class="size-4 text-foreground/60" />
      </button>
    </div>

    <!-- 加载状态 -->
    <div v-if="loading" class="flex-1 flex items-center justify-center">
      <div class="text-center space-y-2">
        <Loader2 class="size-6 animate-spin mx-auto text-primary" />
        <p class="text-sm text-foreground/60">加载中...</p>
      </div>
    </div>

    <!-- 错误状态 -->
    <div v-else-if="error" class="flex-1 flex items-center justify-center p-4">
      <div class="text-center space-y-3">
        <AlertCircle class="size-8 mx-auto text-interactive" />
        <p class="text-sm text-foreground/70">{{ error }}</p>
        <BaseButton variant="secondary" size="sm" @click="loadExif">
          重试
        </BaseButton>
      </div>
    </div>

    <!-- 编辑器内容 -->
    <div v-else class="flex-1 overflow-hidden flex flex-col">
      <!-- 图片预览 -->
      <div class="shrink-0 p-4 border-b border-border">
        <div class="aspect-video rounded-lg overflow-hidden bg-background">
          <img
            :src="previewUrl"
            class="w-full h-full object-contain"
            alt="预览"
          >
        </div>
      </div>

      <!-- 表单区域 -->
      <div class="flex-1 overflow-y-auto p-4 space-y-4">
        <!-- 0th IFD -->
        <div v-if="hasVisibleFields(formValues['0th'])" class="space-y-3">
          <h4 class="text-xs font-medium text-foreground/50 uppercase tracking-wider">基本信息</h4>
          <div class="space-y-3">
            <template v-for="(value, key) in formValues['0th']" :key="key">
              <component
                :is="getFieldComponent(key)"
                v-if="!isHiddenField(key)"
                v-model="formValues['0th'][key]"
                :label="getFieldLabel(key)"
                :options="getFieldOptions(key)"
                :multiline="isMultilineField(key)"
              />
            </template>
          </div>
        </div>

        <!-- Exif IFD -->
        <div v-if="hasVisibleFields(formValues['Exif'])" class="space-y-3">
          <h4 class="text-xs font-medium text-foreground/50 uppercase tracking-wider">拍摄参数</h4>
          <div class="space-y-3">
            <template v-for="(value, key) in formValues['Exif']" :key="key">
              <component
                :is="getFieldComponent(key)"
                v-if="!isHiddenField(key)"
                v-model="formValues['Exif'][key]"
                :label="getFieldLabel(key)"
                :options="getFieldOptions(key)"
                :is-exposure-time="key === 'ExposureTime'"
              />
            </template>
          </div>
        </div>

        <!-- GPS IFD -->
        <div v-if="hasGpsFields" class="space-y-3">
          <h4 class="text-xs font-medium text-foreground/50 uppercase tracking-wider">GPS 信息</h4>
          <div class="space-y-3">
            <GpsField
              v-if="formValues['GPS']?.GPSLatitude"
              v-model="formValues['GPS'].GPSLatitude"
              :ref-value="formValues['GPS'].GPSLatitudeRef || 'N'"
              :label="getFieldLabel('GPSLatitude')"
              @update:ref-value="formValues['GPS'].GPSLatitudeRef = $event"
            />
            <GpsField
              v-if="formValues['GPS']?.GPSLongitude"
              v-model="formValues['GPS'].GPSLongitude"
              :ref-value="formValues['GPS'].GPSLongitudeRef || 'E'"
              :label="getFieldLabel('GPSLongitude')"
              @update:ref-value="formValues['GPS'].GPSLongitudeRef = $event"
            />
          </div>
        </div>

        <!-- 空状态 -->
        <div v-if="isEmpty" class="text-center py-8 text-foreground/50">
          <FileImage class="size-12 mx-auto mb-3 opacity-50" />
          <p class="text-sm">暂无 EXIF 数据</p>
          <p class="text-xs mt-1">可添加拍摄时间等信息</p>
        </div>
      </div>

      <!-- 底部操作栏 -->
      <div class="shrink-0 p-4 border-t border-border bg-soft-clay/50">
        <div class="flex items-center gap-3">
          <BaseButton
            variant="secondary"
            class="flex-1"
            :disabled="!hasChanges || saving"
            @click="resetForm"
          >
            取消
          </BaseButton>
          <BaseButton
            class="flex-1"
            :disabled="!hasChanges || saving"
            :loading="saving"
            @click="saveExif"
          >
            保存
          </BaseButton>
        </div>
      </div>
    </div>

    <!-- Toast 提示 -->
    <Transition name="toast">
      <div
        v-if="toast.show"
        class="absolute bottom-4 left-4 right-4 px-4 py-3 rounded-lg shadow-lg flex items-center gap-2"
        :class="toast.type === 'success' ? 'bg-green-500/90 text-white' : 'bg-red-500/90 text-white'"
      >
        <CheckCircle v-if="toast.type === 'success'" class="size-4" />
        <XCircle v-else class="size-4" />
        <span class="text-sm">{{ toast.message }}</span>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { ref, computed, watch, reactive } from 'vue'
import { PanelRightClose, Loader2, AlertCircle, CheckCircle, XCircle, FileImage } from 'lucide-vue-next'
import BaseButton from './BaseButton.vue'
import DateTimeField from './exif-fields/DateTimeField.vue'
import RationalField from './exif-fields/RationalField.vue'
import GpsField from './exif-fields/GpsField.vue'
import SelectField from './exif-fields/SelectField.vue'
import NumberField from './exif-fields/NumberField.vue'
import TextField from './exif-fields/TextField.vue'
import { useApi } from '../composables/useApi'

const props = defineProps({
  imagePath: String,
})

const emit = defineEmits(['close', 'saved'])

const { BASE } = useApi()

// 状态
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const originalData = ref(null)
const formValues = reactive({
  '0th': {},
  'Exif': {},
  'GPS': {},
})
const fieldLabels = ref({})
const toast = reactive({
  show: false,
  type: 'success',
  message: '',
})

// 计算属性
const previewUrl = computed(() => {
  if (!props.imagePath) return ''
  return `${BASE}/api/thumbnail?path=${encodeURIComponent(props.imagePath)}&size=800`
})

const hasChanges = computed(() => {
  return JSON.stringify(formValues) !== JSON.stringify(originalData.value)
})

const hasGpsFields = computed(() => {
  return formValues['GPS']?.GPSLatitude || formValues['GPS']?.GPSLongitude
})

const isEmpty = computed(() => {
  return !hasVisibleFields(formValues['0th']) &&
         !hasVisibleFields(formValues['Exif']) &&
         !hasGpsFields.value
})

// 枚举选项定义
const enumOptions = {
  ExposureProgram: {
    0: '未定义',
    1: '手动',
    2: '程序自动',
    3: '光圈优先',
    4: '快门优先',
    5: '创意程序',
    6: '运动程序',
    7: '人像模式',
    8: '风景模式',
  },
  MeteringMode: {
    0: '未知',
    1: '平均',
    2: '中央重点平均',
    3: '点测',
    4: '多点',
    5: '多区域',
    6: '局部',
    255: '其他',
  },
  Flash: {
    0: '未使用闪光灯',
    1: '使用闪光灯',
    5: '使用闪光灯，未检测到反射',
    7: '使用闪光灯，检测到反射',
    9: '强制闪光',
    16: '强制闪光，未检测到反射',
    24: '强制闪光，检测到反射',
    25: '禁止闪光',
    29: '自动闪光',
    31: '自动闪光，检测到反射',
  },
  WhiteBalance: {
    0: '自动',
    1: '日光',
    2: '荧光灯',
    3: '钨丝灯',
    4: '闪光灯',
    9: '晴天',
    10: '阴天',
    11: '阴影',
    12: '日光灯',
  },
}

// 字段分类
const dateTimeFields = ['DateTime', 'DateTimeOriginal', 'DateTimeDigitized']
const rationalFields = ['FNumber', 'ExposureTime', 'FocalLength', 'ApertureValue', 'ShutterSpeedValue', 'MaxApertureValue', 'ExposureBiasValue']
const selectFields = Object.keys(enumOptions)
const numberFields = ['ISOSpeedRatings', 'ImageWidth', 'ImageLength', 'Flash', 'ExposureProgram', 'MeteringMode', 'WhiteBalance', 'Orientation']
const hiddenFields = ['GPSVersionID', 'GPSAltitudeRef', 'GPSTimeStamp', 'GPSDateStamp']

// 监听图片路径变化
watch(() => props.imagePath, (newPath) => {
  if (newPath) {
    loadExif()
  }
}, { immediate: true })

// 加载 EXIF 数据
async function loadExif() {
  loading.value = true
  error.value = ''
  try {
    const res = await fetch(`${BASE}/api/exif?path=${encodeURIComponent(props.imagePath)}`)
    const data = await res.json()

    if (!res.ok) {
      error.value = data.error || '加载失败'
      return
    }

    fieldLabels.value = data.field_labels || {}

    // 初始化表单值
    const exif = data.exif || {}
    formValues['0th'] = exif['0th'] || {}
    formValues['Exif'] = exif['Exif'] || {}
    formValues['GPS'] = exif['GPS'] || {}

    // 保存原始数据用于比较
    originalData.value = JSON.parse(JSON.stringify(formValues))
  } catch (e) {
    error.value = e.message || '网络错误'
  } finally {
    loading.value = false
  }
}

// 保存 EXIF 数据
async function saveExif() {
  saving.value = true
  try {
    const res = await fetch(`${BASE}/api/exif/save`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        path: props.imagePath,
        exif: {
          '0th': formValues['0th'],
          'Exif': formValues['Exif'],
          'GPS': formValues['GPS'],
        },
        backup: true,
      }),
    })

    const data = await res.json()

    if (data.success) {
      showToast('success', '保存成功')
      originalData.value = JSON.parse(JSON.stringify(formValues))
      emit('saved')
    } else {
      showToast('error', data.message || '保存失败')
    }
  } catch (e) {
    showToast('error', e.message || '网络错误')
  } finally {
    saving.value = false
  }
}

// 重置表单
function resetForm() {
  if (originalData.value) {
    Object.assign(formValues, JSON.parse(JSON.stringify(originalData.value)))
  }
}

// 获取字段组件
function getFieldComponent(key) {
  if (dateTimeFields.includes(key)) return DateTimeField
  if (rationalFields.includes(key)) return RationalField
  if (selectFields.includes(key)) return SelectField
  if (numberFields.includes(key)) return NumberField
  return TextField
}

// 获取字段标签
function getFieldLabel(key) {
  return fieldLabels.value[key] || key
}

// 获取字段选项
function getFieldOptions(key) {
  return enumOptions[key] || null
}

// 判断是否为隐藏字段
function isHiddenField(key) {
  return hiddenFields.includes(key) || key.startsWith('GPS')
}

// 判断是否为多行文本字段
function isMultilineField(key) {
  return ['ImageDescription', 'Copyright', 'Artist', 'UserComment'].includes(key)
}

// 检查是否有可见字段
function hasVisibleFields(obj) {
  if (!obj) return false
  return Object.keys(obj).some(key => !isHiddenField(key))
}

// 显示 Toast
function showToast(type, message) {
  toast.type = type
  toast.message = message
  toast.show = true
  setTimeout(() => {
    toast.show = false
  }, 3000)
}
</script>

<style scoped>
.toast-enter-active,
.toast-leave-active {
  transition: all 0.3s ease;
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(10px);
}
</style>
