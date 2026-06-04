// ═══════════════════════════════════════════════════════
//  AI数字人导游 - 聊天页面逻辑
// ═══════════════════════════════════════════════════════

const app = getApp();
const api = require('../../utils/api');
const auth = require('../../utils/auth');
const util = require('../../utils/util');

// 录音管理器
const recorder = wx.getRecorderManager();
// 音频播放器
let audioCtx = null;

Page({
  data: {
    // 聊天状态
    messages: [],
    sessionId: '',
    aiReady: false,
    isSending: false,
    scrollToView: '',
    scrollHeight: 500,

    // 输入状态
    inputText: '',
    inputMode: 'text',  // 'text' | 'voice'

    // 录音状态
    isRecording: false,
    showRecordOverlay: false,
    recordWaveHeight: 40,
    recordTimer: null,

    // 快捷问题
    quickQuestions: [
      '灵山大佛有多高？',
      '请介绍一下梵宫',
      '九龙灌浴表演时间',
      '门票价格和优惠政策',
      '推荐一条游览路线',
      '景区有什么特色美食',
    ],
  },

  /* ========== 生命周期 ========== */
  onLoad() {
    // 计算滚动区域高度
    this.calcScrollHeight();

    // 初始化录音管理器
    this.initRecorder();

    // 检查登录状态，未登录也可游客模式聊天
    app.checkLoginStatus();
  },

  onShow() {
    // 检查快捷问题（防止快速切换重复触发）
    const quick = app.globalData.quickQuestion;
    if (quick && !this._quickPending && !this.data.isSending) {
      app.globalData.quickQuestion = '';
      this._quickPending = true;
      setTimeout(() => {
        this._quickPending = false;
        this.sendMessage(quick);
      }, 400);
    }

    // 仅在非发送状态恢复会话（避免与快捷发送冲突）
    if (!this.data.messages.length && !this.data.isSending) {
      const existingSid = auth.getSessionId();
      if (existingSid) {
        this.setData({ sessionId: existingSid, aiReady: true });
        this.loadHistory(existingSid);
      }
    }
  },

  onHide() {
    // 停止录音
    if (this.data.isRecording) {
      recorder.stop();
    }
    // 停止音频播放
    this.stopAudio();
  },

  onUnload() {
    this.stopAudio();
    if (recorder) {
      try { recorder.stop(); } catch (e) { /* 忽略 */ }
    }
  },

  /* ========== 初始化 ========== */
  calcScrollHeight() {
    const windowWidth = app.globalData.windowWidth || wx.getWindowInfo().windowWidth;
    const windowHeight = app.globalData.windowHeight || wx.getWindowInfo().windowHeight;
    // 顶部栏 ~104rpx + 底部输入区 ~100rpx
    const headerH = 104 / 750 * windowWidth;
    const inputH = 100 / 750 * windowWidth;
    this.setData({
      scrollHeight: windowHeight - headerH - inputH,
    });
  },

  initRecorder() {
    recorder.onStart(() => {
      this.setData({ isRecording: true, showRecordOverlay: true });
      this.startRecordWave();
    });

    recorder.onStop((res) => {
      this.setData({ isRecording: false, showRecordOverlay: false });
      this.stopRecordWave();

      const { tempFilePath, duration } = res;
      if (duration < 800) {
        wx.showToast({ title: '录音时间太短', icon: 'none' });
        return;
      }
      // 上传音频进行识别
      this.handleVoiceInput(tempFilePath);
    });

    recorder.onError((err) => {
      this.setData({ isRecording: false, showRecordOverlay: false });
      this.stopRecordWave();
      wx.showToast({ title: '录音失败，请重试', icon: 'none' });
    });
  },

  /* ========== 消息管理 ========== */

  /** 发送消息（主入口） */
  async sendMessage(content) {
    if (this.data.isSending) return;
    if (!content || !content.trim()) return;

    const text = content.trim();
    this.setData({ isSending: true, inputText: '' });

    // 添加用户消息
    const userMsg = {
      id: util.generateId(),
      role: 'user',
      content: text,
      time: new Date().toISOString(),
    };
    this.appendMessage(userMsg);

    // 添加 AI 占位消息（打字中）
    const aiMsgId = util.generateId();
    const aiMsg = {
      id: aiMsgId,
      role: 'assistant',
      content: '',
      typing: true,
      time: new Date().toISOString(),
      interactionId: null,
      feedback: null,
      isPlaying: false,
    };
    this.appendMessage(aiMsg);
    this.scrollToBottom();

    try {
      // 确保有可用会话
      await this.ensureSession();

      // 发送消息到后端
      const response = await api.chatApi.sendMessage(text, this.data.sessionId);

      // 解析 SSE 响应
      const parsed = api.parseSSEResponse(
        typeof response === 'string' ? response : JSON.stringify(response)
      );

      if (parsed.error) {
        throw new Error(parsed.error);
      }

      const replyText = parsed.fullText || '抱歉，我暂时无法回答这个问题。';

      // 更新 AI 消息
      this.updateMessage(aiMsgId, {
        content: replyText,
        typing: false,
        interactionId: parsed.interactionId,
      });

      this.setData({ isSending: false });
      this.scrollToBottom();

    } catch (err) {
      console.error('发送消息失败:', err);
      const errorText = err.message || '网络连接失败，请稍后再试';
      this.updateMessage(aiMsgId, {
        content: `抱歉，${errorText}`,
        typing: false,
      });
      this.setData({ isSending: false });
    }
  },

  /** 用户点击发送按钮 */
  sendText() {
    const text = this.data.inputText;
    if (!text || !text.trim()) return;
    this.sendMessage(text);
  },

  /** 输入框内容变化 */
  onInput(e) {
    this.setData({ inputText: e.detail.value });
  },

  /** 快捷问题 */
  sendQuick(e) {
    const q = e.currentTarget.dataset.q;
    this.sendMessage(q);
  },

  /** 追加消息到列表 */
  appendMessage(msg) {
    const messages = [...this.data.messages, msg];
    this.setData({ messages });
  },

  /** 更新指定消息 */
  updateMessage(msgId, updates) {
    const messages = this.data.messages.map(m =>
      m.id === msgId ? { ...m, ...updates } : m
    );
    this.setData({ messages });
  },

  /** 滚动到底部 */
  scrollToBottom() {
    const msgs = this.data.messages;
    if (msgs.length > 0) {
      const last = msgs[msgs.length - 1];
      this.setData({ scrollToView: `msg-${last.id}` });
    }
  },

  /* ========== 会话管理 ========== */

  /** 确保存在有效会话 */
  async ensureSession() {
    if (this.data.sessionId) return;

    try {
      const res = await api.chatApi.startSession();
      const sid = res.session_id;
      this.setData({ sessionId: sid, aiReady: true });
      auth.setSessionId(sid);
    } catch (err) {
      console.error('创建会话失败:', err);
      throw new Error('创建会话失败，请重试');
    }
  },

  /** 新建会话 */
  async newSession() {
    if (this.data.isSending) {
      wx.showToast({ title: '请等待当前回复完成', icon: 'none' });
      return;
    }

    auth.clearSessionId();
    this.setData({
      sessionId: '',
      messages: [],
      aiReady: false,
    });

    wx.showToast({ title: '已开启新对话', icon: 'success' });

    // 自动创建新会话
    try {
      await this.ensureSession();
    } catch (e) {
      // 新会话将在首次发消息时创建
    }
  },

  /** 加载历史消息 */
  async loadHistory(sessionId) {
    try {
      const res = await api.chatApi.getHistory(sessionId, 30);
      const interactions = res.interactions || [];
      if (interactions.length === 0) return;

      const messages = [];
      interactions.forEach(item => {
        messages.push({
          id: util.generateId(),
          role: 'user',
          content: item.question,
          time: item.created_at,
        });
        messages.push({
          id: util.generateId(),
          role: 'assistant',
          content: item.answer,
          time: item.created_at,
          interactionId: item.id,
          feedback: item.feedback,
          isPlaying: false,
        });
      });
      this.setData({ messages });
      this.scrollToBottom();
    } catch (err) {
      console.error('加载历史失败:', err);
    }
  },

  /* ========== 语音输入 ========== */

  /** 切换输入模式 */
  switchInputMode(e) {
    const mode = e.currentTarget.dataset.mode;
    this.setData({ inputMode: mode });
  },

  /** 开始录音 */
  startRecord() {
    if (this.data.isRecording) return;

    // 检查录音权限
    wx.getSetting({
      success: (res) => {
        if (res.authSetting['scope.record'] === false) {
          wx.showModal({
            title: '需要录音权限',
            content: '请允许使用麦克风进行语音交互',
            success: (modalRes) => {
              if (modalRes.confirm) {
                wx.openSetting({});
              }
            }
          });
          return;
        }
        // 开始录音
        recorder.start({
          duration: 60000,       // 最长60秒
          sampleRate: 16000,
          numberOfChannels: 1,
          encodeBitRate: 48000,
          format: 'mp3',
        });
      }
    });
  },

  /** 停止录音 */
  stopRecord() {
    if (this.data.isRecording) {
      recorder.stop();
    }
  },

  /** 取消录音 */
  cancelRecord() {
    recorder.stop();
    wx.showToast({ title: '已取消', icon: 'none' });
  },
  cancelVoice() {
    this.cancelRecord();
  },

  /** 开始录音波形动画 */
  startRecordWave() {
    let growing = true;
    let height = 40;
    this._recordTimer = setInterval(() => {
      if (growing) {
        height += 8;
        if (height >= 80) growing = false;
      } else {
        height -= 8;
        if (height <= 30) growing = true;
      }
      this.setData({ recordWaveHeight: height });
    }, 120);
  },

  /** 停止录音波形动画 */
  stopRecordWave() {
    if (this._recordTimer) {
      clearInterval(this._recordTimer);
      this._recordTimer = null;
    }
  },

  /** 处理语音输入（上传识别） */
  async handleVoiceInput(filePath) {
    wx.showLoading({ title: '识别中...' });

    try {
      const res = await api.digitalHumanApi.speechToText(filePath);
      wx.hideLoading();

      const text = (res && res.text) || '';
      if (text && text !== '抱歉，没有识别到语音内容') {
        this.sendMessage(text);
      } else {
        wx.showToast({ title: '未识别到语音内容', icon: 'none' });
      }
    } catch (err) {
      wx.hideLoading();
      console.error('语音识别失败:', err);
      wx.showToast({ title: '语音识别失败', icon: 'none' });
    }
  },

  /* ========== TTS 语音播放 ========== */

  /** 播放 TTS 语音 */
  async playTTS(e) {
    const { id, text } = e.currentTarget.dataset;
    if (!text) return;

    // 如果正在播放同一条消息，则停止
    const msg = this.data.messages.find(m => m.id === id);
    if (msg && msg.isPlaying) {
      this.stopAudio();
      this.updateMessage(id, { isPlaying: false });
      return;
    }

    // 先停止之前的播放
    this.stopAudio();
    // 重置所有消息的播放状态
    const resetMsgs = this.data.messages.map(m =>
      m.role === 'assistant' ? { ...m, isPlaying: false } : m
    );
    this.setData({ messages: resetMsgs });

    try {
      wx.showLoading({ title: '合成语音中...' });
      const res = await api.digitalHumanApi.textToSpeech(text);
      wx.hideLoading();

      if (!res || !res.success) {
        throw new Error(res?.error || 'TTS失败');
      }

      // audio_url 格式如 "/audio/abc123.mp3"，直接拼接域名即可
      const audioUrl = res.audio_url;
      const fullUrl = getApp().globalData.digitalHumanUrl + audioUrl;

      // 创建音频上下文
      audioCtx = wx.createInnerAudioContext();
      audioCtx.src = fullUrl;
      audioCtx.autoplay = true;

      this.updateMessage(id, { isPlaying: true });

      audioCtx.onPlay(() => {
        console.log('TTS 开始播放');
      });

      audioCtx.onEnded(() => {
        this.updateMessage(id, { isPlaying: false });
        audioCtx = null;
      });

      audioCtx.onError((err) => {
        console.error('TTS 播放失败:', err);
        this.updateMessage(id, { isPlaying: false });
        wx.showToast({ title: '语音播放失败', icon: 'none' });
        audioCtx = null;
      });

    } catch (err) {
      wx.hideLoading();
      console.error('TTS 请求失败:', err);
      wx.showToast({ title: '语音合成失败', icon: 'none' });
    }
  },

  /** 停止音频播放 */
  stopAudio() {
    if (audioCtx) {
      try {
        audioCtx.stop();
        audioCtx.destroy();
      } catch (e) {
        // 忽略
      }
      audioCtx = null;
    }
  },

  /* ========== 反馈 ========== */

  /** 发送反馈（点赞/踩） */
  async sendFeedback(e) {
    const { id, feedback } = e.currentTarget.dataset;
    if (!id) return;

    try {
      await api.chatApi.sendFeedback(id, feedback);

      // 更新本地消息状态
      const messages = this.data.messages.map(m => {
        if (m.interactionId === id) {
          return { ...m, feedback: m.feedback === feedback ? null : feedback };
        }
        return m;
      });
      this.setData({ messages });

      const label = feedback === 'like' ? '感谢反馈！' : '会努力改进';
      wx.showToast({ title: label, icon: 'none' });
    } catch (err) {
      console.error('反馈失败:', err);
    }
  },

  /* ========== 工具 ========== */

  /** 复制文本 */
  copyText(e) {
    const text = e.currentTarget.dataset.text;
    if (!text) return;
    wx.setClipboardData({
      data: text,
      success: () => wx.showToast({ title: '已复制', icon: 'success' }),
    });
  },

  /* ========== 分享 ========== */
  onShareAppMessage() {
    return {
      title: '灵山AI数字人导游 - 智慧景区导览',
      path: '/pages/chat/chat',
    };
  },
});
