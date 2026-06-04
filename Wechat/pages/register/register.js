// ═══════════════════════════════════════════════════════
//  注册页面
// ═══════════════════════════════════════════════════════

const api = require('../../utils/api');
const auth = require('../../utils/auth');
const util = require('../../utils/util');

Page({
  data: {
    realname: '',
    telephone: '',
    password: '',
    password2: '',
    showPassword: false,
    isLoading: false,
    canSubmit: false,
    passwordsMatch: false,
  },

  onFieldInput(e) {
    const { field } = e.currentTarget.dataset;
    const value = e.detail.value;
    const update = { [field]: value };
    this.setData(update);
    this.validate();
  },

  validate() {
    const { realname, telephone, password, password2 } = this.data;
    const passwordsMatch = password && password2 && password === password2;
    const canSubmit = realname.trim().length > 0 &&
      util.isValidPhone(telephone) &&
      password.length >= 6 &&
      passwordsMatch;

    this.setData({ passwordsMatch, canSubmit });
  },

  togglePassword() {
    this.setData({ showPassword: !this.data.showPassword });
  },

  async handleRegister() {
    if (!this.data.canSubmit || this.data.isLoading) return;

    this.setData({ isLoading: true });

    try {
      const res = await api.userApi.register(
        this.data.realname.trim(),
        this.data.telephone,
        this.data.password,
        this.data.password2
      );

      // 注册成功自动登录
      if (res.token) {
        auth.setToken(res.token);
      }
      if (res.user) {
        auth.setUserInfo(res.user);
      }

      wx.showToast({ title: '注册成功', icon: 'success' });

      setTimeout(() => {
        wx.switchTab({ url: '/pages/index/index' });
      }, 800);

    } catch (err) {
      console.error('注册失败:', err);
      wx.showToast({
        title: err.message || '注册失败，请重试',
        icon: 'none',
        duration: 2500,
      });
    } finally {
      this.setData({ isLoading: false });
    }
  },

  goToLogin() {
    wx.navigateBack();
  },
});
