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
              <div class="title-cell">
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
          <el-table-column prop="upload_time" label="上传时间" width="180">
            <template #default="scope">
              <span>{{ formatDateTime(scope.row.upload_time) }}</span>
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
/* ========== 整体背景 - 深邃星空霓虹（完全对齐仪表盘） ========== */
.knowledge-manage {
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

/* 动态星空光点效果 */
.knowledge-manage::before {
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

/* 滚动条 - 霓虹光效 */
.knowledge-manage::-webkit-scrollbar {
  width: 8px;
}
.knowledge-manage::-webkit-scrollbar-track {
  background: rgba(10, 20, 40, 0.6);
  border-radius: 4px;
}
.knowledge-manage::-webkit-scrollbar-thumb {
  background: linear-gradient(180deg, #00f0ff, #ff00ff);
  border-radius: 4px;
  box-shadow: 0 0 8px #00f0ff;
}

/* 页面标题霓虹闪烁 */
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

/* 卡片容器 - 完全对齐仪表盘的 .neon-border */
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

/* 卡片内部透明（与仪表盘一致） */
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

/* 上传组件样式 */
:deep(.el-upload-dragger) {
  background: rgba(10, 20, 45, 0.4) !important;
  border: 2px dashed rgba(0, 240, 255, 0.4) !important;
  color: #cfe6ff !important;
}
:deep(.el-upload__tip) {
  color: #90a0c0 !important;
}

/* 输入框样式 */
:deep(.el-input__wrapper) {
  background: rgba(10, 20, 45, 0.6) !important;
  border: 1px solid rgba(0, 240, 255, 0.3) !important;
  color: #fff !important;
}
:deep(.el-input__inner) {
  color: #fff !important;
}

/* 表格样式 - 与仪表盘完全一致 */
:deep(.el-table) {
  background: transparent !important;
  color: #eef5ff !important;
  font-size: 14px;
}
:deep(.el-table th) {
  background: rgba(15, 25, 55, 0.7) !important;
  color: #00f0ff !important;
  border-bottom: 2px solid #00f0ff !important;
  text-shadow: 0 0 6px #00f0ff;
  font-weight: 600;
}
:deep(.el-table td) {
  color: #cfe6ff !important;
  border-bottom: 1px solid rgba(0, 240, 255, 0.2) !important;
  background-color: rgba(10, 18, 45, 0.95) !important;
}
:deep(.el-table__row:hover) {
  background: transparent !important;
}
.title-cell {
  display: flex;
  align-items: center;
}

/* 按钮霓虹效果（与仪表盘一致） */
:deep(.el-button--link) {
  color: #00f0ff !important;
  text-shadow: 0 0 6px #00f0ff;
  font-weight: 500;
}
:deep(.el-button--link:hover) {
  color: #ffffff !important;
  text-shadow: 0 0 12px #ff00ff;
}
:deep(.el-button--primary) {
  background: linear-gradient(90deg, #00f0ff, #ff00ff) !important;
  border: none !important;
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.5);
}
:deep(.el-button--danger) {
  background: rgba(255, 68, 102, 0.8) !important;
  border: 1px solid #ff4466 !important;
}
:deep(.el-button--danger:hover) {
  background: #ff4466 !important;
  box-shadow: 0 0 12px #ff4466;
}

/* 分页组件 */
.pagination-wrapper {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}
:deep(.el-pagination) {
  --el-pagination-text-color: #cfe6ff;
  --el-pagination-bg-color: transparent;
  --el-pagination-hover-text-color: #00f0ff;
}
:deep(.el-pagination__total) {
  color: #cfe6ff !important;
}

/* 弹窗内文件信息 */
.dialog-file-info {
  margin: 0 0 0 100px;
  padding: 8px 12px;
  background: rgba(10, 20, 45, 0.6);
  border-radius: 6px;
  font-size: 13px;
  color: #cfe6ff;
  display: inline-flex;
  align-items: center;
}
</style>

<!-- 全局流动边框动画（与仪表盘完全一致） -->
<style>
.knowledge-manage .neon-border::before {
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
.knowledge-manage .neon-border::after {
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
