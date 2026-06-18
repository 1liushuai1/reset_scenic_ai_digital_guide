<template>
  <div class="knowledge-manage">
    <div class="page-header">
      <h2>知识库管理</h2>
      <p>上传和管理知识文档，支持 .txt/.pdf/.docx 格式</p>
    </div>

    <!-- 文件上传区域 -->
    <div class="card-wrapper">
      <el-card class="upload-card" shadow="never">
        <template #header>
          <div class="card-header">
            <span>上传文档</span>
          </div>
        </template>
        <el-upload
          ref="uploadRef"
          class="upload-demo"
          drag
          :auto-upload="false"
          :show-file-list="false"
          :on-change="handleFileSelect"
          accept=".txt,.pdf,.docx,.doc"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">拖拽文件到此处或 <em>点击选择文件</em></div>
          <div class="el-upload__tip">支持 .txt, .pdf, .docx 格式文件，单个文件不超过 50MB</div>
        </el-upload>
      </el-card>
    </div>

    <!-- 上传信息填写弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      title="上传文档"
      width="500px"
      :close-on-click-modal="false"
      @closed="handleDialogClosed"
    >
      <el-form ref="formRef" :model="uploadForm" :rules="formRules" label-width="100px">
        <el-form-item label="文档标题" prop="title">
          <el-input v-model="uploadForm.title" placeholder="请输入文档标题" />
        </el-form-item>
        <el-form-item label="文档分类" prop="category">
          <el-select v-model="uploadForm.category" placeholder="请选择文档分类" style="width: 100%">
            <el-option
              v-for="item in categoryOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="标签" prop="tags">
          <el-input v-model="uploadForm.tags" placeholder="多个标签用逗号分隔，例如: 历史,文化" />
        </el-form-item>
      </el-form>
      <div class="dialog-file-info" v-if="selectedFile">
        <el-icon style="margin-right: 4px; vertical-align: middle"><Document /></el-icon>
        <span style="vertical-align: middle">{{ selectedFile.name }}</span>
      </div>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="handleUploadConfirm" :loading="uploading"
          >确定上传</el-button
        >
      </template>
    </el-dialog>

    <!-- 文档预览弹窗 -->
    <el-dialog
      v-model="previewVisible"
      :title="previewDoc?.title || '文档预览'"
      width="680px"
      :close-on-click-modal="true"
    >
      <div v-if="previewDoc" class="preview-body">
        <div class="preview-meta">
          <el-tag :type="getCategoryTagType(previewDoc.category)" size="small">
            {{ getCategoryLabel(previewDoc.category) }}
          </el-tag>
          <span class="preview-info">
            {{ previewDoc.file_type?.toUpperCase() || '-' }}
            &nbsp;·&nbsp;
            {{ formatFileSize(previewDoc.file_size) }}
            &nbsp;·&nbsp;
            {{ formatDateTime(previewDoc.created_at) }}
          </span>
        </div>
        <div class="preview-content">
          <div v-if="previewDoc.content" class="content-text">{{ previewDoc.content }}</div>
          <div v-else class="content-empty">暂无文本内容</div>
        </div>
      </div>
    </el-dialog>

    <!-- 文档列表 -->
    <div class="card-wrapper">
      <el-card class="list-card" shadow="never">
        <template #header>
          <div class="card-header">
            <span>文档列表</span>
            <div class="header-actions">
              <el-input
                v-model="searchQuery"
                placeholder="搜索文档标题或分类"
                style="width: 200px; margin-right: 10px"
                @input="handleSearch"
              />
              <el-button type="primary" @click="fetchKnowledgeList">刷新</el-button>
            </div>
          </div>
        </template>

        <el-table
          v-loading="loading"
          :data="filteredDocuments"
          style="width: 100%"
          empty-text="暂无文档"
          :stripe="false"
        >
          <el-table-column prop="title" label="标题" min-width="200">
            <template #default="scope">
              <div class="title-cell title-link" @click="handlePreview(scope.row)">
                <el-icon style="margin-right: 8px"><Document /></el-icon>
                <span>{{ scope.row.title }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="category" label="分类" width="120">
            <template #default="scope">
              <el-tag :type="getCategoryTagType(scope.row.category)">
                {{ getCategoryLabel(scope.row.category) || '未分类' }}
              </el-tag>
            </template>
          </el-table-column>
        <el-table-column prop="file_type" label="文件类型" width="100">
          <template #default="scope">
            <span>{{ scope.row.file_type?.toUpperCase() || '-' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="file_size" label="文件大小" width="100">
          <template #default="scope">
            <span>{{ formatFileSize(scope.row.file_size) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="上传时间" width="180">
          <template #default="scope">
            <span>{{ formatDateTime(scope.row.created_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="scope">
            <el-button
              type="danger"
              size="small"
              @click="handleDelete(scope.row.id)"
              :loading="deletingId === scope.row.id"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
      </el-card>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { UploadFilled, Document } from '@element-plus/icons-vue'
import { getKnowledgeList, uploadKnowledge, deleteKnowledge } from '@/api/admin.js'

const loading = ref(false)
const documents = ref([])
const filteredDocuments = ref([])
const searchQuery = ref('')
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)
const deletingId = ref(null)
const previewVisible = ref(false)
const previewDoc = ref(null)

// ================== 文档预览 ==================
const handlePreview = (doc) => {
  previewDoc.value = doc
  previewVisible.value = true
}

// ================== 上传弹窗状态 ==================
const uploadRef = ref()
const formRef = ref()
const dialogVisible = ref(false)
const uploading = ref(false)
const selectedFile = ref(null)

const uploadForm = ref({
  title: '',
  category: '',
  tags: '',
})

const formRules = {
  title: [{ required: true, message: '请输入文档标题', trigger: 'blur' }],
  category: [{ required: true, message: '请选择文档分类', trigger: 'change' }],
}

const categoryOptions = [
  { value: 'scenic_intro', label: '景区介绍' },
  { value: 'history_culture', label: '历史文化' },
  { value: 'attraction', label: '景点详情' },
  { value: 'service', label: '服务设施' },
  { value: 'ticket', label: '票务信息' },
  { value: 'transport', label: '交通指南' },
  { value: 'other', label: '其他' },
]

// ================== 文档列表 ==================
const fetchKnowledgeList = async () => {
  loading.value = true
  try {
    const params = {
      page: currentPage.value,
      pageSize: pageSize.value,
    }
    const response = await getKnowledgeList(params)
    documents.value = response.results || response.data || response
    total.value = response.count || response.total || documents.value.length
    filteredDocuments.value = documents.value
  } catch (error) {
    ElMessage.error('获取文档列表失败: ' + (error.message || '未知错误'))
    documents.value = []
    filteredDocuments.value = []
  } finally {
    loading.value = false
  }
}

// 搜索文档
const handleSearch = () => {
  if (!searchQuery.value.trim()) {
    filteredDocuments.value = documents.value
    return
  }

  const query = searchQuery.value.toLowerCase().trim()
  filteredDocuments.value = documents.value.filter((doc) => {
    return (
      (doc.title && doc.title.toLowerCase().includes(query)) ||
      (doc.category && doc.category.toLowerCase().includes(query))
    )
  })
}

// ================== 文件选择 & 上传弹窗 ==================

/** 文件选择后验证并弹出填写弹窗 */
const handleFileSelect = (uploadFile) => {
  // 验证文件格式
  const allowedTypes = ['.txt', '.pdf', '.docx', '.doc']
  const fileExt = '.' + uploadFile.name.split('.').pop().toLowerCase()
  if (!allowedTypes.includes(fileExt)) {
    ElMessage.error('只支持 .txt, .pdf, .docx 格式文件')
    return false
  }

  // 验证文件大小
  const maxSize = 50 * 1024 * 1024
  if (uploadFile.size > maxSize) {
    ElMessage.error('文件大小不能超过 50MB')
    return false
  }

  // 保存文件引用并弹出对话框
  selectedFile.value = uploadFile

  // 默认标题 = 文件名去扩展名
  const nameParts = uploadFile.name.split('.')
  nameParts.pop()
  uploadForm.value.title = nameParts.join('.')
  uploadForm.value.category = ''
  uploadForm.value.tags = ''

  dialogVisible.value = true
  return false
}

/** 确定上传 */
const handleUploadConfirm = async () => {
  if (!selectedFile.value) {
    ElMessage.error('请选择文件')
    return
  }

  try {
    await formRef.value.validate()
  } catch {
    return
  }

  uploading.value = true
  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value.raw)
    formData.append('title', uploadForm.value.title)
    formData.append('category', uploadForm.value.category)

    // tags 转为 JSON 字符串数组
    if (uploadForm.value.tags.trim()) {
      const tagsArray = uploadForm.value.tags
        .split(',')
        .map((t) => t.trim())
        .filter((t) => t)
      formData.append('tags', JSON.stringify(tagsArray))
    }

    await uploadKnowledge(formData)
    ElMessage.success('上传成功')
    dialogVisible.value = false

    // 清空 el-upload 内部文件列表，允许重复选择同一文件
    nextTick(() => {
      if (uploadRef.value) {
        uploadRef.value.clearFiles()
      }
    })

    fetchKnowledgeList()
  } catch (error) {
    const respData = error.response?.data
    let errMsg = error.message || '上传失败'
    if (respData) {
      if (typeof respData === 'string') {
        errMsg = respData
      } else if (respData.error) {
        errMsg = respData.error
      } else {
        // DRF 字段级错误：取第一个错误消息
        const firstKey = Object.keys(respData)[0]
        if (firstKey) {
          const val = respData[firstKey]
          errMsg = Array.isArray(val) ? `${firstKey}: ${val[0]}` : `${firstKey}: ${val}`
        }
      }
    }
    ElMessage.error('上传失败: ' + errMsg)
  } finally {
    uploading.value = false
  }
}

/** 弹窗关闭后的清理 */
const handleDialogClosed = () => {
  // 清空 el-upload 内部文件列表，避免文件残留
  nextTick(() => {
    if (uploadRef.value) {
      uploadRef.value.clearFiles()
    }
  })
}

// 删除文档
const handleDelete = async (id) => {
  try {
    await ElMessageBox.confirm('确定要删除该文档吗？删除后将无法恢复。', '确认删除', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    })

    deletingId.value = id
    await deleteKnowledge(id)
    ElMessage.success('删除成功')
    fetchKnowledgeList()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败: ' + (error.message || '未知错误'))
    }
  } finally {
    deletingId.value = null
  }
}

// 分页处理
const handleSizeChange = (size) => {
  pageSize.value = size
  currentPage.value = 1
  fetchKnowledgeList()
}

const handleCurrentChange = (page) => {
  currentPage.value = page
  fetchKnowledgeList()
}

// 工具函数
const getCategoryLabel = (value) => {
  const item = categoryOptions.find((opt) => opt.value === value)
  return item ? item.label : value
}

const getCategoryTagType = (category) => {
  const types = {
    scenic_intro: 'primary',
    history_culture: 'success',
    attraction: 'warning',
    service: 'info',
    ticket: 'primary',
    transport: 'success',
    other: 'default',
  }
  return types[category] || 'default'
}

const formatFileSize = (bytes) => {
  if (!bytes) return '-'
  if (bytes < 1024) return bytes + ' B'
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
}

const formatDateTime = (datetime) => {
  if (!datetime) return '-'
  const date = new Date(datetime)
  return date.toLocaleString('zh-CN')
}

// 生命周期
onMounted(() => {
  fetchKnowledgeList()
})
</script>

<style scoped>
/* ========== 浅色主题 — 与深色版同等级精致度 ========== */
.knowledge-manage {
  height: calc(100vh - 60px);
  overflow-y: auto;
  padding: 24px;
  box-sizing: border-box;
  background: #f0f2f5;
  color: #303133;
}

/* 滚动条 */
.knowledge-manage::-webkit-scrollbar {
  width: 6px;
}
.knowledge-manage::-webkit-scrollbar-track {
  background: #e8e8e8;
  border-radius: 3px;
}
.knowledge-manage::-webkit-scrollbar-thumb {
  background: #c0c4cc;
  border-radius: 3px;
}
.knowledge-manage::-webkit-scrollbar-thumb:hover {
  background: #a0a4ac;
}

/* 页面标题 */
.page-header {
  margin-bottom: 24px;
}
.page-header h2 {
  margin: 0 0 8px 0;
  color: #1d2129;
  font-size: 24px;
  font-weight: 600;
}
.page-header p {
  margin: 0;
  color: #86909c;
  font-size: 14px;
}

/* 卡片容器 */
.card-wrapper {
  position: relative;
  border-radius: 8px;
  overflow: hidden;
  margin-bottom: 24px;
  background: #fff;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}

/* 卡片 */
:deep(.el-card) {
  background: transparent !important;
  border: none !important;
}
:deep(.el-card__header) {
  background: #fafbfc !important;
  border-bottom: 1px solid #e5e6eb !important;
  padding: 16px 20px !important;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 15px;
  font-weight: 500;
  color: #1d2129;
}

.header-actions {
  display: flex;
  align-items: center;
}

/* 上传拖拽区 */
:deep(.upload-demo .el-upload) {
  width: 100%;
}
:deep(.el-upload-dragger) {
  width: 100% !important;
  height: 180px !important;
  display: flex !important;
  flex-direction: column !important;
  justify-content: center !important;
  align-items: center !important;
  background: #fafbfc !important;
  border: 2px dashed #d0d5dd !important;
  border-radius: 8px !important;
  transition: border-color 0.3s, background 0.3s;
}
:deep(.el-upload-dragger:hover) {
  border-color: #165dff !important;
  background: #f0f5ff !important;
}
:deep(.el-upload__text) {
  color: #4e5969 !important;
}
:deep(.el-upload__text em) {
  color: #165dff;
  font-style: normal;
}
:deep(.el-upload__tip) {
  color: #86909c !important;
}

/* 输入框 */
:deep(.el-input__wrapper) {
  background: #fff !important;
  border: 1px solid #d0d5dd !important;
  border-radius: 6px !important;
  box-shadow: none !important;
  transition: border-color 0.3s;
}
:deep(.el-input__wrapper:hover) {
  border-color: #a0a7b4 !important;
}
:deep(.el-input__wrapper.is-focus) {
  border-color: #165dff !important;
  box-shadow: 0 0 0 2px rgba(22, 93, 255, 0.1) !important;
}

/* 表格 */
:deep(.el-table) {
  background: transparent !important;
  --el-table-border-color: #e5e6eb;
}
:deep(.el-table__header-wrapper th) {
  background: #f7f8fa !important;
  color: #4e5969 !important;
  font-weight: 600 !important;
  font-size: 13px !important;
  border-bottom: 1px solid #e5e6eb !important;
}
:deep(.el-table td) {
  color: #1d2129 !important;
  border-bottom: 1px solid #f0f1f3 !important;
  background: #fff !important;
}
:deep(.el-table__body tr:hover > td) {
  background: #f7f8fa !important;
}
:deep(.el-table__empty-text) {
  color: #86909c;
}

.title-cell {
  display: flex;
  align-items: center;
}

/* 按钮 */
:deep(.el-button--primary) {
  background: #165dff !important;
  border: none !important;
  border-radius: 6px !important;
}
:deep(.el-button--primary:hover) {
  background: #4080ff !important;
}
:deep(.el-button--danger) {
  border-radius: 6px !important;
}

/* 分页 */
.pagination-wrapper {
  display: flex;
  justify-content: center;
  margin-top: 24px;
}

/* 标题可点击 */
.title-link {
  cursor: pointer;
}
.title-link:hover span {
  color: #165dff;
}

/* 预览弹窗 */
.preview-body {
  padding: 4px 0;
}
.preview-meta {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid #e5e6eb;
}
.preview-info {
  font-size: 13px;
  color: #86909c;
}
.preview-content {
  max-height: 420px;
  overflow-y: auto;
  background: #f7f8fa;
  border-radius: 8px;
  padding: 16px 20px;
}
.content-text {
  font-size: 14px;
  line-height: 1.8;
  color: #1d2129;
  white-space: pre-wrap;
  word-break: break-all;
}
.content-empty {
  text-align: center;
  color: #86909c;
  padding: 40px 0;
}

/* 弹窗文件信息 */
.dialog-file-info {
  margin: 0 0 0 100px;
  padding: 8px 12px;
  background: #f7f8fa;
  border: 1px solid #e5e6eb;
  border-radius: 6px;
  font-size: 13px;
  color: #4e5969;
  display: inline-flex;
  align-items: center;
}
</style>
