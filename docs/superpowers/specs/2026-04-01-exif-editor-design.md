# EXIF 数据编辑功能设计文档

**日期**: 2026-04-01
**功能**: 照片浏览页面集成 EXIF 编辑器
**方案**: 组件化封装（方案2）

---

## 1. 概述

在现有照片浏览页面（PhotoBrowserView）中集成 EXIF 数据编辑功能。采用左右分栏布局，左侧为图片网格，右侧为可显示/隐藏的 EXIF 编辑面板。

### 目标
- 点击左侧图片，右侧显示其完整 EXIF 信息
- 支持编辑所有 EXIF 字段
- 根据字段类型使用相应的 UI 控件
- 修改前自动备份原图到 `./backup/` 目录

---

## 2. 架构设计

### 2.1 页面布局

```
┌─────────────────────────────────────────────────────────────┐
│  面包屑导航                                                    │
├───────────────────────────────┬─────────────────────────────┤
│                               │                             │
│   图片网格（左侧，自适应宽度）   │   EXIF 编辑器（右侧，400px） │
│   ─────────────               │   ───────────────           │
│                               │                             │
│   📁 文件夹                   │   [显示/隐藏按钮]            │
│                               │                             │
│   🖼️ 🖼️ 🖼️ 🖼️               │   ┌─────────────┐           │
│   🖼️ 🖼️ [选中] 🖼️           │   │   图片预览   │           │
│   🖼️ 🖼️ 🖼️ 🖼️               │   └─────────────┘           │
│                               │                             │
│                               │   📋 EXIF 字段列表           │
│                               │   ─────────────────         │
│                               │   拍摄时间: [datetime]       │
│                               │   相机型号: [text input]     │
│                               │   GPS: [度/分/秒]            │
│                               │   光圈: [值/分母]            │
│                               │   ...                       │
│                               │                             │
│                               │   [取消] [保存]              │
│                               │                             │
└───────────────────────────────┴─────────────────────────────┘
```

### 2.2 组件结构

```
PhotoBrowserView.vue
├── 面包屑导航
├── 文件夹网格
├── 图片网格（点击触发选择）
├── ImageLightbox（已有组件）
└── ExifEditor.vue（新建）
    ├── 图片预览
    ├── 显示/隐藏按钮
    ├── ExifForm（表单区域）
    │   ├── DateTimeField（日期时间控件）
    │   ├── RationalField（比例值控件）
    │   ├── GpsField（GPS 坐标控件）
    │   ├── SelectField（枚举值控件）
    │   ├── NumberField（数字控件）
    │   └── TextField（文本控件）
    └── ActionBar（操作按钮）
```

---

## 3. API 设计

### 3.1 获取 EXIF 数据

```http
GET /api/exif?path=/absolute/path/to/image.jpg
```

**Query 参数**:
- `path`: 图片绝对路径

**成功响应 (200)**:
```json
{
  "path": "/absolute/path/to/image.jpg",
  "exif": {
    "0th": {
      "Make": "Canon",
      "Model": "EOS R5",
      "DateTime": "2024:01:15 10:30:00",
      "ImageDescription": "",
      "Copyright": ""
    },
    "Exif": {
      "DateTimeOriginal": "2024:01:15 10:30:00",
      "DateTimeDigitized": "2024:01:15 10:30:00",
      "FNumber": [28, 10],
      "ExposureTime": [1, 250],
      "ISOSpeedRatings": 100,
      "FocalLength": [50, 1],
      "Flash": 16,
      "ExposureProgram": 2,
      "MeteringMode": 5
    },
    "GPS": {
      "GPSLatitudeRef": "N",
      "GPSLatitude": [[35, 1], [40, 1], [0, 1]],
      "GPSLongitudeRef": "E",
      "GPSLongitude": [[139, 1], [45, 1], [0, 1]]
    }
  },
  "editable": true
}
```

**错误响应**:
- `400`: 缺少 path 参数
- `404`: 文件不存在
- `500`: 读取失败

### 3.2 保存 EXIF 数据

```http
POST /api/exif/save
Content-Type: application/json
```

**请求体**:
```json
{
  "path": "/absolute/path/to/image.jpg",
  "exif": {
    "0th": {
      "Make": "Canon",
      "Model": "EOS R5",
      "DateTime": "2024:01:20 15:00:00"
    },
    "Exif": {
      "DateTimeOriginal": "2024:01:20 15:00:00",
      "DateTimeDigitized": "2024:01:20 15:00:00",
      "FNumber": [28, 10],
      "ISOSpeedRatings": 100
    },
    "GPS": {
      "GPSLatitude": [[35, 1], [41, 1], [0, 1]],
      "GPSLongitude": [[139, 1], [46, 1], [0, 1]]
    }
  },
  "backup": true
}
```

**字段说明**:
- `path`: 图片绝对路径（必填）
- `exif`: EXIF 数据对象，结构与获取时一致（必填）
- `backup`: 是否自动备份，默认 true

**成功响应 (200)**:
```json
{
  "success": true,
  "message": "保存成功",
  "backup_path": "/original/path/backup/image.jpg.backup.20240120_153000"
}
```

**错误响应**:
- `400`: 参数缺失或格式错误
- `404`: 文件不存在
- `500`: 保存失败

---

## 4. 数据类型处理

### 4.1 后端数据转换

| EXIF 原始类型 | Python 类型 | JSON 格式 | 说明 |
|-------------|------------|----------|------|
| ASCII bytes | `bytes` | `string` | UTF-8 解码 |
| RATIONAL | `(numerator, denominator)` | `[num, den]` | 比例值数组 |
| SRATIONAL | `(numerator, denominator)` | `[num, den]` | 有符号比例值 |
| SHORT/LONG | `int` | `number` | 整数 |
| UNDEFINED | `bytes` | `string` (base64) | 原始字节 |

### 4.2 GPS 坐标处理

**存储格式**: `[[degrees, 1], [minutes, 1], [seconds, 1]]`

**UI 展示**: 度/分/秒 三个输入框，或转换为十进制小数

**示例**:
```
GPSLatitude: [[35, 1], [40, 1], [0, 1]] → 35°40'00"N
```

---

## 5. UI 控件映射

### 5.1 字段类型识别

通过字段名和 IFD 位置识别控件类型：

| IFD | 字段名 | 类型 | 控件 |
|-----|-------|------|------|
| 0th/Exif | DateTime* | 日期时间 | datetime-local |
| Exif | FNumber, ExposureTime, FocalLength, ApertureValue, ShutterSpeedValue | 比例值 | 两个 number input |
| GPS | GPSLatitude, GPSLongitude | GPS 坐标 | 度/分/秒输入组 |
| Exif | ExposureProgram | 枚举 | select: [0-8] |
| Exif | MeteringMode | 枚举 | select: [0-6, 255] |
| Exif | Flash | 枚举 | select: [0-1, 5, 7, 9, 15-16, 24-25, 29, 31] |
| Exif | ISOSpeedRatings, ImageWidth, ImageLength | 数字 | number input |
| 任意 | Make, Model, ImageDescription, Copyright, Artist | 文本 | text/textarea |
| 其他 | 其他未知字段 | 原始值 | 文本展示（只读） |

### 5.2 枚举值定义

**ExposureProgram (曝光程序)**:
```javascript
{
  0: '未定义',
  1: '手动',
  2: '程序自动',
  3: '光圈优先',
  4: '快门优先',
  5: '创意程序',
  6: '运动程序',
  7: '人像模式',
  8: '风景模式'
}
```

**MeteringMode (测光模式)**:
```javascript
{
  0: '未知',
  1: '平均',
  2: '中央重点平均',
  3: '点测',
  4: '多点',
  5: '多区域',
  6: '局部',
  255: '其他'
}
```

**Flash (闪光灯)**:
```javascript
{
  0: '未使用闪光灯',
  1: '使用闪光灯',
  5: '使用闪光灯，未检测到反射',
  7: '使用闪光灯，检测到反射',
  9: '强制闪光',
  16: '强制闪光，未检测到反射',
  24: '强制闪光，检测到反射',
  25: '禁止闪光',
  29: '自动闪光',
  31: '自动闪光，检测到反射'
}
```

---

## 6. 备份策略

### 6.1 备份路径

```
原始文件: /path/to/photos/image.jpg
备份文件: /path/to/photos/backup/image.jpg.backup.20240120_153045
```

### 6.2 备份逻辑

1. 检查 `./backup/` 目录是否存在，不存在则创建
2. 生成备份文件名: `{原文件名}.backup.{时间戳}`
3. 使用 `shutil.copy2()` 保留元数据
4. 备份失败时阻止写入操作，返回错误

### 6.3 清理策略

暂不实现自动清理，用户可手动管理 backup 目录。

---

## 7. 交互流程

### 7.1 加载 EXIF 流程

```
用户点击图片
    ↓
PhotoBrowserView 设置 selectedImage = path
    ↓
ExifEditor 监听 props.imagePath 变化
    ↓
显示 loading 状态
    ↓
调用 GET /api/exif?path=...
    ↓
解析响应数据，构建表单值对象
    ↓
根据字段类型渲染不同控件
    ↓
隐藏 loading，显示表单
```

### 7.2 保存 EXIF 流程

```
用户修改字段值
    ↓
标记 hasChanges = true
    ↓
用户点击保存按钮
    ↓
显示 saving 状态，禁用表单
    ↓
调用 POST /api/exif/save
    ↓
后端：创建备份 → 写入 EXIF → 返回结果
    ↓
显示成功/失败 toast 提示
    ↓
成功后刷新图片列表时间显示
```

---

## 8. 错误处理

| 场景 | 处理方式 |
|-----|---------|
| 读取 EXIF 失败 | 显示错误提示，提供重试按钮 |
| 保存失败 | 显示详细错误，保留表单状态 |
| 备份失败 | 阻止保存，提示用户检查权限/空间 |
| 文件被删除 | 刷新列表，清空编辑器 |
| 网络错误 | toast 提示，保留表单可重试 |

---

## 9. 文件清单

### 新增文件
- `frontend/src/components/ExifEditor.vue` - 主编辑器组件
- `frontend/src/components/exif-fields/DateTimeField.vue` - 日期时间控件
- `frontend/src/components/exif-fields/RationalField.vue` - 比例值控件
- `frontend/src/components/exif-fields/GpsField.vue` - GPS 坐标控件
- `frontend/src/components/exif-fields/SelectField.vue` - 枚举选择控件
- `frontend/src/components/exif-fields/NumberField.vue` - 数字控件
- `frontend/src/components/exif-fields/TextField.vue` - 文本控件
- `photo_tool/exif_constants.py` - EXIF 字段定义和枚举值

### 修改文件
- `frontend/src/views/PhotoBrowserView.vue` - 添加分栏布局和选中逻辑
- `photo_tool/gui/server.py` - 添加 `/api/exif` 和 `/api/exif/save` 端点
- `photo_tool/exif.py` - 添加 `save_exif_data()` 函数

---

## 10. 实现顺序

1. 后端：`photo_tool/exif.py` 添加保存函数
2. 后端：`server.py` 添加 API 端点
3. 前端：创建基础 `ExifEditor.vue` 组件
4. 前端：实现各类字段控件
5. 前端：改造 `PhotoBrowserView` 添加分栏布局
6. 测试：完整功能验证

---

## 附录：EXIF IFD 结构

```
0th IFD (Image File Directory)
├── ImageWidth / ImageLength
├── Make / Model
├── DateTime
├── ImageDescription
├── Copyright
└── ...

Exif IFD
├── DateTimeOriginal
├── DateTimeDigitized
├── FNumber
├── ExposureTime
├── ISOSpeedRatings
├── FocalLength
├── Flash
├── ExposureProgram
├── MeteringMode
└── ...

GPS IFD
├── GPSLatitudeRef / GPSLatitude
├── GPSLongitudeRef / GPSLongitude
├── GPSAltitude
└── ...
```
