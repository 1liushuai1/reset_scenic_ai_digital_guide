import axios from 'axios'

// Cookie 工具
function getCookie(name) {
  const match = document.cookie.match(new RegExp('(^| )' + name + '=([^;]+)'))
  return match ? decodeURIComponent(match[2]) : null
}

function deleteCookie(name) {
  document.cookie = `${name}=;expires=Thu, 01 Jan 1970 00:00:00 UTC;path=/`
}

// 创建基础 axios 实例
const request = axios.create({
  timeout: 30000, // 30秒超时
})

// 请求拦截器：从 Cookie 读取 JWT 添加认证头
request.interceptors.request.use(
  config => {
    const token = getCookie('jwt')
    if (token) {
      config.headers.Authorization = `JWT ${token}`
    }
    return config
  },
  error => {
    return Promise.reject(error)
  }
)

// 响应拦截器：处理认证失败
request.interceptors.response.use(
  response => response.data,
  error => {
    if (error.response) {
      if (error.response.status === 401 || error.response.status === 403) {
        // 未认证/无权限，清除 Cookie 并跳转统一登录页
        deleteCookie('jwt')
        deleteCookie('user_info')
        window.location.href = 'http://localhost:5000/login'
        return Promise.reject(error)
      }
    }
    return Promise.reject(error)
  }
)

export default request