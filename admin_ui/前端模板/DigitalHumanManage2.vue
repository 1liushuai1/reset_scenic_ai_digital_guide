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

        <el-form-item label="语音音色" prop="voice_id">
          <el-select v-model="formData.voice_id" placeholder="请选择语音音色" style="width: 300px">
            <el-option
              v-for="item in voiceOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
          <div class="form-tip">使用 Edge-TTS 语音合成</div>
        </el-form-item>

        <el-form-item>
          <el-button type="primary" @click="handleSave" :loading="saving">
            {{ saving ? '保存中...' : '保存配置' }}
          </el-button>
          <el-button @click="handleReset">重置</el-button>
          <el-button @click="fetchConfig">刷新配置</el-button>
        </el-form-item>
      </el-form>

      <!-- 当前配置展示 -->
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

    <!-- 预览区域 -->
    <el-card class="preview-card">
      <template #header>
        <div class="card-header">
          <span>预览</span>
        </div>
      </template>
      <div class="preview-content">
        <div class="model-preview">
          <h4>数字人模型：{{ getModelLabel(formData.model_identifier) }}</h4>
          <div class="preview-placeholder">
            <el-icon size="60" color="#409EFF"><User /></el-icon>
            <p>{{ getModelLabel(formData.model_identifier) }}</p>
          </div>
        </div>
        <div class="voice-preview">
          <h4>语音音色：{{ getVoiceLabel(formData.voice_id) }}</h4>
          <div class="preview-placeholder">
            <el-icon size="60" color="#67C23A"><Headset /></el-icon>
            <p>{{ getVoiceLabel(formData.voice_id) }}</p>
          </div>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { User, Headset } from '@element-plus/icons-vue'
import { getDigitalHuman, updateDigitalHuman } from '@/api/admin.js'

const formRef = ref()
const loading = ref(false)
const saving = ref(false)
const currentConfig = ref(null)

// 表单数据
const formData = reactive({
  model_identifier: 'kei_vowels_pro',
  voice_id: 'zh-CN-XiaoxiaoNeural',
})

// 验证规则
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

// 语音音色选项（Edge-TTS 常见音色）
const voiceOptions = [
  { value: 'zh-CN-XiaoxiaoNeural', label: '晓晓 - 女声 (zh-CN-XiaoxiaoNeural)' },
  { value: 'zh-CN-YunxiNeural', label: '云希 - 男声 (zh-CN-YunxiNeural)' },
  { value: 'zh-CN-YunyangNeural', label: '云扬 - 男声 (zh-CN-YunyangNeural)' },
  { value: 'zh-CN-XiaoyiNeural', label: '晓伊 - 女声 (zh-CN-XiaoyiNeural)' },
]

// 获取配置
const fetchConfig = async () => {
  loading.value = true
  try {
    const response = await getDigitalHuman()
    currentConfig.value = response
    formData.model_identifier = response.model_identifier || 'kei_vowels_pro'
    formData.voice_id = response.voice_id || 'zh-CN-XiaoxiaoNeural'
    ElMessage.success('配置获取成功')
  } catch (error) {
    ElMessage.error('获取配置失败: ' + (error.message || '未知错误'))
  } finally {
    loading.value = false
  }
}

// 保存配置
const handleSave = async () => {
  try {
    await formRef.value.validate()
  } catch (error) {
    ElMessage.error('请正确填写配置信息')
    return
  }

  saving.value = true
  try {
    const response = await updateDigitalHuman(formData)
    currentConfig.value = response
    ElMessage.success('配置保存成功')
  } catch (error) {
    ElMessage.error('保存配置失败: ' + (error.message || '未知错误'))
  } finally {
    saving.value = false
  }
}

// 重置表单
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

// 获取模型显示标签
const getModelLabel = (value) => {
  const model = modelOptions.find((item) => item.value === value)
  return model ? model.label : value
}

// 获取语音显示标签
const getVoiceLabel = (value) => {
  const voice = voiceOptions.find((item) => item.value === value)
  return voice ? voice.label : value
}

// 格式化日期时间
const formatDateTime = (datetime) => {
  if (!datetime) return '-'
  const date = new Date(datetime)
  return date.toLocaleString('zh-CN')
}

// 初始化
onMounted(() => {
  fetchConfig()
})
</script>

<style scoped>
/* 修复滚动问题：让 .digital-human-manage 成为滚动容器 */
.digital-human-manage {
  height: calc(100vh - 60px); /* 请将 60px 改为您的顶部导航栏实际高度 */
  overflow-y: auto;
  padding: 20px;
  box-sizing: border-box;
}

/* 确保全局 body 不滚动 */
:global(html),
:global(body) {
  margin: 0;
  padding: 0;
  height: 100%;
  overflow: hidden;
}

/* 原有样式保持不变 */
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
  color: #303133;
  font-size: 16px;
}

.preview-card {
  margin-bottom: 24px;
}

.preview-content {
  display: flex;
  gap: 40px;
}

.model-preview,
.voice-preview {
  flex: 1;
}

.model-preview h4,
.voice-preview h4 {
  margin: 0 0 15px 0;
  color: #303133;
  font-size: 16px;
}

.preview-placeholder {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 180px;
  border: 1px dashed #dcdfe6;
  border-radius: 8px;
  background-color: #f5f7fa;
  color: #606266;
}

.preview-placeholder p {
  margin: 10px 0 0 0;
  font-size: 14px;
}

@media (max-width: 768px) {
  .preview-content {
    flex-direction: column;
    gap: 20px;
  }
}
</style>
