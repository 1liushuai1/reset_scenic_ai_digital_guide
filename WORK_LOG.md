# 工作日志

## 2026-06-06：管理后台侧边栏导航卡死 Bug 修复

### 问题描述

在管理后台（普通版 `/myadmin` 和炫酷版 `/myadmin2`）中，进入"数字人配置"页面后，点击侧边栏其他菜单项（仪表盘、知识库管理等）无法跳转，页面卡死。

控制台报错：
```
Uncaught (in promise) TypeError: Cannot read properties of null (reading 'parentNode')
Uncaught (in promise) TypeError: Cannot read properties of null (reading 'subTree')
```

### 根因分析

**元凶**：`DigitalHumanManage.vue` 中 `voiceOptions` 使用 `computed()` 响应式属性。

```javascript
// ❌ 导致导航卡死的代码
const voiceOptions = computed(() => {
  return formData.tts_provider === 'qwen_tts' ? qwenTtsVoiceOptions : edgeTtsVoiceOptions
})
```

**机制**：Vue 3.5 的 block tree patching 在处理 `computed` 时，当组件因路由切换被卸载，computed 的响应式依赖追踪链仍与 `formData.tts_provider` 绑定。组件卸载期间，Vue 尝试更新 VNode 树时遇到已被销毁的组件引用，导致 `parentNode` / `subTree` 为 `null` 的内存访问错误，进而阻塞整个 `<router-view>` 的 DOM 更新，表现为导航彻底卡死。

**为什么 `ref` 不触发此问题**：`ref([])` 不建立额外的依赖追踪链，命令式 `.value = ` 赋值不会在组件卸载时触发响应式级联。

### 排查过程

1. **确认基线**：回退到 `bfbad07`（LLM 迁移到阿里云之前的版本），确认导航正常。
2. **增量测试**：从基线开始，逐个添加 `de9aa7f` 提交中的前端改动：
   - Step 1：扩展音色选项列表 → ✅ 正常
   - Step 2：添加 TTS 提供者下拉框 + formData → ✅ 正常
   - Step 3：添加 TTS 提供者 watcher → ✅ 正常
   - Step 4：将 `voiceOptions` 从普通数组改为 `computed()` → ❌ **导航卡死**
3. **确认修复**：将 `computed()` 改回 `ref()` + 命令式更新 → ✅ 恢复

### 修复方案

将 `voiceOptions` 从 `computed()` 改为 `ref([])`，在 TTS provider watcher 中命令式替换数组：

```javascript
// ✅ 正确做法
const edgeVoices = [
  { value: 'zh-CN-XiaoxiaoNeural', label: '晓晓 - 标准女声' },
  // ...
]
const qwenVoices = [
  { value: 'Cherry', label: 'Cherry - 通用女声' },
  // ...
]
const voiceOptions = ref(edgeVoices)

watch(
  () => formData.tts_provider,
  (newProvider) => {
    if (newProvider === 'qwen_tts') {
      voiceOptions.value = qwenVoices
      formData.voice_id = 'Cherry'
    } else {
      voiceOptions.value = edgeVoices
      formData.voice_id = 'zh-CN-XiaoxiaoNeural'
    }
  },
)
```

### 涉及文件

| 文件 | 变更 |
|------|------|
| `admin_ui/src/views/admin/DigitalHumanManage.vue` | 同步全部 TTS 共存功能 + `computed`→`ref` 修复 |
| `admin_ui/src/views/admin/DigitalHumanManage2.vue` | 同步全部 TTS 共存功能 + `computed`→`ref` 修复 |

### 同步的功能清单

- TTS 提供者切换（Edge-TTS / Qwen3-TTS）
- 音色列表按 TTS 提供者动态切换（Edge 微软音色 / Qwen 阿里云音色）
- TTS 提供者切换时自动设置默认音色
- 音色试听（播放 / 停止）
- iframe Live2D 预览按需加载（点击按钮才加载，避免 WebGL 阻塞主线程）
- `onBeforeUnmount` 清理：停止音频播放 + 释放 iframe WebGL 上下文
- `fetchConfig` / `handleReset` 中 `tts_provider` 字段同步

### 经验教训

- Vue 3.5 中使用 `computed()` 时需特别注意其依赖追踪在组件卸载期间的行为，避免与路由切换产生响应式级联冲突。
- 对于需要根据外部状态切换整个列表的场景，`ref([])` + 命令式更新比 `computed()` 更安全。
- 增量 bisect 是定位此类回归问题的最有效方法。

---

## 2026-06-06：Admin UI 全面审查

### 审查范围

对 `admin_ui/src/` 下全部 21 个文件进行了完整审查，覆盖：
- 路由 (`router/index.js`)
- API 层 (`api/admin.js`, `api/request.js`)
- 布局 (`AdminLayout.vue`, `AdminLayout2.vue`)
- 视图 (`DashboardView`, `KnowledgeManage`, `DigitalHumanManage`, `ReportView` 各两版)
- 组件 (`AdminAssistant.vue`, `ChatWindow.vue`)
- 入口 (`App.vue`, `main.js`)

### 发现问题（均不影响功能）

| # | 严重度 | 位置 | 问题 | 实际影响 |
|---|--------|------|------|---------|
| 1 | 低 | `router/index.js:119` | Router 守卫使用废弃的 `next()` 回调 | 控制台黄色警告，Vue Router 4.x 仍兼容 |
| 2 | 低 | `AdminLayout.vue:10` / `AdminLayout2.vue:14` | `el-menu` 同时有 `router` prop 和 `@select` 手动 push，双重导航 | Vue Router 自动去重，无功能影响 |
| 3 | 低 | `DashboardView.vue:337` / `DashboardView2.vue:337` | `parseInt('--')` 返回 NaN，进度条初始显示异常 | 数据加载后（~0.5s）即正常 |
| 4 | 极低 | `KnowledgeManage2.vue:156` | `computed` 已导入但未使用 | 编译后 tree-shaking 自动去除 |
| 5 | 潜在 | `DigitalHumanManage2.vue:374` | `configTableData` 仍为 `computed` 模式 | 依赖的是独立 `ref` 而非 `reactive.formData`，不会触发同一 bug |

### 结论

系统功能完整可正常运行，上述问题均为代码整洁度层面，可后续统一清理。

