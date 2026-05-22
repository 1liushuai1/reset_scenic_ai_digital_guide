<template>
  <div class="login-redirect-container">
    <div class="redirect-card">
      <el-icon class="loading-icon" :size="48"><Loading /></el-icon>
      <h2>正在跳转到统一登录...</h2>
      <p>管理员请使用数字人登录页的「管理员」模式登录</p>
    </div>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Loading } from '@element-plus/icons-vue'

const FLASK_LOGIN_URL = 'http://localhost:5000/login'
const router = useRouter()

function getCookie(name) {
  const match = document.cookie.match(new RegExp('(^| )' + name + '=([^;]+)'))
  return match ? decodeURIComponent(match[2]) : null
}

onMounted(() => {
  const jwt = getCookie('jwt')
  const userInfoStr = getCookie('user_info')

  if (jwt && userInfoStr) {
    try {
      const user = JSON.parse(userInfoStr)
      if (user.is_superuser) {
        // 已登录管理员 → 直接进后台
        router.push('/myadmin/dashboard')
        return
      }
    } catch (e) { /* fall through */ }
  }

  // 未登录或非管理员 → 跳转 Flask 统一登录页
  window.location.href = FLASK_LOGIN_URL
})
</script>

<style scoped>
.login-redirect-container {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  padding: 20px;
}

.redirect-card {
  width: 100%;
  max-width: 400px;
  background-color: white;
  border-radius: 12px;
  padding: 48px 30px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
  text-align: center;
}

.loading-icon {
  color: #3b82f6;
  animation: spin 1s linear infinite;
  margin-bottom: 20px;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.redirect-card h2 {
  margin: 0 0 10px 0;
  color: #333;
  font-size: 18px;
}

.redirect-card p {
  margin: 0;
  color: #666;
  font-size: 13px;
}
</style>