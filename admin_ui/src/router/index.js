import { createRouter, createWebHistory } from 'vue-router'
import createLogger from '@/utils/logger'

const log = createLogger('router')

// 管理员布局和页面（一般版）
import AdminLayout from '@/views/admin/AdminLayout.vue'
import DashboardView from '@/views/admin/DashboardView.vue'
import KnowledgeManage from '@/views/admin/KnowledgeManage.vue'
import DigitalHumanManage from '@/views/admin/DigitalHumanManage.vue'
import ReportView from '@/views/admin/ReportView.vue'
import HeatmapView from '@/views/admin/HeatmapView.vue'
import NotificationManage from '@/views/admin/NotificationManage.vue'
import FeedbackManage from '@/views/admin/FeedbackManage.vue'

// 炫酷版布局和页面（文件名带2）
import AdminLayout2 from '@/views/admin/AdminLayout2.vue'
import DashboardView2 from '@/views/admin/DashboardView2.vue'
import KnowledgeManage2 from '@/views/admin/KnowledgeManage2.vue'
import DigitalHumanManage2 from '@/views/admin/DigitalHumanManage2.vue'
import ReportView2 from '@/views/admin/ReportView2.vue'
import FeedbackManage2 from '@/views/admin/FeedbackManage2.vue'

// 主应用页面
import ChatWindow from '@/components/ChatWindow.vue'

const routes = [
  {
    path: '/',
    name: 'Home',
    component: ChatWindow,
    meta: { title: 'AI数字导览' },
  },
  // 一般版管理后台
  {
    path: '/myadmin',
    component: AdminLayout,
    meta: { requiresAdmin: true, title: '管理后台' },
    children: [
      { path: '', redirect: '/myadmin/dashboard' },
      {
        path: 'dashboard',
        name: 'AdminDashboard',
        component: DashboardView,
        meta: { title: '仪表盘' },
      },
      {
        path: 'knowledge',
        name: 'AdminKnowledge',
        component: KnowledgeManage,
        meta: { title: '知识库管理' },
      },
      {
        path: 'digital-human',
        name: 'AdminDigitalHuman',
        component: DigitalHumanManage,
        meta: { title: '数字人配置' },
      },
      { path: 'report', name: 'AdminReport', component: ReportView, meta: { title: '数据分析' } },
      { path: 'heatmap', name: 'AdminHeatmap', component: HeatmapView, meta: { title: '热力图' } },
      {
        path: 'notifications',
        name: 'AdminNotifications',
        component: NotificationManage,
        meta: { title: '消息通知' },
      },
      {
        path: 'feedback',
        name: 'AdminFeedback',
        component: FeedbackManage,
        meta: { title: '用户反馈' },
      },
    ],
  },
  // 炫酷版管理后台（路径前缀 /myadmin2）
  {
    path: '/myadmin2',
    component: AdminLayout2,
    meta: { requiresAdmin: true, title: '管理后台' }, // ✅ 这里加上了 title
    children: [
      { path: '', redirect: '/myadmin2/dashboard' },
      {
        path: 'dashboard',
        name: 'AdminDashboard2',
        component: DashboardView2,
        meta: { title: '仪表盘' },
      },
      {
        path: 'knowledge',
        name: 'AdminKnowledge2',
        component: KnowledgeManage2,
        meta: { title: '知识库管理' },
      },
      {
        path: 'digital-human',
        name: 'AdminDigitalHuman2',
        component: DigitalHumanManage2,
        meta: { title: '数字人配置' },
      },
      { path: 'report', name: 'AdminReport2', component: ReportView2, meta: { title: '数据分析' } },
      { path: 'heatmap', name: 'AdminHeatmap2', component: HeatmapView, meta: { title: '热力图' } },
      {
        path: 'notifications',
        name: 'AdminNotifications2',
        component: NotificationManage,
        meta: { title: '消息通知' },
      },
      {
        path: 'feedback',
        name: 'AdminFeedback2',
        component: FeedbackManage2,
        meta: { title: '用户反馈' },
      },
    ],
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta: { title: '登录' },
  },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
})

// Cookie 工具
function getCookie(name) {
  const match = document.cookie.match(new RegExp('(^| )' + name + '=([^;]+)'))
  return match ? decodeURIComponent(match[2]) : null
}

function deleteCookie(name) {
  document.cookie = `${name}=;expires=Thu, 01 Jan 1970 00:00:00 UTC;path=/`
}

function isJwtExpired() {
  const token = getCookie('jwt')
  if (!token) return true
  try {
    const payload = JSON.parse(atob(token.split('.')[1]))
    const now = Math.floor(Date.now() / 1000)
    return payload.exp && payload.exp < now
  } catch {
    return true
  }
}

// 路由守卫：检查管理员权限（两个版本共用）
router.beforeEach((to) => {
  if (to.matched.some((record) => record.meta.requiresAdmin)) {
    // JWT 过期或不存在 → 清除 Cookie 跳转登录页
    if (isJwtExpired()) {
      deleteCookie('jwt')
      deleteCookie('user_info')
      window.location.href = 'http://localhost:5000/login'
      return false
    }
    const userStr = getCookie('user_info')
    if (!userStr) {
      window.location.href = 'http://localhost:5000/login'
      return false
    }
    try {
      const user = JSON.parse(userStr)
      if (!user || !user.is_superuser) {
        alert('您没有权限访问管理后台')
        window.location.href = 'http://localhost:5000/login'
        return false
      }
    } catch (error) {
      log.error('解析用户信息失败:', error)
      deleteCookie('jwt')
      deleteCookie('user_info')
      window.location.href = 'http://localhost:5000/login'
      return false
    }
  }
  if (to.meta.title) {
    document.title = `${to.meta.title} - 管理后台`
  }
})

export default router
