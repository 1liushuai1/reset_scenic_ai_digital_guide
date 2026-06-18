<template>
  <div class="knowledge-manage" ref="scrollContainer">
    <div class="page-header">
      <h2>知识库管理</h2>
      <p>上传和管理知识文档，支持 .txt/.pdf/.docx 格式</p>
    </div>

    <!-- 文件上传区域（手动上传 + 弹窗填写信息） -->
    <div class="neon-border">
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
    <div class="neon-border">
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
import { ref, computed, onMounted, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { UploadFilled, Document } from '@element-plus/icons-vue'
import { getKnowledgeList, uploadKnowledge, deleteKnowledge } from '@/api/admin.js'

// ================== 滚动容器（预留） ==================
const scrollContainer = ref(null)

// ================== 文档列表相关 ==================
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

const handlePreview = (doc) => {
  previewDoc.value = doc
  previewVisible.value = true
}

// ================== 上传弹窗相关 ==================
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

// ================== 文档列表获取 ==================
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

// 搜索
const handleSearch = () => {
  const query = searchQuery.value.toLowerCase().trim()
  if (!query) {
    filteredDocuments.value = documents.value
    return
  }
  filteredDocuments.value = documents.value.filter((doc) => {
    return (
      (doc.title && doc.title.toLowerCase().includes(query)) ||
      (doc.category && doc.category.toLowerCase().includes(query))
    )
  })
}

// 分页
const handleSizeChange = (size) => {
  pageSize.value = size
  currentPage.value = 1
  fetchKnowledgeList()
}

const handleCurrentChange = (page) => {
  currentPage.value = page
  fetchKnowledgeList()
}

// ================== 文件选择与上传弹窗 ==================
const handleFileSelect = (uploadFile) => {
  // 验证格式
  const allowedTypes = ['.txt', '.pdf', '.docx', '.doc']
  const fileExt = '.' + uploadFile.name.split('.').pop().toLowerCase()
  if (!allowedTypes.includes(fileExt)) {
    ElMessage.error('只支持 .txt, .pdf, .docx 格式文件')
    return false
  }
  // 验证大小
  if (uploadFile.size > 50 * 1024 * 1024) {
    ElMessage.error('文件大小不能超过 50MB')
    return false
  }

  selectedFile.value = uploadFile
  // 默认标题取文件名（不含扩展名）
  const nameParts = uploadFile.name.split('.')
  nameParts.pop()
  uploadForm.value.title = nameParts.join('.')
  uploadForm.value.category = ''
  uploadForm.value.tags = ''
  dialogVisible.value = true
  return false
}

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
      if (typeof respData === 'string') errMsg = respData
      else if (respData.error) errMsg = respData.error
      else {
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

const handleDialogClosed = () => {
  nextTick(() => {
    if (uploadRef.value) {
      uploadRef.value.clearFiles()
    }
  })
}

// ================== 删除文档 ==================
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

// ================== 辅助函数 ==================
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
/* ========== 深灰色主题 - 与左侧导航栏完全统一 ========== */
.knowledge-manage {
  height: calc(100vh - 60px);
  overflow-y: auto;
  padding: 24px;
  box-sizing: border-box;
  background: #1e1e1e;
  color: #ffffff;
}

/* 滚动条 */
.knowledge-manage::-webkit-scrollbar {
  width: 8px;
}
.knowledge-manage::-webkit-scrollbar-track {
  background: #2b2b2b;
}
.knowledge-manage::-webkit-scrollbar-thumb {
  background: #444;
  border-radius: 4px;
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

/* 上传拖拽区 */
:deep(.el-upload-dragger) {
  background: #2b2b2b !important;
  border: 2px dashed #444 !important;
  color: #fff !important;
}
:deep(.el-upload__tip) {
  color: #aaa !important;
}

/* 输入框 */
:deep(.el-input__wrapper) {
  background: #2b2b2b !important;
  border: 1px solid #444 !important;
  color: #fff !important;
}
:deep(.el-input__inner) {
  color: #fff !important;
}

/* 表格 */
:deep(.el-table) {
  background: transparent !important;
  color: #fff !important;
}
:deep(.el-table th) {
  background: #2b2b2b !important;
  color: #fff !important;
  border-bottom: 1px solid #333 !important;
}
:deep(.el-table td) {
  color: #ddd !important;
  border-bottom: 1px solid #333 !important;
  background: #252525 !important;
}

.title-cell {
  display: flex;
  align-items: center;
}

/* 标题可点击 */
.title-link {
  cursor: pointer;
}
.title-link:hover span {
  color: #4080ff;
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
  border-bottom: 1px solid #333;
}
.preview-info {
  font-size: 13px;
  color: #999;
}
.preview-content {
  max-height: 420px;
  overflow-y: auto;
  background: #2b2b2b;
  border-radius: 8px;
  padding: 16px 20px;
}
.content-text {
  font-size: 14px;
  line-height: 1.8;
  color: #ddd;
  white-space: pre-wrap;
  word-break: break-all;
}
.content-empty {
  text-align: center;
  color: #666;
  padding: 40px 0;
}

/* 按钮 */
:deep(.el-button--primary) {
  background: #165dff !important;
  border: none !important;
}
:deep(.el-button--danger) {
  background: #f53f3f !important;
  border: none !important;
}

/* 分页 */
.pagination-wrapper {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}
:deep(.el-pagination) {
  --el-pagination-text-color: #ccc;
  --el-pagination-bg-color: transparent;
}
:deep(.el-pagination__total) {
  color: #ccc !important;
}

/* 弹窗文件信息 */
.dialog-file-info {
  margin: 0 0 0 100px;
  padding: 8px 12px;
  background: #2b2b2b;
  border-radius: 6px;
  font-size: 13px;
  color: #fff;
  display: inline-flex;
  align-items: center;
}
</style>
