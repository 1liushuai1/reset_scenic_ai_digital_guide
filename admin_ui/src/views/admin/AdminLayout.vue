<template>
  <div class="admin-layout">
    <el-container>
      <!-- 侧边栏：支持折叠 -->
      <el-aside :width="isCollapsed ? '64px' : '200px'" class="admin-sidebar">
        <div class="sidebar-header">
          <h2 v-if="!isCollapsed">管理后台</h2>
          <el-icon v-else class="collapsed-logo"><Odometer /></el-icon>
        </div>

        <!-- 菜单 -->
        <el-menu :default-active="activeMenu" class="admin-menu" @select="handleMenuSelect">
          <el-menu-item index="/myadmin/dashboard">
            <el-icon><Odometer /></el-icon>
            <span v-if="!isCollapsed">仪表盘</span>
          </el-menu-item>
          <el-menu-item index="/myadmin/knowledge">
            <el-icon><Document /></el-icon>
            <span v-if="!isCollapsed">知识库管理</span>
          </el-menu-item>
          <el-menu-item index="/myadmin/digital-human">
            <el-icon><User /></el-icon>
            <span v-if="!isCollapsed">数字人配置</span>
          </el-menu-item>
          <el-menu-item index="/myadmin/report">
            <el-icon><DataAnalysis /></el-icon>
            <span v-if="!isCollapsed">数据分析</span>
          </el-menu-item>
          <el-menu-item index="/myadmin/heatmap">
            <el-icon><TrendCharts /></el-icon>
            <span v-if="!isCollapsed">景区热力图</span>
          </el-menu-item>
          <el-menu-item index="/myadmin/notifications">
            <el-icon><Bell /></el-icon>
            <span v-if="!isCollapsed">消息通知</span>
          </el-menu-item>
          <el-menu-item index="/myadmin/feedback">
            <el-icon><ChatDotRound /></el-icon>
            <span v-if="!isCollapsed">用户反馈</span>
          </el-menu-item>
        </el-menu>

        <!-- 折叠按钮：和黑夜版同款 -->
        <div class="collapse-btn" @click="toggleCollapse">
          <el-icon><Fold /></el-icon>
        </div>
      </el-aside>

      <!-- 主内容区 -->
      <el-container>
        <el-header class="admin-header">
          <div class="header-left">
            <el-breadcrumb separator="/">
              <el-breadcrumb-item v-for="item in breadcrumb" :key="item.path">
                {{ item.name }}
              </el-breadcrumb-item>
            </el-breadcrumb>
          </div>
          <div class="header-right">
            <el-button
              type="primary"
              size="small"
              @click="toggleVersion"
              style="margin-right: 10px"
            >
              黑夜模式
            </el-button>
            <el-button type="text" @click="handleLogout">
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
    <!-- 智能助手悬浮球 -->
    <AdminAssistant />
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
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

// 侧边栏折叠状态
const isCollapsed = ref(false)

const activeMenu = computed(() => route.path)

const breadcrumb = computed(() => {
  const paths = route.path.split('/').filter((p) => p)
  const items = []
  let accumulatedPath = ''
  for (const path of paths) {
    accumulatedPath += '/' + path
    items.push({
      path: accumulatedPath,
      name: getRouteName(path),
    })
  }
  return items
})

function getRouteName(path) {
  const map = {
    myadmin: '管理后台',
    dashboard: '仪表盘',
    knowledge: '知识库管理',
    'digital-human': '数字人配置',
    report: '数据分析',
    heatmap: '景区热力图',
    notifications: '消息通知',
  }
  return map[path] || path
}

function handleMenuSelect(index) {
  if (index !== route.path) {
    router.push(index)
  }
}

// 切换到炫酷版
function toggleVersion() {
  const newPath = route.path.replace('/myadmin', '/myadmin2')
  router.push(newPath)
}

function handleLogout() {
  document.cookie = 'jwt=;expires=Thu, 01 Jan 1970 00:00:00 UTC;path=/'
  document.cookie = 'user_info=;expires=Thu, 01 Jan 1970 00:00:00 UTC;path=/'
  window.location.href = 'http://localhost:5000/login'
}

// 切换侧边栏折叠状态
function toggleCollapse() {
  isCollapsed.value = !isCollapsed.value
}
</script>

<style scoped>
.admin-layout {
  height: 100vh;
  overflow: hidden;
}
.admin-layout .el-container {
  height: 100%;
}
.admin-sidebar {
  background-color: #2c3e50;
  color: white;
  height: 100vh;
  overflow-y: auto;
  transition: width 0.3s ease;
  position: relative;
}
.sidebar-header {
  padding: 20px;
  text-align: center;
  border-bottom: 1px solid #34495e;
  white-space: nowrap;
  overflow: hidden;
}
.sidebar-header h2 {
  color: white;
  margin: 0;
  font-size: 18px;
}
.collapsed-logo {
  font-size: 24px;
  color: white;
}
.admin-menu {
  border-right: none;
  background-color: #2c3e50;
}
.admin-menu :deep(.el-menu-item) {
  color: #bdc3c7;
  overflow: hidden;
}
.admin-menu :deep(.el-menu-item.is-active) {
  background-color: #34495e;
  color: #ecf0f1;
}
.admin-menu :deep(.el-menu-item:hover) {
  background-color: #34495e;
}
/* 折叠按钮样式（和黑夜版保持一致） */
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
  background: #34495e;
  border-radius: 6px;
  color: white;
  cursor: pointer;
  transition: all 0.3s ease;
}
.collapse-btn:hover {
  background: #4a6584;
}
.admin-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  border-bottom: 1px solid #e6e6e6;
  background-color: white;
  height: 60px;
}
.header-left {
  flex: 1;
}
.header-right {
  margin-left: auto;
}
.admin-main {
  padding: 20px;
  background-color: #f5f7fa;
  height: calc(100vh - 60px);
  overflow-y: auto;
  overflow-x: hidden;
}
</style>
