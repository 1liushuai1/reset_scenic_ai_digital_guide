// ═══════════════════════════════════════════════════════
//  AI数字人导游 - 灵山胜境智能导览小程序
//  应用入口
// ═══════════════════════════════════════════════════════

const auth = require('./utils/auth');
const api = require('./utils/api');

App({
  onLaunch() {
    // 检查登录状态
    this.checkLoginStatus();

    // 获取系统信息（使用新版 API）
    const windowInfo = wx.getWindowInfo();
    const deviceInfo = wx.getDeviceInfo();
    this.globalData.statusBarHeight = windowInfo.statusBarHeight;
    this.globalData.windowWidth = windowInfo.windowWidth;
    this.globalData.windowHeight = windowInfo.windowHeight;
    this.globalData.navBarHeight = deviceInfo.platform === 'ios' ? 44 : 48;
    this.globalData.totalNavHeight = windowInfo.statusBarHeight + this.globalData.navBarHeight;
  },

  onShow() {
    // 每次进入前台刷新登录状态
    this.checkLoginStatus();
  },

  // 检查登录状态
  checkLoginStatus() {
    const token = auth.getToken();
    const userInfo = auth.getUserInfo();
    this.globalData.isLoggedIn = !!token;
    this.globalData.userInfo = userInfo;
  },

  // 全局数据
  globalData: {
    isLoggedIn: false,
    userInfo: null,
    statusBarHeight: 0,
    windowWidth: 375,
    windowHeight: 667,
    navBarHeight: 44,
    totalNavHeight: 88,
    // ★ 真机测试：改为你电脑的局域网 IP（手机和电脑连同一个 WiFi）
    //     在电脑命令行运行 ipconfig，找到无线局域网适配器的 IPv4 地址
    //     例如：http://192.168.1.100:8000
    // ★ 模拟器测试：用 http://127.0.0.1:8000
    apiBaseUrl: 'http://10.165.234.246:8000',
    digitalHumanUrl: 'http://10.165.234.246:5000',
    // 当前聊天会话ID
    currentSessionId: null,
  }
});
