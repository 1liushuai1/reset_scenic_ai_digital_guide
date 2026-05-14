<template>
  <div class="login-container">
    <div class="login-card">
      <div class="login-header">
        <h2>AI 数字导览系统</h2>
        <p>管理员登录</p>
      </div>

      <el-form
        ref="loginFormRef"
        :model="loginForm"
        :rules="loginRules"
        class="login-form"
      >
        <el-form-item prop="telephone">
          <el-input
            v-model="loginForm.telephone"
            placeholder="请输入手机号"
            size="large"
            :prefix-icon="User"
          />
        </el-form-item>

        <el-form-item prop="password">
          <el-input
            v-model="loginForm.password"
            type="password"
            placeholder="请输入密码"
            size="large"
            :prefix-icon="Lock"
            @keyup.enter="handleLogin"
          />
        </el-form-item>

        <el-form-item>
          <el-button
            type="primary"
            size="large"
            :loading="loading"
            @click="handleLogin"
            style="width: 100%"
          >
            {{ loading ? '登录中...' : '登录' }}
          </el-button>
        </el-form-item>

        <div class="login-footer">
          <el-link type="primary" @click="goToHome">返回首页</el-link>
          <el-link type="info" @click="showHelp">需要帮助？</el-link>
        </div>
      </el-form>

      <div class="login-notice">
        <el-alert
          title="管理员登录提示"
          type="info"
          description="仅允许超级管理员登录管理后台，普通用户请使用首页聊天功能。"
          show-icon
          :closable="false"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock } from '@element-plus/icons-vue'
import axios from 'axios'

const router = useRouter()
const loginFormRef = ref()

// 登录表单
const loginForm = reactive({
  telephone: '',
  password: ''
})

// 表单验证规则
const loginRules = {
  telephone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 20, message: '密码长度为6-20位', trigger: 'blur' }
  ]
}

const loading = ref(false)

// 处理登录
async function handleLogin() {
  try {
    await loginFormRef.value.validate()
  } catch (error) {
    return
  }

  loading.value = true

  try {
    const response = await axios.post('/api/users/login/', {
      telephone: loginForm.telephone,
      password: loginForm.password
    })

    const { token, user } = response.data

    // 保存 token 和用户信息到 localStorage
    localStorage.setItem('token', token)
    localStorage.setItem('user', JSON.stringify(user))

    ElMessage.success('登录成功')

    // 检查是否为超级管理员
    if (user.is_superuser) {
      // 跳转到管理后台
      router.push('/myadmin/dashboard')
    } else {
      ElMessage.warning('您不是超级管理员，无法访问管理后台')
      router.push('/')
    }

  } catch (error) {
    console.error('登录失败:', error)
    let errorMessage = '登录失败，请检查手机号和密码'
    if (error.response) {
      if (error.response.status === 400) {
        errorMessage = error.response.data.message || '手机号或密码错误'
      } else if (error.response.status === 500) {
        errorMessage = '服务器错误，请稍后再试'
      }
    }
    ElMessage.error(errorMessage)
  } finally {
    loading.value = false
  }
}

// 返回首页
function goToHome() {
  router.push('/')
}

// 显示帮助
function showHelp() {
  ElMessage.info('请联系系统管理员获取帮助')
}
</script>

<style scoped>
.login-container {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  padding: 20px;
}

.login-card {
  width: 100%;
  max-width: 400px;
  background-color: white;
  border-radius: 12px;
  padding: 40px 30px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
}

.login-header {
  text-align: center;
  margin-bottom: 30px;
}

.login-header h2 {
  margin: 0 0 10px 0;
  color: #333;
  font-size: 24px;
}

.login-header p {
  margin: 0;
  color: #666;
  font-size: 14px;
}

.login-form {
  margin-bottom: 30px;
}

.login-footer {
  display: flex;
  justify-content: space-between;
  margin-top: 20px;
}

.login-notice {
  margin-top: 30px;
}
</style>