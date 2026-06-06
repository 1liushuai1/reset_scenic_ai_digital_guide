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

          <el-form-item label="TTS 提供者" prop="tts_provider">
            <el-select
              v-model="formData.tts_provider"
              placeholder="请选择 TTS 提供者"
              style="width: 300px"
            >
              <el-option label="Edge-TTS（免费，微软晓晓）" value="edge_tts" />
              <el-option label="Qwen3-TTS（阿里云百炼，音质更好）" value="qwen_tts" />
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

    <!-- 数字人模型预览（按需加载，避免 WebGL 阻塞主线程） -->
    <div class="neon-border">
      <el-card class="preview-card" shadow="never">
        <template #header>
          <div class="card-header">
            <span>数字人模型预览</span>
            <el-button
              :type="iframeVisible ? 'warning' : 'primary'"
              size="small"
              @click="togglePreview"
            >
              {{ iframeVisible ? '关闭预览' : '加载预览' }}
            </el-button>
          </div>
        </template>
        <div class="model-preview-full" v-if="iframeVisible">
          <h4>当前预览：{{ getModelLabel(formData.model_identifier) }}</h4>
          <el-alert
            type="warning"
            :closable="false"
            show-icon
            style="margin-bottom: 12px;"
          >
            预览会占用较多 GPU 资源，切换页面前建议先关闭预览以保证流畅体验。
          </el-alert>
          <div class="preview-iframe-wrapper">
            <iframe
              ref="iframeRef"
              :src="previewIframeSrc"
              frameborder="0"
              width="100%"
              height="500px"
              scrolling="no"
              allow="autoplay; microphone; camera"
            ></iframe>
          </div>
        </div>
        <div v-else class="preview-placeholder">
          <p>点击「加载预览」查看数字人模型效果（会占用 GPU 资源）</p>
        </div>
      </el-card>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onBeforeUnmount, computed, watch } from 'vue'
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
  tts_provider: 'edge_tts',
  voice_id: 'zh-CN-XiaoxiaoNeural',
})

// 表单校验规则
const formRules = {
  model_identifier: [{ required: true, message: '请选择数字人模型', trigger: 'change' }],
  tts_provider: [{ required: true, message: '请选择 TTS 提供者', trigger: 'change' }],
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
const edgeVoices = [
  { value: 'zh-CN-XiaoxiaoNeural', label: '晓晓 - 标准女声' },
  { value: 'zh-CN-XiaoyiNeural', label: '晓伊 - 活泼女声' },
  { value: 'zh-CN-XiaochenNeural', label: '晓辰 - 温柔女声' },
  { value: 'zh-CN-XiaohanNeural', label: '晓涵 - 甜美女声' },
  { value: 'zh-CN-YunxiNeural', label: '云希 - 年轻男声' },
  { value: 'zh-CN-YunjianNeural', label: '云健 - 新闻男声' },
  { value: 'zh-CN-YunyangNeural', label: '云扬 - 深沉男声' },
]

const qwenVoices = [
  { value: 'Cherry', label: 'Cherry - 通用女声' },
  { value: 'Stella', label: 'Stella - 通用女声' },
  { value: 'Lucas', label: 'Lucas - 通用男声' },
  { value: 'William', label: 'William - 通用男声' },
  { value: 'Eva', label: 'Eva - 通用女声' },
]

const voiceOptions = ref(edgeVoices)

// TTS 提供者切换时自动切换默认音色和音色列表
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

// ================== 数字人预览（按需加载，避免 WebGL 阻塞主线程） ==================
const FLASK_BASE = 'http://localhost:5000'
const iframeRef = ref(null)
const iframeVisible = ref(false)
const previewIframeSrc = ref('')

function togglePreview() {
  iframeVisible.value = !iframeVisible.value
  if (iframeVisible.value) {
    previewIframeSrc.value = `${FLASK_BASE}/preview?model=${formData.model_identifier}&t=${Date.now()}`
  } else {
    previewIframeSrc.value = ''
  }
}

watch(
  () => formData.model_identifier,
  () => {
    if (iframeVisible.value) {
      previewIframeSrc.value = `${FLASK_BASE}/preview?model=${formData.model_identifier}&t=${Date.now()}`
    }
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
  const audioUrl = `http://localhost:5000/static/preview/${voiceId}.mp3`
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
    formData.tts_provider = res.tts_provider || 'edge_tts'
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
    formData.tts_provider = currentConfig.value.tts_provider || 'edge_tts'
    formData.voice_id = currentConfig.value.voice_id || 'zh-CN-XiaoxiaoNeural'
  } else {
    formData.model_identifier = 'kei_vowels_pro'
    formData.tts_provider = 'edge_tts'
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
  const all = [...edgeVoices, ...qwenVoices]
  const v = all.find((x) => x.value === val)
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

onBeforeUnmount(() => {
  // 停止正在播放的试听音频
  if (currentAudio) {
    currentAudio.pause()
    currentAudio = null
    voicePlaying.value = false
    voiceLoading.value = false
  }
  // 清空 iframe src 释放 WebGL
  if (iframeRef.value) {
    iframeRef.value.src = ''
  }
})
</script>

<style scoped>
/* ========== 深灰色主题 - 与左侧导航栏完全统一 ========== */
.digital-human-manage {
  /* 核心修复：只保留 min-height，去掉固定高度和滚动 */
  min-height: calc(100vh - 60px);
  padding: 24px;
  box-sizing: border-box;
  background: #1e1e1e;
  color: #ffffff;
}

/* 页面标题 */
.page-header {
  margin-bottom: 24px;
}
.page-header h2 {
  margin: 0 0 8px 0;
  color: #fff;
  font-size: 24px;
  font-weight: 600;
}
.page-header p {
  margin: 0;
  color: #aaa;
  font-size: 14px;
}

/* 卡片容器 */
.neon-border {
  position: relative;
  border-radius: 6px;
  overflow: hidden;
  margin-bottom: 24px;
  background: #252525;
}

/* 卡片 */
:deep(.el-card) {
  background: transparent !important;
  border: none !important;
  color: #fff !important;
}
:deep(.el-card__header) {
  background: transparent !important;
  border-bottom: 1px solid #333 !important;
  color: #fff !important;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  color: #fff;
  font-size: 16px;
  font-weight: 500;
}

/* 表单样式 */
:deep(.el-form-item__label) {
  color: #fff !important;
}
:deep(.el-input__wrapper),
:deep(.el-select__wrapper) {
  background: #2b2b2b !important;
  border: 1px solid #444 !important;
  color: #fff !important;
}
:deep(.el-input__inner),
:deep(.el-select__selected-item) {
  color: #fff !important;
}

.form-tip {
  margin-top: 6px;
  color: #aaa;
  font-size: 12px;
}

/* 当前配置 */
.current-config {
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px solid #333;
}
.current-config h3 {
  margin: 0 0 14px 0;
  color: #fff;
  font-size: 16px;
  font-weight: 500;
}

/* 表格 */
:deep(.transparent-config-table) {
  background: transparent !important;
}
:deep(.transparent-config-table .el-table__cell) {
  border-color: #333 !important;
  background: #252525 !important;
  color: #fff !important;
  text-align: center;
}
:deep(.transparent-config-table .el-table__header .el-table__cell) {
  background: #2b2b2b !important;
  font-weight: bold;
}

/* 预览区域 */
.model-preview-full {
  width: 100%;
}
.model-preview-full h4 {
  margin: 0 0 15px 0;
  color: #fff;
  font-size: 16px;
}
.preview-iframe-wrapper {
  border: 1px solid #333;
  border-radius: 6px;
  overflow: hidden;
  background: #2b2b2b;
}
.preview-iframe-wrapper iframe {
  display: block;
  width: 100%;
  height: 1000px;
}

/* 预览占位 */
.preview-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 200px;
  background: #2b2b2b;
  border: 2px dashed #444;
  border-radius: 8px;
  color: #aaa;
  font-size: 14px;
}

/* 语音选择按钮 */
.voice-select-wrapper {
  display: flex;
  align-items: center;
  gap: 10px;
}
</style>
