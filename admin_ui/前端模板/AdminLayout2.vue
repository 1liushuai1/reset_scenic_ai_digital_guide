<template>
  <div class="admin-layout">
    <el-container>
      <!-- 侧边栏 -->
      <el-aside width="200px" class="admin-sidebar">
        <div class="sidebar-header">
          <h2>管理后台</h2>
        </div>
        <el-menu :default-active="activeMenu" class="admin-menu" @select="handleMenuSelect" router>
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
        </el-menu>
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
            <!-- 切换按钮 -->
            <el-button
              type="primary"
              size="small"
              @click="toggleVersion"
              style="margin-right: 10px"
            >
              切换新版
            </el-button>
            <el-button type="text" @click="handleLogout">
              <el-icon><SwitchButton /></el-icon>
              退出登录
            </el-button>
          </div>
        </el-header>
        <el-main class="admin-main">
          <router-view />
        </el-main>
      </el-container>
    </el-container>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Odometer, Document, User, DataAnalysis, SwitchButton } from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()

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
    myadmin2: '管理后台',
    dashboard: '仪表盘',
    knowledge: '知识库管理',
    'digital-human': '数字人配置',
    report: '数据分析',
  }
  return map[path] || path
}

function handleMenuSelect(index) {
  router.push(index)
}

// 切换到新版
function toggleVersion() {
  const path = route.path.replace('/myadmin2', '')
  router.push('/myadmin' + path)
}

function handleLogout() {
  localStorage.removeItem('token')
  localStorage.removeItem('user')
  router.push('/login')
}
</script>

<style scoped>
/* 完全使用你原来的样式 ✅ */
.admin-layout {
  height: 100vh;
  overflow: hidden;
}

.admin-sidebar {
  background-color: #2c3e50;
  color: white;
  height: 100vh;
}

.sidebar-header {
  padding: 20px;
  text-align: center;
  border-bottom: 1px solid #34495e;
}

.sidebar-header h2 {
  color: white;
  margin: 0;
  font-size: 18px;
}

.admin-menu {
  border-right: none;
  background-color: #2c3e50;
}

.admin-menu :deep(.el-menu-item) {
  color: #bdc3c7;
}

.admin-menu :deep(.el-menu-item.is-active) {
  background-color: #34495e;
  color: #ecf0f1;
}

.admin-menu :deep(.el-menu-item:hover) {
  background-color: #34495e;
}

.admin-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  border-bottom: 1px solid #e6e6e6;
  background-color: white;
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
  min-height: calc(100vh - 60px);
  overflow-y: auto;
}
</style>
