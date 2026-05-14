import request from './request.js'

// 创建 axios 实例（基于 request 实例扩展）
const api = request.create({
  baseURL: '/chat',
  headers: {
    'Content-Type': 'application/json',
  },
})

/**
 * 开始一个新的聊天会话
 * @returns {Promise<{session_id: string}>}
 */
export const startSession = async () => {
  try {
    const response = await api.post('/start/')
    return response.data
  } catch (error) {
    console.error('启动会话失败:', error)
    throw error
  }
}

/**
 * 发送消息到聊天API
 * @param {string} sessionId - 会话ID
 * @param {string} question - 用户问题
 * @returns {Promise<{answer: string}>}
 */
export const sendMessage = async (sessionId, question) => {
  try {
    const response = await api.post('/', {
      session_id: sessionId,
      question: question,
    })
    return response.data
  } catch (error) {
    console.error('发送消息失败:', error)
    throw error
  }
}

export default {
  startSession,
  sendMessage,
}
