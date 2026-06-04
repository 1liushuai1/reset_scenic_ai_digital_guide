// ═══════════════════════════════════════════════════════
//  登录页面
// ═══════════════════════════════════════════════════════

const api = require('../../utils/api');
const auth = require('../../utils/auth');
const util = require('../../utils/util');

Page({
  data: {
    telephone: '',
    password: '',
    showPassword: false,
    isLoading: false,
    canSubmit: false,
  },

  onPhoneInput(e) {
    const telephone = e.detail.value;
    this.setData({ telephone });
    this.checkCanSubmit();
  },

  onPasswordInput(e) {
    const password = e.detail.value;
    this.setData({ password });
    this.checkCanSubmit();
  },

  checkCanSubmit() {
    const { telephone, password } = this.data;
    this.setData({
      canSubmit: util.isValidPhone(telephone) && password.length >= 6,
    });
  },

  togglePassword() {
    this.setData({ showPassword: !this.data.showPassword });
  },

  async handleLogin() {
    if (!this.data.canSubmit || this.data.isLoading) return;

    this.setData({ isLoading: true });

    try {
      const res = await api.userApi.login(this.data.telephone, this.data.password);

      // 保存 token 和用户信息
      if (res.token) {
        auth.setToken(res.token);
      }
      if (res.user) {
        auth.setUserInfo(res.user);
      }

      wx.showToast({ title: '登录成功', icon: 'success' });

      // 延迟跳转，让用户看到提示
      setTimeout(() => {
        wx.switchTab({ url: '/pages/index/index' });
      }, 800);

    } catch (err) {
      console.error('登录失败:', err);
      wx.showToast({
        title: err.message || '登录失败，请重试',
        icon: 'none',
        duration: 2500,
      });
    } finally {
      this.setData({ isLoading: false });
    }
  },

  goToRegister() {
    wx.navigateTo({ url: '/pages/register/register' });
  },

  goAsGuest() {
    // 清除可能的登录状态
    auth.logout();
    wx.switchTab({ url: '/pages/chat/chat' });
  },
});
