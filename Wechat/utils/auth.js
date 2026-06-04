// ═══════════════════════════════════════════════════════
//  认证工具 - JWT Token 管理
// ═══════════════════════════════════════════════════════

const STORAGE_KEY_TOKEN = 'auth_token';
const STORAGE_KEY_USER = 'user_info';
const STORAGE_KEY_SESSION = 'chat_session_id';

/**
 * 保存 JWT Token
 */
function setToken(token) {
  if (!token) return;
  wx.setStorageSync(STORAGE_KEY_TOKEN, token);
  const app = getApp();
  if (app) app.globalData.isLoggedIn = true;
}

/**
 * 获取 JWT Token
 */
function getToken() {
  return wx.getStorageSync(STORAGE_KEY_TOKEN) || '';
}

/**
 * 移除 JWT Token（退出登录）
 */
function removeToken() {
  wx.removeStorageSync(STORAGE_KEY_TOKEN);
  const app = getApp();
  if (app) {
    app.globalData.isLoggedIn = false;
    app.globalData.userInfo = null;
  }
}

/**
 * 保存用户信息
 */
function setUserInfo(user) {
  if (!user) return;
  wx.setStorageSync(STORAGE_KEY_USER, JSON.stringify(user));
  const app = getApp();
  if (app) app.globalData.userInfo = user;
}

/**
 * 获取用户信息
 */
function getUserInfo() {
  try {
    const raw = wx.getStorageSync(STORAGE_KEY_USER);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

/**
 * 保存当前聊天会话ID
 */
function setSessionId(sessionId) {
  wx.setStorageSync(STORAGE_KEY_SESSION, sessionId);
  const app = getApp();
  if (app) app.globalData.currentSessionId = sessionId;
}

/**
 * 获取当前聊天会话ID
 */
function getSessionId() {
  return wx.getStorageSync(STORAGE_KEY_SESSION) || '';
}

/**
 * 清除会话ID
 */
function clearSessionId() {
  wx.removeStorageSync(STORAGE_KEY_SESSION);
  const app = getApp();
  if (app) app.globalData.currentSessionId = null;
}

/**
 * 检查是否已登录
 */
function isLoggedIn() {
  return !!getToken();
}

/**
 * 退出登录 - 清除所有认证数据
 */
function logout() {
  removeToken();
  clearSessionId();
  wx.removeStorageSync(STORAGE_KEY_USER);
}

module.exports = {
  setToken,
  getToken,
  removeToken,
  setUserInfo,
  getUserInfo,
  setSessionId,
  getSessionId,
  clearSessionId,
  isLoggedIn,
  logout,
};
