<template>
  <!-- 绑定暗黑类名 -->
  <div class="notification-manage" :class="{ dark: isDark }">
    <!-- 新建通知 -->
    <el-card class="create-card">
      <template #header>
        <span>撰写通知</span>
      </template>
      <el-form :model="form" label-width="80px" @submit.prevent>
        <el-form-item label="通知标题">
          <el-input
            v-model="form.title"
            placeholder="如：大佛区人流拥挤"
            maxlength="100"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="通知内容">
          <el-input
            v-model="form.content"
            type="textarea"
            :rows="3"
            placeholder="如：大佛核心区实时人流密度上升，建议游客优先前往梵宫或九龙灌浴区域游览。"
            maxlength="500"
            show-word-limit
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="sending" @click="sendNotification">
            发送通知
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 通知列表 -->
    <el-card class="list-card">
      <template #header>
        <div class="list-header">
          <span>已发送通知</span>
          <el-radio-group v-model="filterActive" size="small" @change="loadNotifications">
            <el-radio-button value="">全部</el-radio-button>
            <el-radio-button value="true">启用中</el-radio-button>
            <el-radio-button value="false">已停用</el-radio-button>
          </el-radio-group>
        </div>
      </template>
      <el-table :data="notifications" style="width: 100%" v-loading="loading" empty-text="暂无通知">
        <el-table-column prop="title" label="标题" min-width="150" show-overflow-tooltip />
        <el-table-column prop="content" label="内容" min-width="250" show-overflow-tooltip />
        <el-table-column prop="created_by_name" label="创建者" width="100" />
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="时间" width="160">
          <template #default="{ row }">
            {{ formatTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="80">
          <template #default="{ row }">
            <el-button
              v-if="row.is_active"
              type="danger"
              size="small"
              link
              @click="deactivate(row.id)"
            >
              停用
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getNotifications, createNotification, deactivateNotification } from '@/api/admin'

const route = useRoute()
// 暗黑模式判断：和热力图页面保持一致，路由匹配 /myadmin2 开启暗黑
const isDark = computed(() => route.path.startsWith('/myadmin2'))

const form = reactive({ title: '', content: '' })
const sending = ref(false)
const notifications = ref([])
const loading = ref(false)
const filterActive = ref('')

const sendNotification = async () => {
  if (!form.title.trim() || !form.content.trim()) {
    ElMessage.warning('请填写标题和内容')
    return
  }
  sending.value = true
  try {
    await createNotification({ title: form.title.trim(), content: form.content.trim() })
    ElMessage.success('通知已发送，游客端将在30秒内收到')
    form.title = ''
    form.content = ''
    loadNotifications()
  } catch (e) {
    ElMessage.error('发送失败')
  } finally {
    sending.value = false
  }
}

const loadNotifications = async () => {
  loading.value = true
  try {
    const params = {}
    if (filterActive.value) params.active = filterActive.value
    notifications.value = await getNotifications(params)
  } catch (e) {
    ElMessage.error('加载失败')
  } finally {
    loading.value = false
  }
}

const deactivate = async (id) => {
  try {
    await ElMessageBox.confirm('确定停用此通知？游客端将不再收到。', '确认', { type: 'warning' })
    await deactivateNotification(id)
    ElMessage.success('已停用')
    loadNotifications()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('操作失败')
  }
}

const formatTime = (t) => {
  if (!t) return '-'
  const d = new Date(t)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

onMounted(() => {
  // 从管理助手跳转过来时预填表单
  if (route.query.title) {
    form.title = route.query.title
  }
  if (route.query.content) {
    form.content = route.query.content
  }
  loadNotifications()
})
</script>

<style scoped>
.notification-manage {
  padding: 20px;
  /* 浅色模式背景 */
  background: #ffffff;
  min-height: calc(100vh - 100px);
  transition: background 0.3s ease;
}
.create-card {
  margin-bottom: 24px;
}
.list-card .list-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

/* ===================== 暗黑模式全局样式 ===================== */
.notification-manage.dark {
  background: #1e1e1e;
}

/* 卡片样式 */
.notification-manage.dark :deep(.el-card) {
  background: #252525;
  border: 1px solid #333;
}
/* 卡片头部 */
.notification-manage.dark :deep(.el-card__header) {
  border-bottom: 1px solid #333;
  color: #eee;
}
/* 卡片正文 */
.notification-manage.dark :deep(.el-card__body) {
  color: #ccc;
}

/* 表单标签 */
.notification-manage.dark :deep(.el-form-item__label) {
  color: #bbbbbb;
}

/* 输入框 / 文本域 */
.notification-manage.dark :deep(.el-input__wrapper) {
  background: #2d2d2d;
  box-shadow: 0 0 0 1px #444 inset;
}
.notification-manage.dark :deep(.el-input__inner) {
  color: #e5e5e5;
  background: transparent;
}
.notification-manage.dark :deep(.el-textarea__inner) {
  background: #2d2d2d;
  color: #e5e5e5;
  border: 1px solid #444;
}

/* 单选按钮组 */
.notification-manage.dark :deep(.el-radio-button__inner) {
  background: #2d2d2d;
  border-color: #444;
  color: #ccc;
}
.notification-manage.dark :deep(.el-radio-button__orig-radio:checked + .el-radio-button__inner) {
  background: #409eff;
  border-color: #409eff;
  color: #fff;
}

/* 表格整体 */
.notification-manage.dark :deep(.el-table) {
  background: #252525;
  color: #ccc;
}

/* 🔴 重点修复：表头背景色 */
.notification-manage.dark :deep(.el-table__header-wrapper) {
  background: #2d2d2d;
}
.notification-manage.dark :deep(.el-table__header) {
  background: #2d2d2d;
}
.notification-manage.dark :deep(.el-table th) {
  background: #2d2d2d !important;
  color: #aaaaaa;
  border-bottom: 1px solid #333;
}

/* 表格行 */
.notification-manage.dark :deep(.el-table tr) {
  background: #252525;
}
.notification-manage.dark :deep(.el-table td) {
  border-bottom: 1px solid #333;
  color: #cccccc;
}
/* 表格hover行 */
.notification-manage.dark :deep(.el-table__row:hover > td) {
  background: #2f2f2f !important;
}

/* 加载占位、空数据文字 */
.notification-manage.dark :deep(.el-table__empty-text) {
  color: #888;
}

/* 标签 Tag */
.notification-manage.dark :deep(.el-tag) {
  background-color: #2d2d2d;
}

/* 文字溢出提示 */
.notification-manage.dark :deep(.el-tooltip__content) {
  background: #333;
  color: #eee;
  border: 1px solid #444;
}
</style>
