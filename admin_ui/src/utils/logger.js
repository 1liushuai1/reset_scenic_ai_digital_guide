/**
 * 统一日志工具
 * - 开发环境 (import.meta.env.DEV) 下输出到 console
 * - 生产环境默认静默，可通过 localStorage 开启：
 *   localStorage.setItem('debug', 'admin,chat,router')  // 按模块开启
 *   localStorage.setItem('debug', '*')                    // 全部开启
 */

const isDev = import.meta.env.DEV

function enabled(tag) {
  if (isDev) return true
  try {
    const flag = localStorage.getItem('debug')
    if (!flag) return false
    if (flag === '*') return true
    return flag.split(',').map(s => s.trim()).includes(tag)
  } catch {
    return false
  }
}

function createLogger(tag) {
  function log(level, ...args) {
    if (enabled(tag)) {
      const prefix = `[${tag}]`
      console[level](prefix, ...args)
    }
  }

  return {
    debug: (...args) => log('debug', ...args),
    info: (...args) => log('info', ...args),
    warn: (...args) => log('warn', ...args),
    error: (...args) => log('error', ...args),
  }
}

export default createLogger
