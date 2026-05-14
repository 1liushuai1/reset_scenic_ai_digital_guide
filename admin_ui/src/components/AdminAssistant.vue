<template>
  <div class="assistant-wrapper">
    <!-- 悬浮球 -->
    <div
      class="float-ball"
      :style="ballStyle"
      @mousedown="onDragStart"
      @click.stop="onBallClick"
      ref="ballRef"
    >
      <span class="ball-icon">?</span>
    </div>

    <!-- 对话框 -->
    <Transition name="dialog">
      <div v-if="visible" class="chat-panel" :style="panelStyle">
        <div class="chat-header" @mousedown="onPanelDragStart">
          <span>管理助手</span>
          <el-icon class="close-btn" @click.stop="visible = false"><Close /></el-icon>
        </div>
        <div class="chat-body" ref="bodyRef">
          <div v-for="(item, i) in messages" :key="i" :class="['msg-item', item.role]">
            <div class="msg-bubble">{{ item.content }}</div>
          </div>
          <div v-if="loading" class="msg-item assistant">
            <div class="msg-bubble typing"><span class="dot"></span><span class="dot"></span><span class="dot"></span></div>
          </div>
        </div>
        <div class="chat-footer">
          <el-input
            v-model="inputText"
            placeholder="输入指令，如「今日访问量」..."
            @keyup.enter="onSend"
            :disabled="loading"
            size="small"
          />
          <el-button
            type="primary"
            size="small"
            :disabled="loading || !inputText.trim()"
            :loading="loading"
            @click="onSend"
          >
            发送
          </el-button>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { ref, reactive, computed, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { Close } from '@element-plus/icons-vue'
import { sendAssistantMessage } from '@/api/admin'
import { exportReportData } from '@/utils/exportReport'

const router = useRouter()

// ---- 状态 ----
const visible = ref(false)
const inputText = ref('')
const loading = ref(false)
const exporting = ref(false)
const messages = reactive([])

// ---- 拖动 ----
const ballPos = reactive({ x: null, y: null })
const panelPos = reactive({ x: null, y: null })
let draggingBall = false
let draggingPanel = false
let dragStartX = 0
let dragStartY = 0
let origX = 0
let origY = 0

const ballStyle = computed(() => {
  const style = {}
  if (ballPos.x !== null) {
    style.right = 'auto'
    style.left = ballPos.x + 'px'
  }
  if (ballPos.y !== null) {
    style.bottom = 'auto'
    style.top = ballPos.y + 'px'
  }
  return style
})

const panelStyle = computed(() => {
  const style = {}
  if (panelPos.x !== null) style.left = panelPos.x + 'px'
  if (panelPos.y !== null) style.top = panelPos.y + 'px'
  return style
})

// ---- 悬浮球拖动 ----
function onDragStart(e) {
  if (e.button !== 0) return
  draggingBall = true
  dragStartX = e.clientX
  dragStartY = e.clientY
  const rect = e.currentTarget.getBoundingClientRect()
  origX = rect.left
  origY = rect.top
  document.addEventListener('mousemove', onBallDrag)
  document.addEventListener('mouseup', onBallDragEnd)
}

function onBallDrag(e) {
  const dx = e.clientX - dragStartX
  const dy = e.clientY - dragStartY
  ballPos.x = origX + dx
  ballPos.y = origY + dy
}

function onBallDragEnd() {
  draggingBall = false
  document.removeEventListener('mousemove', onBallDrag)
  document.removeEventListener('mouseup', onBallDragEnd)
}

// ---- 面板拖动 ----
function onPanelDragStart(e) {
  if (e.target.closest('.close-btn')) return
  draggingPanel = true
  dragStartX = e.clientX
  dragStartY = e.clientY
  const rect = e.currentTarget.parentElement.getBoundingClientRect()
  origX = rect.left
  origY = rect.top
  document.addEventListener('mousemove', onPanelDrag)
  document.addEventListener('mouseup', onPanelDragEnd)
}

function onPanelDrag(e) {
  const dx = e.clientX - dragStartX
  const dy = e.clientY - dragStartY
  panelPos.x = origX + dx
  panelPos.y = origY + dy
}

function onPanelDragEnd() {
  draggingPanel = false
  document.removeEventListener('mousemove', onPanelDrag)
  document.removeEventListener('mouseup', onPanelDragEnd)
}

// ---- 点击悬浮球 ----
function onBallClick() {
  if (draggingBall) return
  visible.value = !visible.value
}

// ---- 发送消息 ----
async function onSend() {
  const text = inputText.value.trim()
  if (!text || loading.value) return

  messages.push({ role: 'user', content: text })
  inputText.value = ''
  loading.value = true
  scrollToBottom()

  try {
    const res = await sendAssistantMessage(text)

    if (res.message) {
      messages.push({ role: 'assistant', content: res.message })
    }

    switch (res.action) {
      case 'redirect':
        if (res.redirect_url) {
          let url = res.redirect_url
          if (router.currentRoute.value.path.startsWith('/myadmin2')) {
            url = url.replace('/myadmin/', '/myadmin2/')
          }
          router.push(url)
          visible.value = false
        }
        break
      case 'trigger_export':
        if (exporting.value) return
        exporting.value = true
        try {
          await exportReportData()
        } finally {
          exporting.value = false
        }
        break
      case 'show_message':
      default:
        break
    }
  } catch (e) {
    messages.push({ role: 'assistant', content: '抱歉，请求失败，请稍后重试。' })
  } finally {
    loading.value = false
    scrollToBottom()
  }
}

// ---- 滚动到底部 ----
const bodyRef = ref(null)
function scrollToBottom() {
  nextTick(() => {
    if (bodyRef.value) {
      bodyRef.value.scrollTop = bodyRef.value.scrollHeight
    }
  })
}
</script>

<style scoped>
.assistant-wrapper {
  position: fixed;
  z-index: 9999;
  pointer-events: none;
}

/* 悬浮球 */
.float-ball {
  position: fixed;
  right: 28px;
  bottom: 28px;
  width: 54px;
  height: 54px;
  border-radius: 50%;
  background: linear-gradient(135deg, #409eff, #6366f1);
  box-shadow: 0 4px 16px rgba(64, 158, 255, 0.45);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  user-select: none;
  pointer-events: all;
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}
.float-ball:hover {
  transform: scale(1.08);
  box-shadow: 0 6px 24px rgba(64, 158, 255, 0.6);
}
.ball-icon {
  font-size: 26px;
  font-weight: 700;
}

/* 对话框 */
.chat-panel {
  position: fixed;
  right: 28px;
  bottom: 96px;
  width: 380px;
  height: 480px;
  background: #fff;
  border-radius: 14px;
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.18);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  pointer-events: all;
}
.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 18px;
  height: 46px;
  font-size: 15px;
  font-weight: 600;
  color: #fff;
  background: linear-gradient(135deg, #409eff, #6366f1);
  cursor: move;
  user-select: none;
  border-radius: 14px 14px 0 0;
}
.close-btn {
  font-size: 18px;
  cursor: pointer;
  opacity: 0.85;
}
.close-btn:hover {
  opacity: 1;
}

/* 消息区 */
.chat-body {
  flex: 1;
  overflow-y: auto;
  padding: 14px 16px;
  background: #f8f9fc;
}
.msg-item {
  margin-bottom: 12px;
  display: flex;
}
.msg-item.user {
  justify-content: flex-end;
}
.msg-item .msg-bubble {
  max-width: 78%;
  padding: 10px 14px;
  border-radius: 10px;
  font-size: 13px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}
.msg-item.user .msg-bubble {
  background: #409eff;
  color: #fff;
  border-bottom-right-radius: 3px;
}
.msg-item.assistant .msg-bubble {
  background: #fff;
  color: #303133;
  border-bottom-left-radius: 3px;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.06);
}

/* typing */
.typing {
  display: flex;
  align-items: center;
  gap: 5px;
  padding: 14px 18px;
}
.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #c0c4cc;
  animation: blink 1.4s infinite ease-in-out both;
}
.dot:nth-child(1) { animation-delay: 0s; }
.dot:nth-child(2) { animation-delay: 0.2s; }
.dot:nth-child(3) { animation-delay: 0.4s; }
@keyframes blink {
  0%, 80%, 100% { opacity: 0.3; transform: scale(0.9); }
  40% { opacity: 1; transform: scale(1); }
}

/* 输入区 */
.chat-footer {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border-top: 1px solid #ebeef5;
  background: #fff;
}

/* 过渡动画 */
.dialog-enter-active,
.dialog-leave-active {
  transition: opacity 0.22s ease, transform 0.22s ease;
}
.dialog-enter-from,
.dialog-leave-to {
  opacity: 0;
  transform: translateY(12px) scale(0.96);
}
</style>
