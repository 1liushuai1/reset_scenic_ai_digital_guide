// ═══════════════════════════════════════════════════════
//  通用工具函数
// ═══════════════════════════════════════════════════════

/**
 * 格式化时间
 * @param {string|Date} dateStr - ISO 日期字符串或 Date 对象
 * @param {string} format - 格式化模式: 'datetime' | 'date' | 'time' | 'relative'
 */
function formatTime(dateStr, format = 'datetime') {
  if (!dateStr) return '';
  const date = new Date(dateStr);
  if (isNaN(date.getTime())) return '';

  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  const hour = String(date.getHours()).padStart(2, '0');
  const minute = String(date.getMinutes()).padStart(2, '0');

  switch (format) {
    case 'date':
      return `${year}-${month}-${day}`;
    case 'time':
      return `${hour}:${minute}`;
    case 'relative':
      return getRelativeTime(date);
    case 'datetime':
    default:
      return `${year}-${month}-${day} ${hour}:${minute}`;
  }
}

/**
 * 获取相对时间描述
 */
function getRelativeTime(date) {
  const now = new Date();
  const diff = now - date;
  const seconds = Math.floor(diff / 1000);
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(minutes / 60);
  const days = Math.floor(hours / 24);

  if (seconds < 60) return '刚刚';
  if (minutes < 60) return `${minutes}分钟前`;
  if (hours < 24) return `${hours}小时前`;
  if (days < 7) return `${days}天前`;
  return formatTime(date, 'date');
}

/**
 * 截断文本
 */
function truncateText(text, maxLen = 50) {
  if (!text) return '';
  return text.length > maxLen ? text.slice(0, maxLen) + '...' : text;
}

/**
 * 防抖
 */
function debounce(fn, delay = 300) {
  let timer = null;
  return function (...args) {
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => fn.apply(this, args), delay);
  };
}

/**
 * 节流
 */
function throttle(fn, interval = 300) {
  let lastTime = 0;
  return function (...args) {
    const now = Date.now();
    if (now - lastTime >= interval) {
      lastTime = now;
      fn.apply(this, args);
    }
  };
}

/**
 * 简单 Markdown 转纯文本
 * 移除常用 Markdown 标记
 */
function markdownToText(md) {
  if (!md) return '';
  return md
    .replace(/\*{1,2}(.*?)\*{1,2}/g, '$1')
    .replace(/`(.*?)`/g, '$1')
    .replace(/\[(.*?)\]\(.*?\)/g, '$1')
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/^[\*\-\+]\s+/gm, '')
    .replace(/^\d+\.\s+/gm, '')
    .replace(/-{3,}/g, '')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}

/**
 * 生成唯一 ID（简单版本，用于消息 key）
 */
function generateId() {
  return 'm_' + Date.now().toString(36) + '_' + Math.random().toString(36).slice(2, 8);
}

/**
 * 手机号验证
 */
function isValidPhone(phone) {
  return /^1[3-9]\d{9}$/.test(phone);
}

/**
 * 密码验证（6-20位，含字母和数字）
 */
function isValidPassword(pwd) {
  return pwd && pwd.length >= 6 && pwd.length <= 20;
}

module.exports = {
  formatTime,
  truncateText,
  debounce,
  throttle,
  markdownToText,
  generateId,
  isValidPhone,
  isValidPassword,
};
