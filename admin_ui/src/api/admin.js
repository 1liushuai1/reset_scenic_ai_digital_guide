// 在 src/api/admin.js 中封装管理后台 API（基于现有文件优化，函数名按您的要求调整）：

import axios from 'axios'
import createLogger from '@/utils/logger'

const log = createLogger('admin')

// Cookie 工具
function getCookie(name) {
  const match = document.cookie.match(new RegExp('(^| )' + name + '=([^;]+)'))
  return match ? decodeURIComponent(match[2]) : null
}

function deleteCookie(name) {
  document.cookie = `${name}=;expires=Thu, 01 Jan 1970 00:00:00 UTC;path=/`
}

// 创建 axios 实例
const api = axios.create({
  baseURL: '/api/myadmin',
  timeout: 30000, // 30秒超时
})

// 请求拦截器：从 Cookie 读取 JWT 添加认证头
api.interceptors.request.use(
  (config) => {
    const token = getCookie('jwt')
    if (token) {
      config.headers.Authorization = `JWT ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  },
)

// 响应拦截器：处理认证失败
api.interceptors.response.use(
  (response) => response.data,
  (error) => {
    if (error.response) {
      if (error.response.status === 401) {
        // 未认证，清除 Cookie 并跳转统一登录页
        log.warn('401 未认证，跳转登录')
        deleteCookie('jwt')
        deleteCookie('user_info')
        window.location.href = 'http://localhost:5000/login'
      } else if (error.response.status === 403) {
        // 未登录或权限不足，清除 Cookie 并跳转登录页
        log.warn('403 权限不足，跳转登录')
        deleteCookie('jwt')
        deleteCookie('user_info')
        window.location.href = 'http://localhost:5000/login'
      }
    }
    return Promise.reject(error)
  },
)

/**
 * 知识库管理
 */

/**
 * 获取知识库列表
 * @param {Object} params - 查询参数（包含 page, pageSize 等）
 * @returns {Promise<Object>} 知识库列表数据
 */
export const getKnowledgeList = async (params = {}) => {
  try {
    const response = await api.get('/knowledge/', {
      params: {
        page: params.page || 1,
        page_size: params.pageSize || 10,
        ...params,
      },
    })
    return response
  } catch (error) {
    throw error
  }
}

/**
 * 上传知识文档
 * @param {FormData} formData - 包含文档数据的 FormData
 * @returns {Promise<Object>} 上传结果
 */
export const uploadKnowledge = async (formData) => {
  try {
    const response = await api.post('/knowledge/', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
    return response
  } catch (error) {
    throw error
  }
}

/**
 * 删除知识文档
 * @param {string|number} id - 文档ID
 * @returns {Promise<void>}
 */
export const deleteKnowledge = async (id) => {
  try {
    await api.delete(`/knowledge/${id}/`)
  } catch (error) {
    throw error
  }
}

/**
 * 数字人管理
 */

/**
 * 获取数字人配置
 * @returns {Promise<Object>} 数字人配置信息
 */
export const getDigitalHuman = async () => {
  try {
    const response = await api.get('/digital_human/')
    return response
  } catch (error) {
    throw error
  }
}

/**
 * 更新数字人配置
 * @param {Object} data - 更新数据
 * @returns {Promise<Object>} 更新后的配置
 */
export const updateDigitalHuman = async (data) => {
  try {
    const response = await api.put('/digital_human/1/', data)
    return response
  } catch (error) {
    throw error
  }
}

/**
 * 数据报告
 */

/**
 * 获取分析报告
 * @param {Object} params - 查询参数（包含 startDate, endDate 等）
 * @returns {Promise<Object>} 报告数据
 */
export const getReport = async (params = {}) => {
  try {
    const response = await api.get('/report/', {
      params: {
        start: params.startDate,
        end: params.endDate,
        ...params,
      },
    })
    return response
  } catch (error) {
    throw error
  }
}

/**
 * 获取仪表盘数据
 * @returns {Promise<Object>} 仪表盘数据
 */
export const getDashboard = async () => {
  try {
    const response = await api.get('/dashboard/')
    return response
  } catch (error) {
    throw error
  }
}

/**
 * 管理后台智能助手
 * @param {string} text - 用户输入的指令文本
 * @returns {Promise<Object>} { action, message, redirect_url }
 */
export const sendAssistantMessage = async (text) => {
  try {
    const response = await api.post('/assistant/', { text })
    return response
  } catch (error) {
    throw error
  }
}

/**
 * 消息通知管理
 */

/**
 * 获取通知列表
 * @param {Object} params - { active: true/false } 可选筛选
 * @returns {Promise<Object>} 通知列表
 */
export const getNotifications = async (params = {}) => {
  try {
    const response = await api.get('/notifications/', { params })
    return response
  } catch (error) {
    throw error
  }
}

/**
 * 创建新通知
 * @param {Object} data - { title, content }
 * @returns {Promise<Object>} 创建的通知
 */
export const createNotification = async (data) => {
  try {
    const response = await api.post('/notifications/', data)
    return response
  } catch (error) {
    throw error
  }
}

/**
 * 停用通知（软删除）
 * @param {string} id - 通知ID
 * @returns {Promise<Object>} 更新后的通知
 */
export const deactivateNotification = async (id) => {
  try {
    const response = await api.delete(`/notifications/${id}/`)
    return response
  } catch (error) {
    throw error
  }
}

/**
 * 用户反馈管理
 */

/**
 * 获取用户文字反馈列表
 * @param {Object} params - 查询参数
 * @returns {Promise<Object>} { stats: { total_feedback }, items: [{ id, content, user, phone, created_at }] }
 */
export const getFeedbackList = async (params = {}) => {
  try {
    const response = await api.get('/feedback/', { params })
    return response
  } catch (error) {
    throw error
  }
}

// 默认导出所有 API
export default {
  getKnowledgeList,
  uploadKnowledge,
  deleteKnowledge,
  getDigitalHuman,
  updateDigitalHuman,
  getReport,
  getDashboard,
  sendAssistantMessage,
  getNotifications,
  createNotification,
  deactivateNotification,
  getFeedbackList,
}
