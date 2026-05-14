<template>
  <div class="digital-human-manage" ref="scrollContainer">
    <div class="page-header">
      <h2>数字人配置</h2>
      <p>配置数字人模型和语音合成参数</p>
    </div>

    <!-- 配置编辑卡片 -->
    <div class="neon-border">
      <el-card class="config-card" shadow="never">
        <template #header>
          <div class="card-header">
            <span>配置编辑</span>
          </div>
        </template>

        <el-form
          ref="formRef"
          :model="formData"
          :rules="formRules"
          label-width="120px"
          v-loading="loading"
        >
          <el-form-item label="数字人模型" prop="model_identifier">
            <el-select
              v-model="formData.model_identifier"
              placeholder="请选择数字人模型"
              style="width: 300px"
            >
              <el-option
                v-for="item in modelOptions"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="语音音色" prop="voice_id">
            <div class="voice-select-wrapper">
              <el-select
                v-model="formData.voice_id"
                placeholder="请选择语音音色"
                style="width: 300px"
              >
                <el-option
                  v-for="item in voiceOptions"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
              <el-button
                size="small"
                :type="voicePlaying ? 'warning' : 'default'"
                :loading="voiceLoading"
                :icon="Headset"
                @click="previewVoice"
              >
                {{ voicePlaying ? '播放中' : '试听' }}
              </el-button>
            </div>
            <div class="form-tip">点击「试听」播放预览音色</div>
          </el-form-item>

          <el-form-item>
            <el-button type="primary" @click="handleSave" :loading="saving">
              {{ saving ? '保存中...' : '保存配置' }}
            </el-button>
            <el-button @click="handleReset">重置</el-button>
            <el-button @click="fetchConfig">刷新配置</el-button>
          </el-form-item>
        </el-form>

        <div class="current-config" v-if="currentConfig">
          <h3>当前配置</h3>
          <el-table
            :data="configTableData"
            border
            class="transparent-config-table"
            style="width: 100%"
            :stripe="false"
          >
            <el-table-column label="配置项" prop="key" width="150" />
            <el-table-column label="值" prop="value" />
          </el-table>
        </div>
      </el-card>
    </div>

    <!-- 数字人模型预览卡片（iframe），已调整高度 -->
    <div class="neon-border">
      <el-card class="preview-card" shadow="never">
        <template #header>
          <div class="card-header">
            <span>数字人模型预览</span>
          </div>
        </template>
        <div class="model-preview-full">
          <h4>当前预览：{{ getModelLabel(formData.model_identifier) }}</h4>
          <div class="preview-iframe-wrapper">
            <!-- 修改 iframe 高度：从 750px 增加到 1000px，以适应完整内容 -->
            <iframe
              :src="previewIframeSrc"
              frameborder="0"
              width="100%"
              height="1000px"
              scrolling="no"
              allow="autoplay; microphone; camera"
            ></iframe>
          </div>
        </div>
      </el-card>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Headset } from '@element-plus/icons-vue'
import { getDigitalHuman, updateDigitalHuman } from '@/api/admin.js'

// 表单引用
const formRef = ref()
const loading = ref(false)
const saving = ref(false)
const currentConfig = ref(null)
const scrollContainer = ref(null)

// 表单数据
const formData = reactive({
  model_identifier: 'kei_vowels_pro',
  voice_id: 'zh-CN-XiaoxiaoNeural',
})

// 表单校验规则
const formRules = {
  model_identifier: [{ required: true, message: '请选择数字人模型', trigger: 'change' }],
  voice_id: [{ required: true, message: '请选择语音音色', trigger: 'change' }],
}

// 模型选项
const modelOptions = [
  { value: 'kei_vowels_pro', label: 'Kei Vowels Pro' },
  { value: 'Hiyori', label: 'Hiyori' },
  { value: 'March7th', label: 'March7th' },
  { value: 'pachan', label: 'Pachan' },
  { value: 'tsumiki', label: 'Tsumiki' },
  { value: 'haru_greeter_pro_jp', label: 'Haru Greeter Pro JP' },
  { value: 'miara_pro_en', label: 'Miara Pro EN' },
  { value: 'natori_pro_zh', label: 'Natori Pro ZH' },
]

// 语音音色选项
const voiceOptions = [
  { value: 'zh-CN-XiaoxiaoNeural', label: '晓晓 - 女声 (zh-CN-XiaoxiaoNeural)' },
  { value: 'zh-CN-XiaoyiNeural', label: '晓伊 - 女声 (zh-CN-XiaoyiNeural)' },
  { value: 'zh-CN-YunxiNeural', label: '云希 - 男声 (zh-CN-YunxiNeural)' },
  { value: 'zh-CN-YunjianNeural', label: '云健 - 新闻男声 (zh-CN-YunjianNeural)' },
  { value: 'zh-CN-YunyangNeural', label: '云扬 - 男声 (zh-CN-YunyangNeural)' },
]

// ================== 数字人预览（iframe） ==================
const FLASK_BASE = 'http://127.0.0.1:5000'
const previewIframeSrc = ref(
  `${FLASK_BASE}/preview?model=${formData.model_identifier}&t=${Date.now()}`,
)

watch(
  () => formData.model_identifier,
  () => {
    previewIframeSrc.value = `${FLASK_BASE}/preview?model=${formData.model_identifier}&t=${Date.now()}`
  },
)

// ================== 音色试听 ==================
const voicePlaying = ref(false)
const voiceLoading = ref(false)
let currentAudio = null

const previewVoice = () => {
  if (currentAudio) {
    currentAudio.pause()
    currentAudio = null
    voicePlaying.value = false
    voiceLoading.value = false
    return
  }

  const voiceId = formData.voice_id
  const audioUrl = `http://127.0.0.1:5000/static/preview/${voiceId}.mp3`
  voiceLoading.value = true
  const audio = new Audio(audioUrl)

  audio.onerror = () => {
    voiceLoading.value = false
    voicePlaying.value = false
    currentAudio = null
    ElMessage.warning('暂无可试听音频')
  }

  audio.onended = () => {
    voicePlaying.value = false
    voiceLoading.value = false
    currentAudio = null
  }

  audio
    .play()
    .then(() => {
      voiceLoading.value = false
      voicePlaying.value = true
    })
    .catch(() => {
      voiceLoading.value = false
      voicePlaying.value = false
      currentAudio = null
      ElMessage.warning('音频播放失败')
    })

  currentAudio = audio
}

// 切换音色时停止正在播放的音频
watch(
  () => formData.voice_id,
  () => {
    if (currentAudio) {
      currentAudio.pause()
      currentAudio = null
      voicePlaying.value = false
      voiceLoading.value = false
    }
  },
)

// ================== 配置获取与保存 ==================
const fetchConfig = async () => {
  loading.value = true
  try {
    const res = await getDigitalHuman()
    currentConfig.value = res
    formData.model_identifier = res.model_identifier || 'kei_vowels_pro'
    formData.voice_id = res.voice_id || 'zh-CN-XiaoxiaoNeural'
    ElMessage.success('配置获取成功')
  } catch (err) {
    ElMessage.error('获取配置失败：' + (err.message || '未知错误'))
  } finally {
    loading.value = false
  }
}

const handleSave = async () => {
  try {
    await formRef.value.validate()
  } catch {
    ElMessage.error('请正确填写配置信息')
    return
  }
  saving.value = true
  try {
    const res = await updateDigitalHuman(formData)
    currentConfig.value = res
    ElMessage.success('配置保存成功')
  } catch (err) {
    ElMessage.error('保存配置失败：' + (err.message || '未知错误'))
  } finally {
    saving.value = false
  }
}

const handleReset = () => {
  if (currentConfig.value) {
    formData.model_identifier = currentConfig.value.model_identifier || 'kei_vowels_pro'
    formData.voice_id = currentConfig.value.voice_id || 'zh-CN-XiaoxiaoNeural'
  } else {
    formData.model_identifier = 'kei_vowels_pro'
    formData.voice_id = 'zh-CN-XiaoxiaoNeural'
  }
  ElMessage.info('配置已重置')
}

// 辅助函数
const getModelLabel = (val) => {
  const m = modelOptions.find((x) => x.value === val)
  return m ? m.label : val
}

const getVoiceLabel = (val) => {
  const v = voiceOptions.find((x) => x.value === val)
  return v ? v.label : val
}

const formatDateTime = (datetime) => {
  if (!datetime) return '-'
  const date = new Date(datetime)
  return date.toLocaleString('zh-CN')
}

// 当前配置表格数据
const configTableData = computed(() => [
  { key: '数字人模型', value: getModelLabel(currentConfig.value?.model_identifier) || '-' },
  { key: '语音音色', value: getVoiceLabel(currentConfig.value?.voice_id) || '-' },
  { key: '更新时间', value: formatDateTime(currentConfig.value?.updated_at) || '-' },
])

// 生命周期
onMounted(() => {
  fetchConfig()
})
</script>

<style scoped>
:root {
  --el-text-color-primary: #ffffff !important;
  --el-text-color-secondary: #ffffff !important;
  --el-text-color-placeholder: #ffffff !important;
}

.digital-human-manage {
  height: calc(100vh - 60px);
  overflow-y: auto;
  padding: 24px;
  box-sizing: border-box;
  background: radial-gradient(
    circle at 30% 10%,
    rgba(0, 30, 60, 0.9) 0%,
    rgba(5, 10, 30, 0.95) 60%,
    #020617 100%
  );
  position: relative;
  color: #ffffff;
}

/* 动态星空光点 */
.digital-human-manage::before {
  content: '';
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-image:
    radial-gradient(2px 2px at 20% 30%, #00f0ff, rgba(0, 0, 0, 0)),
    radial-gradient(2px 2px at 80% 70%, #ff00ff, rgba(0, 0, 0, 0)),
    radial-gradient(1px 1px at 40% 90%, #ffffff, rgba(0, 0, 0, 0)),
    radial-gradient(3px 3px at 90% 20%, #00f0ff, rgba(0, 0, 0, 0));
  background-size:
    200px 200px,
    300px 300px,
    250px 250px,
    400px 400px;
  background-repeat: no-repeat;
  opacity: 0.3;
  pointer-events: none;
  animation: starMove 20s linear infinite;
  z-index: 0;
}
@keyframes starMove {
  0% {
    background-position:
      0% 0%,
      0% 0%,
      0% 0%,
      0% 0%;
  }
  100% {
    background-position:
      100% 100%,
      80% 60%,
      50% 80%,
      70% 30%;
  }
}

/* 滚动条 */
.digital-human-manage::-webkit-scrollbar {
  width: 8px;
}
.digital-human-manage::-webkit-scrollbar-track {
  background: rgba(10, 20, 40, 0.6);
  border-radius: 4px;
}
.digital-human-manage::-webkit-scrollbar-thumb {
  background: linear-gradient(180deg, #00f0ff, #ff00ff);
  border-radius: 4px;
  box-shadow: 0 0 8px #00f0ff;
}

.page-header {
  margin-bottom: 24px;
  position: relative;
  z-index: 2;
}
.page-header h2 {
  margin: 0 0 8px 0;
  color: #ffffff;
  font-size: 28px;
  font-weight: 700;
  text-shadow:
    0 0 10px #00f0ff,
    0 0 20px #00f0ff,
    0 0 30px #ff00ff;
  letter-spacing: 1px;
  animation: titleGlow 2s ease-in-out infinite alternate;
}
@keyframes titleGlow {
  from {
    text-shadow:
      0 0 5px #00f0ff,
      0 0 10px #ff00ff;
  }
  to {
    text-shadow:
      0 0 15px #00f0ff,
      0 0 25px #ff00ff,
      0 0 35px #00f0ff;
  }
}
.page-header p {
  margin: 0;
  color: #cfe6ff;
  font-size: 14px;
  letter-spacing: 1px;
}

.neon-border {
  position: relative;
  border-radius: 16px;
  overflow: hidden;
  margin-bottom: 24px;
  transition:
    transform 0.3s ease,
    box-shadow 0.3s ease;
}
.neon-border:hover {
  transform: translateY(-4px);
  box-shadow: 0 0 20px rgba(0, 240, 255, 0.4);
}

:deep(.el-card) {
  background: transparent !important;
  border: none !important;
  box-shadow: none !important;
  position: relative;
  z-index: 2;
}
:deep(.el-card__header) {
  background: transparent !important;
  border-bottom: 1px solid rgba(0, 240, 255, 0.2) !important;
  color: #ffffff !important;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  color: #ffffff;
  font-size: 16px;
  font-weight: 600;
  text-shadow: 0 0 6px #00f0ff;
}

:deep(.el-form-item__label) {
  color: #cfe6ff !important;
}
:deep(.el-input__wrapper),
:deep(.el-select__wrapper) {
  background: rgba(10, 18, 45, 0.95) !important;
  border: 1px solid rgba(0, 238, 255, 0.815) !important;
  color: #ffffff !important;
}
:deep(.el-input__inner),
:deep(.el-select__selected-item) {
  color: #ffffff !important;
}
.el-button {
  border-radius: 8px !important;
  padding: 8px 16px !important;
}

.form-tip {
  margin-top: 6px;
  color: #8899b8;
  font-size: 12px;
}

.current-config {
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px solid rgba(0, 240, 255, 0.2);
}
.current-config h3 {
  margin: 0 0 14px 0;
  color: #ffffff;
  font-size: 16px;
  font-weight: 500;
  text-shadow: 0 0 5px #00f0ff;
}

/* 表格核心样式 */
:deep(.transparent-config-table) {
  --el-table-header-text-color: #00f0ff !important;
  --el-table-text-color: #00f0ff !important;
  --el-table-row-hover-bg-color: transparent !important;
  --el-table-bg-color: transparent !important;
  --el-table-tr-bg-color: transparent !important;
}
:deep(.transparent-config-table .el-table__body) {
  background-color: transparent !important;
}
:deep(.transparent-config-table .el-table__cell) {
  border-color: rgba(0, 240, 255, 0.3) !important;
  background: transparent !important;
  color: #00f0ff !important;
  font-weight: 500 !important;
  padding: 12px 0 !important;
  text-align: center;
}
:deep(.transparent-config-table .el-table__header .el-table__cell) {
  background: transparent !important;
  font-weight: 700 !important;
}

/* 预览区域 iframe */
.model-preview-full {
  width: 100%;
}
.model-preview-full h4 {
  margin: 0 0 15px 0;
  color: #ffffff;
  font-size: 16px;
  font-weight: 500;
  text-shadow: 0 0 4px #00f0ff;
}
.preview-iframe-wrapper {
  border: 1px solid rgba(0, 240, 255, 0.3);
  border-radius: 12px;
  overflow: hidden;
  background: #0f172a;
  box-shadow: 0 0 15px rgba(0, 240, 255, 0.2);
}
.preview-iframe-wrapper iframe {
  display: block;
  width: 100%;
  /* ✅ 调整高度以完整显示数字人模型 */
  height: 1000px;
}

/* 语音选择器内联按钮 */
.voice-select-wrapper {
  display: flex;
  align-items: center;
  gap: 10px;
}
</style>

<style>
/* 全局流动边框动画 */
.digital-human-manage .neon-border::before {
  content: '';
  position: absolute;
  inset: -2px;
  background: linear-gradient(90deg, #00f0ff, #ff00ff, #00f0ff, #ff00ff);
  background-size: 400% 400%;
  z-index: 0;
  border-radius: 18px;
  animation: adminBorderRotate 3s linear infinite;
  filter: blur(1px);
}
.digital-human-manage .neon-border::after {
  content: '';
  position: absolute;
  inset: 2px;
  background: rgba(10, 18, 45, 0.95);
  border-radius: 14px;
  z-index: 1;
}
@keyframes adminBorderRotate {
  0% {
    background-position: 0% 50%;
  }
  50% {
    background-position: 100% 50%;
  }
  100% {
    background-position: 0% 50%;
  }
}
</style>
