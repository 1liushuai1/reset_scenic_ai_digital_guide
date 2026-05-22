<template>
  <div class="admin-layout">
    <el-container class="layout-container">
      <el-aside :width="isCollapsed ? '64px' : '220px'" class="admin-sidebar">
        <div class="sidebar-header">
          <h2 v-if="!isCollapsed">管理后台</h2>
          <el-icon v-else class="collapsed-logo"><Odometer /></el-icon>
        </div>

        <el-menu
          :default-active="activeMenu"
          class="admin-menu"
          :collapse="isCollapsed"
          @select="handleMenuSelect"
          router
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
              切换简约版
            </el-button>
            <el-button type="text" class="logout-btn" @click="handleLogout">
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
    <!-- 智能助手悬浮球 -->
    <AdminAssistant />
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox, ElMessage } from 'element-plus'
import { Odometer, Document, User, DataAnalysis, SwitchButton, Fold } from '@element-plus/icons-vue'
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

const toggleVersion = () => {
  const newPath = route.path.replace('/myadmin2', '/myadmin')
  router.push(newPath)
}

const handleMenuSelect = (index) => {
  router.push(index)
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
/* ========== 全流动霓虹科技风 ========== */
.admin-layout {
  width: 100%;
  height: 100vh;
  overflow: hidden;
  background: radial-gradient(circle at 100% 100%, #060b26 0%, #0a1029 40%, #050818 100%);
}
.layout-container {
  height: 100%;
}

/* 星空背景光点 */
.admin-layout::before {
  content: '';
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-image:
    radial-gradient(2px 2px at 20% 30%, #00f0ff, transparent),
    radial-gradient(2px 2px at 80% 70%, #ff00ff, transparent),
    radial-gradient(1px 1px at 40% 90%, #fff, transparent);
  background-size: 200px 200px;
  opacity: 0.3;
  pointer-events: none;
  animation: starMove 20s linear infinite;
  z-index: 0;
}
@keyframes starMove {
  0% {
    background-position: 0 0;
  }
  100% {
    background-position: 100% 100%;
  }
}

/* 侧边栏 - 全流动边框 */
.admin-sidebar {
  height: 100vh;
  background: rgba(10, 18, 45, 0.95);
  position: relative;
  overflow-y: auto;
  overflow-x: hidden;
  transition: width 0.35s cubic-bezier(0.4, 0, 0.2, 1);
  z-index: 1;
  border: none !important;
}

/* ✅ 修复：左右两条流动竖线（上下流动） */
.admin-sidebar::before,
.admin-sidebar::after {
  content: '';
  position: absolute;
  top: 0;
  bottom: 0;
  width: 2px;
  background: linear-gradient(180deg, #00f0ff, #ff00ff, #00f0ff);
  background-size: 100% 300%;
  animation: sideGlow 3s linear infinite;
  pointer-events: none;
}
@keyframes sideGlow {
  0% {
    background-position: 0% 0%;
  }
  100% {
    background-position: 0% 100%;
  }
}
.admin-sidebar::before {
  left: 0;
}
.admin-sidebar::after {
  right: 0;
}

/* 侧边栏头部 - 流动横线（水平流动） */
.sidebar-header {
  padding: 28px 16px;
  text-align: center;
  white-space: nowrap;
  overflow: hidden;
  position: relative;
}
.sidebar-header::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 16px;
  right: 16px;
  height: 2px;
  background: linear-gradient(90deg, #00f0ff, #ff00ff, #00f0ff);
  background-size: 300% 100%;
  animation: borderRotate 3s linear infinite;
}
.sidebar-header h2 {
  color: #fff;
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  letter-spacing: 1px;
  text-shadow: 0 0 12px rgba(0, 240, 255, 0.7);
}
.collapsed-logo {
  font-size: 30px;
  color: #00f0ff;
  filter: drop-shadow(0 0 10px #00f0ff);
}

/* 折叠按钮 */
.collapse-btn {
  position: absolute;
  bottom: 24px;
  left: 50%;
  transform: translateX(-50%);
  width: 34px;
  height: 34px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 240, 255, 0.15);
  border-radius: 10px;
  color: #00f0ff;
  cursor: pointer;
  transition: all 0.3s ease;
  z-index: 10;
}
.collapse-btn:hover {
  background: rgba(0, 240, 255, 0.3);
  box-shadow: 0 0 15px rgba(0, 240, 255, 0.5);
}

/* 菜单 */
.admin-menu {
  border-right: none !important;
  background: transparent;
  padding: 12px 0;
}
:deep(.el-menu-item) {
  color: rgba(200, 210, 230, 0.85) !important;
  height: 50px !important;
  line-height: 50px !important;
  margin: 6px 12px;
  border-radius: 10px;
  transition: all 0.3s ease;
}
:deep(.el-menu-item:hover) {
  background-color: rgba(0, 240, 255, 0.12) !important;
  color: #ffffff !important;
}
:deep(.el-menu-item.is-active) {
  background-color: rgba(0, 240, 255, 0.18) !important;
  color: #ffffff !important;
  border-left: 3px solid #00f0ff !important;
  box-shadow: 0 0 18px rgba(0, 240, 255, 0.25);
}
:deep(.el-menu-item .el-icon) {
  color: #00f0ff !important;
  font-size: 18px;
  filter: drop-shadow(0 0 6px rgba(0, 240, 255, 0.6));
}

/* 顶部头部 - 底部全流动横线（水平流动） */
.admin-header {
  height: 64px;
  padding: 0 32px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: rgba(10, 15, 35, 0.92);
  position: relative;
  z-index: 1;
  border: none !important;
}
.admin-header::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 0;
  width: 100%;
  height: 2px;
  background: linear-gradient(90deg, #00f0ff, #ff00ff, #00f0ff);
  background-size: 300% 100%;
  animation: borderRotate 3s linear infinite;
}
:deep(.el-breadcrumb__inner) {
  color: rgba(180, 190, 210, 0.9);
  font-size: 14px;
}
:deep(.el-breadcrumb__item:last-child .el-breadcrumb__inner) {
  color: #ffffff;
  font-weight: 500;
  text-shadow: 0 0 6px rgba(0, 240, 255, 0.5);
}

/* 按钮 */
.version-btn {
  border-radius: 8px;
  background: rgba(0, 240, 255, 0.15);
  border: 1px solid rgba(0, 240, 255, 0.3);
  color: #00f0ff;
}
.logout-btn {
  color: #00f0ff;
  margin-left: 8px;
}
:deep(.el-button-text:hover) {
  color: #fff;
  text-shadow: 0 0 10px #ff00ff;
}

/* 主内容 */
.admin-main {
  height: calc(100vh - 64px);
  padding: 0;
  overflow: hidden;
  background: transparent;
  position: relative;
  z-index: 1;
}

/* 滚动条 - 流动渐变 */
.admin-sidebar::-webkit-scrollbar {
  width: 6px;
}
.admin-sidebar::-webkit-scrollbar-track {
  background: rgba(0, 0, 0, 0.2);
}
.admin-sidebar::-webkit-scrollbar-thumb {
  background: linear-gradient(180deg, #00f0ff, #ff00ff);
  background-size: 100% 300%;
  animation: sideGlow 3s linear infinite;
  border-radius: 3px;
}

/* 统一流动动画（水平方向） */
@keyframes borderRotate {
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

<style>
/* 全局卡片霓虹边框（全流动） */
.admin-layout :deep(.el-card) {
  position: relative !important;
  background: transparent !important;
  border: none !important;
  border-radius: 14px !important;
  overflow: hidden !important;
}
.admin-layout :deep(.el-card)::before {
  content: '';
  position: absolute;
  inset: -2px;
  background: linear-gradient(90deg, #00f0ff, #ff00ff, #00f0ff);
  background-size: 300% 300%;
  z-index: -2;
  border-radius: 16px;
  animation: borderRotate 3s linear infinite;
  filter: blur(0.5px);
}
.admin-layout :deep(.el-card)::after {
  content: '';
  position: absolute;
  inset: 2px;
  background: rgba(10, 18, 45, 0.95);
  border-radius: 12px;
  z-index: -1;
}
@keyframes borderRotate {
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
