// ═══════════════════════════════════════════════════════
//  聊天详情
// ═══════════════════════════════════════════════════════

const api = require('../../utils/api');
const util = require('../../utils/util');

Page({
  data: {
    sessionId: '',
    messages: [],
  },

  onLoad(options) {
    const { sessionId } = options;
    if (sessionId) {
      this.setData({ sessionId });
      this.loadHistory(sessionId);
    }
  },

  async loadHistory(sessionId) {
    wx.showLoading({ title: '加载中...' });
    try {
      const res = await api.chatApi.getHistory(sessionId, 50);
      const interactions = res.interactions || [];

      const messages = [];
      interactions.forEach(item => {
        messages.push({
          id: util.generateId(),
          role: 'user',
          content: item.question,
          timeText: util.formatTime(item.created_at, 'datetime'),
        });
        messages.push({
          id: util.generateId(),
          role: 'assistant',
          content: item.answer,
          timeText: util.formatTime(item.created_at, 'datetime'),
        });
      });

      this.setData({ messages });
    } catch (err) {
      console.error('加载历史失败:', err);
      wx.showToast({ title: '加载失败', icon: 'none' });
    } finally {
      wx.hideLoading();
    }
  },
});
