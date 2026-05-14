<template>
  <div class="chat-container">
    <!-- 会话状态 -->
    <div v-if="loadingSession" class="session-status">
      <div class="loading-spinner"></div>
      <span>正在初始化会话...</span>
    </div>

    <div v-else-if="sessionError" class="session-error">
      <p>会话初始化失败</p>
      <button @click="initSession" class="retry-btn">重试</button>
    </div>

    <!-- 聊天界面 -->
    <div v-else class="chat-window">
      <!-- 消息区域 -->
      <div class="messages-container" ref="messagesContainer">
        <div
          v-for="(message, index) in messages"
          :key="index"
          :class="['message', message.type === 'user' ? 'user-message' : 'bot-message']"
        >
          <div class="message-content">
            <div class="message-header">
              <span class="sender">{{ message.type === 'user' ? '您' : 'AI助手' }}</span>
              <span class="time">{{ formatTime(message.timestamp) }}</span>
            </div>
            <div class="message-text">{{ message.text }}</div>
          </div>
        </div>

        <!-- 加载指示器 -->
        <div v-if="loading" class="loading-indicator">
          <div class="typing-dots">
            <span></span>
            <span></span>
            <span></span>
          </div>
          <span>AI 正在思考...</span>
        </div>
      </div>

      <!-- 输入区域 -->
      <div class="input-area">
        <form @submit.prevent="handleSendMessage">
          <div class="input-wrapper">
            <input
              v-model="inputText"
              type="text"
              placeholder="请输入您的问题..."
              :disabled="loading"
              @keyup.enter="handleSendMessage"
              class="message-input"
            />
            <button type="submit" :disabled="!inputText.trim() || loading" class="send-btn">
              发送
            </button>
          </div>
          <div class="input-hint">按 Enter 发送，Shift+Enter 换行</div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick, watch } from 'vue'
import { startSession, sendMessage } from '@/api/chat.js'

// 响应式数据
const loadingSession = ref(true)
const sessionError = ref(false)
const sessionId = ref('')
const messages = ref([])
const inputText = ref('')
const loading = ref(false)
const messagesContainer = ref(null)

// 初始化会话
const initSession = async () => {
  loadingSession.value = true
  sessionError.value = false
  try {
    const response = await startSession()
    sessionId.value = response.session_id
    addMessage('bot', '您好！我是 AI 数字导览助手，请问有什么可以帮助您的？')
  } catch (error) {
    console.error('初始化会话失败:', error)
    sessionError.value = true
  } finally {
    loadingSession.value = false
  }
}

// 添加消息到列表
const addMessage = (type, text) => {
  messages.value.push({
    type,
    text,
    timestamp: new Date(),
  })
  scrollToBottom()
}

// 发送消息（使用 handleSendMessage 避免与导入的 sendMessage 冲突）
const handleSendMessage = async () => {
  const text = inputText.value.trim()
  if (!text || loading.value) return

  // 添加用户消息
  addMessage('user', text)
  inputText.value = ''

  // 发送到 API
  loading.value = true
  try {
    const response = await sendMessage(sessionId.value, text)
    addMessage('bot', response.answer)
  } catch (error) {
    console.error('API 调用失败:', error)
    addMessage('bot', '抱歉，处理您的请求时出现了问题。请稍后重试。')
  } finally {
    loading.value = false
  }
}

// 滚动到消息底部
const scrollToBottom = () => {
  nextTick(() => {
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  })
}

// 格式化时间
const formatTime = (date) => {
  return date.toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
  })
}

// 监听消息变化，自动滚动
watch(messages, scrollToBottom, { deep: true })

// 组件挂载时初始化会话
onMounted(() => {
  initSession()
})
</script>

<style scoped>
/* 样式保持不变，省略... 你可以直接复制之前样式，或者保留现有样式 */
.chat-container {
  height: 100%;
  display: flex;
  flex-direction: column;
}
.session-status {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 400px;
  color: #666;
  gap: 16px;
}
.loading-spinner {
  width: 40px;
  height: 40px;
  border: 4px solid #f3f3f3;
  border-top: 4px solid #3498db;
  border-radius: 50%;
  animation: spin 1s linear infinite;
}
@keyframes spin {
  0% {
    transform: rotate(0deg);
  }
  100% {
    transform: rotate(360deg);
  }
}
.session-error {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 400px;
  color: #e74c3c;
  gap: 16px;
}
.retry-btn {
  padding: 8px 24px;
  background-color: #3498db;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 14px;
}
.retry-btn:hover {
  background-color: #2980b9;
}
.chat-window {
  display: flex;
  flex-direction: column;
  height: 600px;
  background-color: white;
  border-radius: 12px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  overflow: hidden;
}
.messages-container {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  background-color: #fafafa;
}
.message {
  margin-bottom: 20px;
  animation: fadeIn 0.3s ease;
}
@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
.message-content {
  max-width: 80%;
  padding: 12px 16px;
  border-radius: 12px;
  position: relative;
}
.user-message .message-content {
  background-color: #3498db;
  color: white;
  margin-left: auto;
  border-bottom-right-radius: 4px;
}
.bot-message .message-content {
  background-color: #f0f0f0;
  color: #333;
  margin-right: auto;
  border-bottom-left-radius: 4px;
}
.message-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
  font-size: 12px;
}
.user-message .message-header {
  color: rgba(255, 255, 255, 0.8);
}
.bot-message .message-header {
  color: #666;
}
.sender {
  font-weight: 60px;
}
.time {
  opacity: 0.8;
}
.message-text {
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-word;
}
.loading-indicator {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background-color: #f0f0f0;
  border-radius: 12px;
  color: #666;
  width: fit-content;
  margin-top: 8px;
  border-bottom-left-radius: 4px;
}
.typing-dots {
  display: flex;
  gap: 4px;
}
.typing-dots span {
  width: 8px;
  height: 8px;
  background-color: #666;
  border-radius: 50%;
  animation: bounce 1.4s infinite ease-in-out both;
}
.typing-dots span:nth-child(1) {
  animation-delay: -0.32s;
}
.typing-dots span:nth-child(2) {
  animation-delay: -0.16s;
}
@keyframes bounce {
  0%,
  80%,
  100% {
    transform: scale(0);
  }
  40% {
    transform: scale(1);
  }
}
.input-area {
  border-top: 1px solid #e0e0e0;
  padding: 20px;
  background-color: white;
}
.input-wrapper {
  display: flex;
  gap: 12px;
  margin-bottom: 8px;
}
.message-input {
  flex: 1;
  padding: 12px 16px;
  border: 2px solid #e0e0e0;
  border-radius: 8px;
  font-size: 16px;
  transition: border-color 0.2s;
}
.message-input:focus {
  outline: none;
  border-color: #3498db;
}
.message-input:disabled {
  background-color: #f5f5f5;
  cursor: not-allowed;
}
.send-btn {
  padding: 12px 32px;
  background-color: #3498db;
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 16px;
  cursor: pointer;
  transition: background-color 0.2s;
}
.send-btn:hover:not(:disabled) {
  background-color: #2980b9;
}
.send-btn:disabled {
  background-color: #cccccc;
  cursor: not-allowed;
}
.input-hint {
  font-size: 12px;
  color: #888;
  text-align: center;
}
@media (max-width: 768px) {
  .chat-window {
    height: calc(100vh - 200px);
    border-radius: 0;
  }
  .message-content {
    max-width: 90%;
  }
  .input-wrapper {
    flex-direction: column;
  }
  .send-btn {
    padding: 12px;
  }
  .messages-container {
    padding: 16px;
  }
  .input-area {
    padding: 16px;
  }
}
</style>
