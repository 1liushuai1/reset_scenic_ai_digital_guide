<template>
  <div class="feedback-manage dark-mode">
    <div class="page-header">
      <h2>用户反馈</h2>
      <p>查看游客提交的文字建议和意见</p>
    </div>

    <!-- 统计卡片 -->
    <div class="stats-row">
      <div class="stat-card">
        <div class="stat-value">{{ stats.total_feedback || 0 }}</div>
        <div class="stat-label">反馈总数</div>
      </div>
    </div>

    <!-- 反馈列表 -->
    <div class="list-card">
      <div class="list-header">
        <span>反馈记录</span>
      </div>
      <div v-if="loading" class="loading-text">加载中...</div>
      <div v-else-if="items.length === 0" class="empty-text">暂无反馈记录</div>
      <div v-else class="feedback-list">
        <div v-for="item in items" :key="item.id" class="feedback-item">
          <div class="fb-top">
            <span class="fb-user">{{ item.user }}</span>
            <span class="fb-time">{{ formatTime(item.created_at) }}</span>
          </div>
          <div class="fb-content">{{ item.content }}</div>
        </div>
      </div>
    </div>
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
.dark-mode { padding: 0; color: #e5e7eb; }
.dark-mode .page-header h2 { font-size: 22px; font-weight: 600; color: #f3f4f6; margin: 0 0 4px; }
.dark-mode .page-header p { color: #9ca3af; font-size: 14px; margin: 0 0 24px; }

.stats-row { display: flex; gap: 16px; margin-bottom: 24px; }
.stat-card {
  flex: 1; max-width: 200px; text-align: center;
  background: #1f2937; border: 1px solid #374151; border-radius: 8px; padding: 20px 16px;
}
.stat-value { font-size: 28px; font-weight: 700; color: #f3f4f6; }
.stat-label { font-size: 13px; color: #9ca3af; margin-top: 4px; }

.list-card { background: #1f2937; border: 1px solid #374151; border-radius: 8px; padding: 20px; }
.list-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; font-weight: 600; }

.loading-text, .empty-text { text-align: center; color: #6b7280; padding: 40px 0; }
.feedback-item { border-bottom: 1px solid #374151; padding: 12px 0; }
.feedback-item:last-child { border-bottom: none; }
.fb-top { display: flex; gap: 10px; align-items: center; margin-bottom: 8px; }
.fb-user { font-weight: 600; color: #93c5fd; }
.fb-time { color: #6b7280; font-size: 12px; margin-left: auto; }
.fb-content { color: #d1d5db; font-size: 14px; line-height: 1.6; white-space: pre-wrap; word-break: break-word; }
</style>
