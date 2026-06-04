// ═══════════════════════════════════════════════════════
//  我的 - 个人中心
// ═══════════════════════════════════════════════════════

const app = getApp();
const auth = require('../../utils/auth');

Page({
  data: {
    statusBarHeight: 0,
    isLoggedIn: false,
    userPhone: '',
    userInitial: '灵',
    cacheSize: '0KB',
  },

  onLoad() {
    this.setData({
      statusBarHeight: app.globalData.statusBarHeight || 20,
    });
    this.updateCacheSize();
  },

  onShow() {
    app.checkLoginStatus();
    const loggedIn = app.globalData.isLoggedIn;
    const userInfo = auth.getUserInfo();

    let userPhone = '';
    let userInitial = '灵';
    if (userInfo && userInfo.telephone) {
      userPhone = userInfo.telephone.replace(/(\d{3})\d{4}(\d{4})/, '$1****$2');
      userInitial = userInfo.telephone.slice(-1) || '灵';
    }

    this.setData({
      isLoggedIn: loggedIn,
      userPhone,
      userInitial,
    });
  },

  goToLogin() {
    wx.navigateTo({ url: '/pages/login/login' });
  },

  goToHistory() {
    if (!this.data.isLoggedIn) {
      wx.navigateTo({ url: '/pages/login/login' });
      return;
    }
    wx.navigateTo({ url: '/pages/history/history' });
  },

  goToSpots() {
    wx.navigateTo({ url: '/pages/spots/spots' });
  },

  goToAbout() {
    wx.showModal({
      title: '关于灵山AI导游',
      content: '灵山AI导游是一款基于AI技术的智慧景区导览小程序。\n\n搭载DeepSeek大语言模型，结合语音识别与语音合成技术，为您提供智能问答、景点讲解、路线推荐等全方位导览服务。\n\n📍 无锡灵山胜境旅游景区',
      showCancel: false,
      confirmText: '我知道了',
    });
  },

  shareApp() {
    // 触发页面分享
  },

  clearCache() {
    wx.showModal({
      title: '清除缓存',
      content: '将清除本地聊天记录和缓存数据',
      success: (res) => {
        if (res.confirm) {
          // 清除音频缓存相关存储
          try {
            wx.clearStorageSync();
            auth.logout();
          } catch (e) {
            // 忽略
          }
          this.setData({ isLoggedIn: false, cacheSize: '0KB' });
          app.checkLoginStatus();
          wx.showToast({ title: '缓存已清除', icon: 'success' });
        }
      }
    });
  },

  updateCacheSize() {
    try {
      const info = wx.getStorageInfoSync();
      const sizeKB = info.currentSize;
      this.setData({
        cacheSize: sizeKB > 1024 ? `${(sizeKB / 1024).toFixed(1)}MB` : `${sizeKB}KB`,
      });
    } catch (e) {
      // 忽略
    }
  },

  handleLogout() {
    wx.showModal({
      title: '退出登录',
      content: '确定要退出登录吗？',
      confirmColor: '#e74c3c',
      success: (res) => {
        if (res.confirm) {
          auth.logout();
          app.checkLoginStatus();
          this.setData({
            isLoggedIn: false,
            userPhone: '',
            userInitial: '灵',
          });
          wx.showToast({ title: '已退出登录', icon: 'success' });
        }
      }
    });
  },

  onShareAppMessage() {
    return {
      title: '灵山AI数字人导游 - 智慧景区导览',
      path: '/pages/index/index',
    };
  },
});
