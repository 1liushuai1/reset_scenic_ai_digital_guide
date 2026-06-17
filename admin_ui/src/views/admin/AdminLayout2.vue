<template>
  <div class="admin-layout">
    <el-container class="layout-container">
      <el-aside :width="isCollapsed ? '64px' : '200px'" class="admin-sidebar">
        <div class="sidebar-header">
          <h2 v-if="!isCollapsed">管理后台</h2>
          <el-icon v-else class="collapsed-logo"><Odometer /></el-icon>
        </div>

        <el-menu
          :default-active="activeMenu"
          class="admin-menu"
          :collapse="isCollapsed"
          @select="handleMenuSelect"
        >

          <el-menu-item index="/myadmin2/dashboard">
            <el-icon><Odometer /></el-icon>
            <span>仪表盘</span>
          </el-menu-item>
          <el-menu-item index="/myadmin2/knowledge">
            <el-icon><Document /></el-icon>
            <span>知识库管理</span>
          </el-menu-item>
          <el-menu-item index="/myadmin2/digital-human">
            <el-icon><User /></el-icon>
            <span>数字人配置</span>
          </el-menu-item>
          <el-menu-item index="/myadmin2/report">
            <el-icon><DataAnalysis /></el-icon>
            <span>数据分析</span>
          </el-menu-item>
          <el-menu-item index="/myadmin2/heatmap">
            <el-icon><TrendCharts /></el-icon>
            <span>景区热力图</span>
          </el-menu-item>
          <el-menu-item index="/myadmin2/notifications">
            <el-icon><Bell /></el-icon>
            <span>消息通知</span>
          </el-menu-item>
          <el-menu-item index="/myadmin2/feedback">
            <el-icon><ChatDotRound /></el-icon>
            <span>用户反馈</span>
          </el-menu-item>
        </el-menu>

        <div class="collapse-btn" @click="toggleCollapse">
          <el-icon><Fold /></el-icon>
        </div>
      </el-aside>

      <el-container class="main-container">
        <el-header class="admin-header">
          <div class="header-left">
            <el-breadcrumb separator="/">
              <el-breadcrumb-item v-for="item in breadcrumb" :key="item.path">
                {{ item.name }}
              </el-breadcrumb-item>
            </el-breadcrumb>
          </div>
          <div class="header-right">
            <el-button type="primary" size="small" class="version-btn" @click="toggleVersion">
              白天模式
            </el-button>
            <el-button type="text" class="logout-btn" @click="handleLogout">
              <el-icon><SwitchButton /></el-icon>
              退出登录
            </el-button>
          </div>
        </el-header>

        <el-main class="admin-main">
          <router-view :key="$route.fullPath" />
        </el-main>
      </el-container>
    </el-container>
    <AdminAssistant />
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox, ElMessage } from 'element-plus'
import {
  Odometer,
  Document,
  User,
  DataAnalysis,
  TrendCharts,
  SwitchButton,
  Fold,
  Bell,
  ChatDotRound,
} from '@element-plus/icons-vue'
import AdminAssistant from '@/components/AdminAssistant.vue'

const route = useRoute()
const router = useRouter()
const isCollapsed = ref(false)

const activeMenu = computed(() => route.path)

const breadcrumb = computed(() => {
  const matched = route.matched.filter((item) => item.meta?.title)
  return matched.map((item) => ({
    path: item.path,
    name: item.meta.title,
  }))
})

const handleMenuSelect = (index) => {
  if (index !== route.path) {
    router.push(index)
  }
}

const toggleVersion = () => {
  const newPath = route.path.replace('/myadmin2', '/myadmin')
  router.push(newPath)
}

const toggleCollapse = () => {
  isCollapsed.value = !isCollapsed.value
}

const handleLogout = async () => {
  try {
    await ElMessageBox.confirm('确定要退出登录吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    })
    document.cookie = 'jwt=;expires=Thu, 01 Jan 1970 00:00:00 UTC;path=/'
    document.cookie = 'user_info=;expires=Thu, 01 Jan 1970 00:00:00 UTC;path=/'
    ElMessage.success('已退出登录')
    window.location.href = 'http://localhost:5000/login'
  } catch {}
}
</script>

<style scoped>
/* 正常黑夜模式 - 干净专业版 */
.admin-layout {
  width: 100%;
  height: 100vh;
  overflow: hidden;
  background: #1e1e1e;
}
.layout-container {
  height: 100%;
}

/* 主容器统一背景 */
.main-container {
  background: #1e1e1e;
}

/* 侧边栏：右侧加白色细线 */
.admin-sidebar {
  height: 100vh;
  background: #1e1e1e;
  position: relative;
  overflow-y: auto;
  overflow-x: hidden;
  transition: width 0.3s ease;
  border-right: 1px solid rgba(255, 255, 255, 0.1);
}

.sidebar-header {
  padding: 20px 16px;
  text-align: center;
  white-space: nowrap;
  overflow: hidden;
  border-bottom: 1px solid #333;
}
.sidebar-header h2 {
  color: #fff;
  margin: 0;
  font-size: 18px;
  font-weight: 500;
}
.collapsed-logo {
  font-size: 24px;
  color: #fff;
}

/* 折叠按钮 */
.collapse-btn {
  position: absolute;
  bottom: 20px;
  left: 50%;
  transform: translateX(-50%);
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #2a2a2a;
  border-radius: 6px;
  color: #fff;
  cursor: pointer;
  transition: all 0.3s ease;
}
.collapse-btn:hover {
  background: #333;
}

/* 菜单 */
.admin-menu {
  border-right: none !important;
  background: transparent;
  padding: 10px 0;
}
:deep(.el-menu-item) {
  color: rgba(255, 255, 255, 0.8) !important;
  height: 48px !important;
  line-height: 48px !important;
  margin: 4px 8px;
  border-radius: 6px;
  transition: all 0.2s ease;
}
:deep(.el-menu-item:hover) {
  background-color: #2a2a2a !important;
  color: #fff !important;
}
:deep(.el-menu-item.is-active) {
  background-color: #2563eb !important;
  color: #fff !important;
}
:deep(.el-menu-item .el-icon) {
  color: #fff !important;
  font-size: 18px;
}

/* 顶部 */
.admin-header {
  height: 60px;
  padding: 0 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #1e1e1e;
  border-bottom: 1px solid #333;
}
:deep(.el-breadcrumb__inner) {
  color: rgba(255, 255, 255, 0.7);
}
:deep(.el-breadcrumb__item:last-child .el-breadcrumb__inner) {
  color: #fff;
  font-weight: 500;
}

/* 按钮 */
.version-btn {
  border-radius: 6px;
}
.logout-btn {
  color: #fff;
  margin-left: 8px;
}

/* 主内容 */
.admin-main {
  height: calc(100vh - 60px);
  padding: 20px;
  overflow: auto;
  background: #1e1e1e;
}
</style>

<style>
/* 全局卡片黑夜样式（干净无特效） */
.admin-layout :deep(.el-card) {
  background: #1e1e1e !important;
  border: 1px solid #333 !important;
  border-radius: 8px !important;
  color: #fff !important;
}
.admin-layout :deep(.el-card__header) {
  border-bottom: 1px solid #333 !important;
  color: #fff !important;
}
</style>
