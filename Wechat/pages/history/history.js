// ═══════════════════════════════════════════════════════
//  聊天记录 - 会话列表
// ═══════════════════════════════════════════════════════

const api = require('../../utils/api');
const util = require('../../utils/util');

Page({
  data: {
    sessions: [],
    isLoading: false,
  },

  onShow() {
    this.loadSessions();
  },

  async loadSessions() {
    this.setData({ isLoading: true });
    try {
      const res = await api.chatApi.getSessionList(20);
      const sessions = (res.sessions || []).map(s => ({
        ...s,
        timeText: util.formatTime(s.last_active, 'relative') || util.formatTime(s.start_time, 'date'),
      }));
      this.setData({ sessions });
    } catch (err) {
      console.error('加载会话列表失败:', err);
      if (err.code === 401) {
        wx.showToast({ title: '请先登录', icon: 'none' });
        setTimeout(() => wx.navigateBack(), 1000);
      }
    } finally {
      this.setData({ isLoading: false });
    }
  },

  goToDetail(e) {
    const id = e.currentTarget.dataset.id;
    wx.navigateTo({ url: `/pages/history-detail/history-detail?sessionId=${id}` });
  },

  goToChat() {
    wx.switchTab({ url: '/pages/chat/chat' });
  },
});
