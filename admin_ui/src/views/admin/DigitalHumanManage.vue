<template>
  <div class="digital-human-manage">
    <div class="page-header">
      <h2>数字人配置</h2>
      <p>配置数字人模型和语音合成参数</p>
    </div>

    <el-card class="config-card">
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
        <el-descriptions border :column="2">
          <el-descriptions-item label="数字人模型">
            {{ getModelLabel(currentConfig.model_identifier) }}
          </el-descriptions-item>
          <el-descriptions-item label="语音音色">
            {{ getVoiceLabel(currentConfig.voice_id) }}
          </el-descriptions-item>
          <el-descriptions-item label="更新时间" v-if="currentConfig.updated_at">
            {{ formatDateTime(currentConfig.updated_at) }}
          </el-descriptions-item>
        </el-descriptions>
      </div>
    </el-card>

    <!-- 模型预览（按需加载，避免 WebGL 阻塞主线程） -->
    <el-card class="preview-card">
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
            height="950px"
            scrolling="no"
          ></iframe>
        </div>
      </div>
      <div v-else class="preview-placeholder">
        <p>点击「加载预览」查看数字人模型效果（会占用 GPU 资源）</p>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Headset } from '@element-plus/icons-vue'
import { getDigitalHuman, updateDigitalHuman } from '@/api/admin.js'

const formRef = ref()
const loading = ref(false)
const saving = ref(false)
const currentConfig = ref(null)

const formData = reactive({
  model_identifier: 'kei_vowels_pro',
  tts_provider: 'edge_tts',
  voice_id: 'zh-CN-XiaoxiaoNeural',
})

// 音色试听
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

// TTS 提供者切换时，自动切到该提供者的默认音色
watch(
  () => formData.tts_provider,
  (newProvider) => {
    formData.voice_id = newProvider === 'qwen_tts' ? 'Cherry' : 'zh-CN-XiaoxiaoNeural'
  },
)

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

// 模型预览（默认关闭，按需加载避免 WebGL 阻塞主线程）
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

const formRules = {
  model_identifier: [{ required: true, message: '请选择数字人模型', trigger: 'change' }],
  tts_provider: [{ required: true, message: '请选择 TTS 提供者', trigger: 'change' }],
  voice_id: [{ required: true, message: '请选择语音音色', trigger: 'change' }],
}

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

const edgeTtsVoiceOptions = [
  { value: 'zh-CN-XiaoxiaoNeural', label: '晓晓 - 标准女声' },
  { value: 'zh-CN-XiaoyiNeural', label: '晓伊 - 活泼女声' },
  { value: 'zh-CN-XiaochenNeural', label: '晓辰 - 温柔女声' },
  { value: 'zh-CN-XiaohanNeural', label: '晓涵 - 甜美女声' },
  { value: 'zh-CN-YunxiNeural', label: '云希 - 年轻男声' },
  { value: 'zh-CN-YunjianNeural', label: '云健 - 新闻男声' },
  { value: 'zh-CN-YunyangNeural', label: '云扬 - 深沉男声' },
]

const qwenTtsVoiceOptions = [
  { value: 'Cherry', label: 'Cherry - 通用女声' },
  { value: 'Stella', label: 'Stella - 通用女声' },
  { value: 'Lucas', label: 'Lucas - 通用男声' },
  { value: 'William', label: 'William - 通用男声' },
  { value: 'Eva', label: 'Eva - 通用女声' },
  { value: 'Lily', label: 'Lily - 通用女声' },
  { value: 'Rose', label: 'Rose - 通用女声' },
  { value: 'Jack', label: 'Jack - 通用男声' },
]

const voiceOptions = computed(() => {
  return formData.tts_provider === 'qwen_tts' ? qwenTtsVoiceOptions : edgeTtsVoiceOptions
})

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
    ElMessage.error('获取失败：' + err.message)
  } finally {
    loading.value = false
  }
}

const handleSave = async () => {
  try {
    await formRef.value.validate()
  } catch {
    ElMessage.error('请完成配置')
    return
  }
  saving.value = true
  try {
    const res = await updateDigitalHuman(formData)
    currentConfig.value = res
    ElMessage.success('保存成功')
  } catch (err) {
    ElMessage.error('保存失败：' + err.message)
  } finally {
    saving.value = false
  }
}

const handleReset = () => {
  if (currentConfig.value) {
    formData.model_identifier = currentConfig.value.model_identifier
    formData.tts_provider = currentConfig.value.tts_provider || 'edge_tts'
    formData.voice_id = currentConfig.value.voice_id
  } else {
    formData.model_identifier = 'kei_vowels_pro'
    formData.tts_provider = 'edge_tts'
    formData.voice_id = 'zh-CN-XiaoxiaoNeural'
  }
  ElMessage.info('已重置')
}

const getModelLabel = (val) => {
  const m = modelOptions.find((x) => x.value === val)
  return m ? m.label : val
}

const getVoiceLabel = (val) => {
  const v = voiceOptions.find((x) => x.value === val)
  return v ? v.label : val
}

const formatDateTime = (dt) => (dt ? new Date(dt).toLocaleString('zh-CN') : '-')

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
  // 清空 iframe src 释放 WebGL（不修改响应式状态，避免触发二次渲染导致 parentNode 报错）
  if (iframeRef.value) {
    iframeRef.value.src = ''
  }
})
</script>

<style scoped>
.digital-human-manage {
  padding: 20px;
}

.page-header {
  margin-bottom: 24px;
}

.page-header h2 {
  margin: 0 0 8px 0;
  font-size: 24px;
  color: #303133;
}

.page-header p {
  margin: 0;
  color: #909399;
  font-size: 14px;
}

.config-card {
  margin-bottom: 24px;
}

.form-tip {
  margin-top: 8px;
  color: #909399;
  font-size: 12px;
}

.current-config {
  margin-top: 30px;
  padding-top: 20px;
  border-top: 1px solid #e6e6e6;
}

.current-config h3 {
  margin: 0 0 15px 0;
  font-size: 16px;
  color: #303133;
}

/* 模型预览全屏 */
.model-preview-full {
  width: 100%;
}

.model-preview-full h4 {
  margin: 0 0 15px 0;
  font-size: 16px;
  color: #303133;
}

.preview-iframe-wrapper {
  border: 1px solid #dcdfe6;
  border-radius: 12px;
  overflow: hidden;
  background: #0f172a;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
}

.preview-iframe-wrapper iframe {
  display: block;
  width: 100%;
}

.preview-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 200px;
  background: #f5f7fa;
  border: 2px dashed #dcdfe6;
  border-radius: 8px;
  color: #909399;
  font-size: 14px;
}

.voice-select-wrapper {
  display: flex;
  align-items: center;
  gap: 8px;
}
</style>
