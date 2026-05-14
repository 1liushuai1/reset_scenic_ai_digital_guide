<template>
  <div class="knowledge-manage">
    <div class="page-header">
      <h2>知识库管理</h2>
      <p>上传和管理知识文档，支持 .txt/.pdf/.docx 格式</p>
    </div>

    <!-- 文件上传区域 -->
    <el-card class="upload-card">
      <template #header>
        <div class="card-header">
          <span>上传文档</span>
        </div>
      </template>
      <el-upload
        class="upload-demo"
        drag
        multiple
        :action="uploadUrl"
        :headers="uploadHeaders"
        :on-success="handleUploadSuccess"
        :on-error="handleUploadError"
        :before-upload="beforeUpload"
        :show-file-list="false"
        accept=".txt,.pdf,.docx,.doc"
      >
        <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
        <div class="el-upload__text">拖拽文件到此处或 <em>点击上传</em></div>
        <div class="el-upload__tip">支持 .txt, .pdf, .docx 格式文件，单个文件不超过 50MB</div>
      </el-upload>
    </el-card>

    <!-- 文档列表 -->
    <el-card class="list-card">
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
      >
        <el-table-column prop="title" label="标题" width="250">
          <template #default="scope">
            <div class="title-cell">
              <el-icon style="margin-right: 8px">
                <Document v-if="scope.row.file_type === 'txt'" />
                <Document v-else-if="scope.row.file_type === 'pdf'" />
                <Document v-else />
              </el-icon>
              <span>{{ scope.row.title }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="分类" width="120">
          <template #default="scope">
            <el-tag :type="getCategoryTagType(scope.row.category)">
              {{ scope.row.category || '未分类' }}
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
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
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

// 上传配置
const uploadUrl = '/api/myadmin/knowledge/'
const uploadHeaders = computed(() => {
  const token = localStorage.getItem('token')
  return {
    Authorization: `JWT ${token}`,
  }
})

// 获取文档列表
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

// 上传前验证
const beforeUpload = (file) => {
  const allowedTypes = ['.txt', '.pdf', '.docx', '.doc']
  const fileExt = '.' + file.name.split('.').pop().toLowerCase()

  if (!allowedTypes.includes(fileExt)) {
    ElMessage.error('只支持 .txt, .pdf, .docx 格式文件')
    return false
  }

  const maxSize = 50 * 1024 * 1024 // 50MB
  if (file.size > maxSize) {
    ElMessage.error('文件大小不能超过 50MB')
    return false
  }

  return true
}

// 上传成功处理
const handleUploadSuccess = (response, file) => {
  ElMessage.success('文件上传成功')
  fetchKnowledgeList()
}

// 上传失败处理
const handleUploadError = (error, file) => {
  const errorMsg = error.message || '文件上传失败'
  ElMessage.error(`上传失败: ${errorMsg}`)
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
const getCategoryTagType = (category) => {
  const types = {
    技术: 'primary',
    产品: 'success',
    市场: 'warning',
    运营: 'info',
    其他: 'default',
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
/* 修复滚动问题：让 .knowledge-manage 成为滚动容器 */
.knowledge-manage {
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

.upload-card {
  margin-bottom: 24px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-actions {
  display: flex;
  align-items: center;
}

.list-card {
  margin-bottom: 24px;
}

.title-cell {
  display: flex;
  align-items: center;
}

.pagination-wrapper {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}

:deep(.upload-demo .el-upload) {
  width: 100%;
}

:deep(.upload-demo .el-upload-dragger) {
  width: 100%;
  height: 200px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
}
</style>
