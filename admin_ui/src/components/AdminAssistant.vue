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
      <svg
        t="1781510010733"
        class="icon"
        viewBox="0 0 1026 1024"
        version="1.1"
        xmlns="http://www.w3.org/2000/svg"
        p-id="19860"
        width="34"
        height="34"
      >
        <path
          d="M384 469.333333H85.333333c-46.933333 0-85.333333-38.4-85.333333-85.333333V85.333333c0-46.933333 38.4-85.333333 85.333333-85.333333h298.666667c46.933333 0 85.333333 38.4 85.333333 85.333333v298.666667c0 46.933333-38.4 85.333333-85.333333 85.333333z m0-85.333333v42.666667-42.666667zM85.333333 85.333333v298.666667h298.666667V85.333333H85.333333zM770.133333 512c-21.333333 0-40.533333-8.533333-55.466666-23.466667l-177.066667-177.066666c-14.933333-14.933333-23.466667-34.133333-23.466667-55.466667s8.533333-40.533333 23.466667-55.466667L714.666667 21.333333c29.866667-29.866667 81.066667-29.866667 110.933333 0L1002.666667 200.533333c14.933333 14.933333 23.466667 34.133333 23.466666 55.466667s-8.533333 40.533333-23.466666 55.466667l-177.066667 177.066666c-14.933333 14.933333-34.133333 23.466667-55.466667 23.466667z m-166.4-256l168.533334 168.533333L938.666667 256l-168.533334-168.533333-166.4 168.533333zM384 1024H85.333333c-46.933333 0-85.333333-38.4-85.333333-85.333333V640c0-46.933333 38.4-85.333333 85.333333-85.333333h298.666667c46.933333 0 85.333333 38.4 85.333333 85.333333v298.666667c0 46.933333-38.4 85.333333-85.333333 85.333333z m0-85.333333v42.666666-42.666666zM85.333333 640v298.666667h298.666667V640H85.333333zM940.8 1024h-298.666667c-46.933333 0-85.333333-38.4-85.333333-85.333333V640c0-46.933333 38.4-85.333333 85.333333-85.333333h298.666667c46.933333 0 85.333333 38.4 85.333333 85.333333v298.666667c0 46.933333-38.4 85.333333-85.333333 85.333333z m0-85.333333v42.666666-42.666666z m-298.666667-298.666667v298.666667h298.666667V640h-298.666667z"
          p-id="19861"
          fill="#e6e6e6"
        ></path>
      </svg>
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
            <div class="msg-bubble">
              {{ item.content }}
              <div v-if="item.draft" class="draft-actions">
                <el-button type="primary" size="small" @click="goToNotification(item.draft)">
                  去填写通知
                </el-button>
              </div>
            </div>
          </div>
          <div v-if="loading" class="msg-item assistant">
            <div class="msg-bubble typing">
              <span class="dot"></span><span class="dot"></span><span class="dot"></span>
            </div>
          </div>
        </div>
        <div class="chat-footer">
          <el-button
            :class="['mic-btn', { recording: isRecording }]"
            :disabled="loading"
            size="small"
            @click="toggleVoiceInput"
          >
            <el-icon><Microphone /></el-icon>
          </el-button>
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
import { ref, reactive, computed, nextTick, onUnmounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'
import { Close, Microphone } from '@element-plus/icons-vue'
import { sendAssistantMessage } from '@/api/admin'
import { exportReportData } from '@/utils/exportReport'

const router = useRouter()

// ---- 状态 ----
const visible = ref(false)
const inputText = ref('')
const loading = ref(false)
const exporting = ref(false)
const messages = reactive([])

// ---- 语音输入 ----
const isRecording = ref(false)
let mediaRecorder = null
let audioChunks = []
let silenceTimer = null
let audioContext = null
const SILENCE_TIMEOUT = 3000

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
  if (panelPos.x !== null) {
    style.right = 'auto'
    style.left = panelPos.x + 'px'
  }
  if (panelPos.y !== null) {
    style.bottom = 'auto'
    style.top = panelPos.y + 'px'
  }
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

// ---- 获取悬浮球当前视口位置 ----
function getBallViewportRect() {
  const bw = 54,
    bh = 54
  const dr = 28,
    db = 28
  let left, top
  if (ballPos.x !== null) {
    left = ballPos.x
    top = ballPos.y
  } else {
    left = window.innerWidth - bw - dr
    top = window.innerHeight - bh - db
  }
  return { left, top, right: left + bw, bottom: top + bh, width: bw, height: bh }
}

// ---- 点击悬浮球 ----
function onBallClick() {
  if (draggingBall) return
  if (!visible.value) {
    const ball = getBallViewportRect()
    const pw = 380,
      ph = 480,
      gap = 12
    let left = ball.right - pw
    let top = ball.top - ph - gap
    if (top < 10) top = ball.bottom + gap
    if (left < 8) left = 8
    if (left + pw > window.innerWidth - 8) left = window.innerWidth - pw - 8
    panelPos.x = left
    panelPos.y = top
  }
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

    switch (res.action) {
      case 'redirect':
        if (res.redirect_url) {
          let url = res.redirect_url
          if (router.currentRoute.value.path.startsWith('/myadmin2')) {
            url = url.replace('/myadmin/', '/myadmin2/')
          }
          router.push(url)
        }
        if (res.message) {
          messages.push({ role: 'assistant', content: res.message })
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
        if (res.message) {
          messages.push({ role: 'assistant', content: res.message })
        }
        break
      case 'draft_notification':
        messages.push({
          role: 'assistant',
          content: res.message,
          draft: { title: res.draft_title, content: res.draft_content },
        })
        break
      case 'show_message':
      default:
        if (res.message) {
          messages.push({ role: 'assistant', content: res.message })
        }
        break
    }
  } catch (e) {
    messages.push({ role: 'assistant', content: '抱歉，请求失败，请稍后重试。' })
  } finally {
    loading.value = false
    scrollToBottom()
  }
}

// ---- 语音输入 ----
async function toggleVoiceInput() {
  if (isRecording.value) {
    stopRecording()
    return
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    isRecording.value = true
    audioChunks = []

    let mimeType = 'audio/webm'
    if (!MediaRecorder.isTypeSupported(mimeType)) mimeType = 'audio/mp4'
    mediaRecorder = new MediaRecorder(stream, { mimeType })

    mediaRecorder.ondataavailable = (e) => {
      if (e.data.size > 0) audioChunks.push(e.data)
    }

    mediaRecorder.onstop = async () => {
      isRecording.value = false
      stream.getTracks().forEach((t) => t.stop())
      clearSilenceDetection()
      if (audioChunks.length === 0) return

      loading.value = true
      try {
        const formData = new FormData()
        formData.append('audio', new Blob(audioChunks, { type: mimeType }), 'rec.webm')
        const res = await axios.post('/api/speech-to-text', formData, { timeout: 15000 })
        if (res.data?.success && res.data.text) {
          inputText.value = res.data.text
        }
      } catch {
        // 识别失败，静默处理
      } finally {
        loading.value = false
      }
    }

    // 静音检测
    audioContext = new (window.AudioContext || window.webkitAudioContext)()
    const source = audioContext.createMediaStreamSource(stream)
    const analyser = audioContext.createAnalyser()
    analyser.fftSize = 256
    source.connect(analyser)
    const dataArray = new Uint8Array(analyser.fftSize)
    let silentFrames = 0

    silenceTimer = setInterval(() => {
      analyser.getByteTimeDomainData(dataArray)
      let sum = 0
      for (let i = 0; i < dataArray.length; i++) {
        const v = (dataArray[i] - 128) / 128
        sum += v * v
      }
      const rms = Math.sqrt(sum / dataArray.length)
      if (rms < 0.02) {
        silentFrames++
        if (silentFrames >= Math.ceil(SILENCE_TIMEOUT / 200)) {
          stopRecording()
        }
      } else {
        silentFrames = 0
      }
    }, 200)

    mediaRecorder.start(100)
  } catch {
    isRecording.value = false
  }
}

function stopRecording() {
  if (mediaRecorder && mediaRecorder.state !== 'inactive') {
    mediaRecorder.stop()
  }
}

function clearSilenceDetection() {
  if (silenceTimer) {
    clearInterval(silenceTimer)
    silenceTimer = null
  }
  if (audioContext) {
    audioContext.close()
    audioContext = null
  }
}

watch(visible, (val) => {
  if (val && messages.length === 0) {
    messages.push({ role: 'assistant', content: '你好，我是你的管理助手，请问有什么可以帮助你的吗？' })
  }
})

onUnmounted(() => {
  clearSilenceDetection()
  if (mediaRecorder && mediaRecorder.state !== 'inactive') {
    mediaRecorder.stop()
  }
})

// ---- 滚动到底部 ----
const bodyRef = ref(null)
function scrollToBottom() {
  nextTick(() => {
    if (bodyRef.value) {
      bodyRef.value.scrollTop = bodyRef.value.scrollHeight
    }
  })
}

// ---- 跳转到通知页面 ----
function goToNotification(draft) {
  const basePath = router.currentRoute.value.path.startsWith('/myadmin2') ? '/myadmin2' : '/myadmin'
  router.push({
    path: `${basePath}/notifications`,
    query: { title: draft.title, content: draft.content },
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
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease;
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
.dot:nth-child(1) {
  animation-delay: 0s;
}
.dot:nth-child(2) {
  animation-delay: 0.2s;
}
.dot:nth-child(3) {
  animation-delay: 0.4s;
}
@keyframes blink {
  0%,
  80%,
  100% {
    opacity: 0.3;
    transform: scale(0.9);
  }
  40% {
    opacity: 1;
    transform: scale(1);
  }
}

/* 草稿操作 */
.draft-actions {
  margin-top: 10px;
  text-align: right;
}

/* 语音按钮 */
.mic-btn {
  flex-shrink: 0;
  width: 32px;
  height: 32px;
  padding: 0;
  border-radius: 50%;
  transition: all 0.2s ease;
}
.mic-btn.recording {
  background: #f56c6c !important;
  border-color: #f56c6c !important;
  color: #fff !important;
  animation: pulse-mic 1s infinite ease-in-out;
}
@keyframes pulse-mic {
  0%,
  100% {
    box-shadow: 0 0 0 0 rgba(245, 108, 108, 0.5);
  }
  50% {
    box-shadow: 0 0 0 6px rgba(245, 108, 108, 0);
  }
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
  transition:
    opacity 0.22s ease,
    transform 0.22s ease;
}
.dialog-enter-from,
.dialog-leave-to {
  opacity: 0;
  transform: translateY(12px) scale(0.96);
}
</style>
