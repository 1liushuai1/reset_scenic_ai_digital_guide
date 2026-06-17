<template>
  <div class="feedback-manage">
    <div class="page-header">
      <h2>用户反馈</h2>
      <p>查看游客提交的文字建议和意见</p>
    </div>

    <!-- 统计卡片 -->
    <div class="stats-row">
      <el-card class="stat-card">
        <div class="stat-value">{{ stats.total_feedback || 0 }}</div>
        <div class="stat-label">反馈总数</div>
      </el-card>
    </div>

    <!-- 反馈列表 -->
    <el-card class="list-card">
      <template #header>
        <div class="list-header">
          <span>反馈记录</span>
        </div>
      </template>
      <el-table :data="items" style="width: 100%" v-loading="loading" empty-text="暂无反馈记录" max-height="520">
        <el-table-column prop="user" label="用户" width="100" />
        <el-table-column prop="content" label="反馈内容" min-width="300" show-overflow-tooltip />
        <el-table-column label="时间" width="170">
          <template #default="{ row }">
            <span v-if="row.created_at">{{ formatTime(row.created_at) }}</span>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { getFeedbackList } from '@/api/admin'

const loading = ref(false)
const stats = ref({})
const items = ref([])

function formatTime(iso) {
  if (!iso) return ''
  return iso.replace('T', ' ').substring(0, 19)
}

async function loadFeedback() {
  loading.value = true
  try {
    const res = await getFeedbackList()
    stats.value = res.stats || {}
    items.value = res.items || []
  } catch (e) {
    console.error('加载反馈失败:', e)
  } finally {
    loading.value = false
  }
}

onMounted(loadFeedback)
</script>

<style scoped>
.feedback-manage { padding: 0; }

.page-header { margin-bottom: 24px; }
.page-header h2 { font-size: 22px; font-weight: 600; color: #1f2937; margin: 0 0 4px; }
.page-header p { color: #6b7280; font-size: 14px; margin: 0; }

.stats-row { display: flex; gap: 16px; margin-bottom: 20px; }
.stat-card { flex: 1; max-width: 200px; text-align: center; }
.stat-value { font-size: 28px; font-weight: 700; }
.stat-label { font-size: 13px; color: #6b7280; margin-top: 4px; }

.list-card { margin-bottom: 24px; }
.list-header { display: flex; justify-content: space-between; align-items: center; }
</style>
