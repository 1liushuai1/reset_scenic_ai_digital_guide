// ═══════════════════════════════════════════════════════
//  API 请求封装
//  统一管理后端接口调用
// ═══════════════════════════════════════════════════════

const auth = require('./auth');

/**
 * 获取 API 基础地址
 */
function getBaseUrl() {
  const app = getApp();
  return app ? app.globalData.apiBaseUrl : 'http://127.0.0.1:8000';
}

function getDigitalHumanUrl() {
  const app = getApp();
  return app ? app.globalData.digitalHumanUrl : 'http://127.0.0.1:5000';
}

/**
 * 发起请求（自动附加 JWT）
 */
function request(options) {
  const { url, method = 'GET', data = {}, header = {}, needAuth = true, baseUrl, timeout = 30000 } = options;

  const headers = { ...header };

  // 自动附加 JWT
  if (needAuth) {
    const token = auth.getToken();
    if (token) {
      headers['Authorization'] = `JWT ${token}`;
    }
  }

  return new Promise((resolve, reject) => {
    wx.request({
      url: (baseUrl || getBaseUrl()) + url,
      method,
      data,
      header: headers,
      timeout,
      success(res) {
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.data);
        } else if (res.statusCode === 401) {
          // Token 过期，清除登录状态
          auth.logout();
          reject({ code: 401, message: '登录已过期，请重新登录' });
        } else {
          const msg = (res.data && (res.data.error || res.data.detail || res.data.message)) || `请求失败 (${res.statusCode})`;
          reject({ code: res.statusCode, message: msg, data: res.data });
        }
      },
      fail(err) {
        reject({ code: -1, message: '网络请求失败，请检查网络连接', err });
      }
    });
  });
}

/**
 * GET 请求
 */
function get(url, params = {}, opts = {}) {
  // 将参数拼接到 URL
  if (Object.keys(params).length) {
    const query = Object.keys(params)
      .map(k => `${encodeURIComponent(k)}=${encodeURIComponent(params[k])}`)
      .join('&');
    url += (url.includes('?') ? '&' : '?') + query;
  }
  return request({ ...opts, url, method: 'GET' });
}

/**
 * POST 请求
 */
function post(url, data = {}, opts = {}) {
  return request({ ...opts, url, method: 'POST', data });
}

/**
 * PUT 请求
 */
function put(url, data = {}, opts = {}) {
  return request({ ...opts, url, method: 'PUT', data });
}

// ═══════════════════════════════════════════════
//  用户相关 API
// ═══════════════════════════════════════════════

const userApi = {
  /** 登录 */
  login(telephone, password) {
    return post('/api/users/login/', { telephone, password }, { needAuth: false });
  },

  /** 注册 */
  register(realname, telephone, password, password2) {
    return post('/api/users/register/', {
      realname,
      telephone,
      password,
      password2
    }, { needAuth: false });
  },

  /** 获取个人信息 */
  getProfile() {
    return get('/api/users/profile/');
  },

  /** 更新个人信息 */
  updateProfile(data) {
    return put('/api/users/profile/', data);
  },

  /** 修改密码 */
  resetPassword(oldPassword, newPassword) {
    return post('/api/users/resetpwd/', {
      old_password: oldPassword,
      pwd1: newPassword,
      pwd2: newPassword
    });
  },
};

// ═══════════════════════════════════════════════
//  聊天相关 API
// ═══════════════════════════════════════════════

const chatApi = {
  /** 创建新的聊天会话 */
  startSession() {
    return post('/api/chat/start/');
  },

  /**
   * 发送消息（流式响应）
   * 返回完整的 SSE 响应文本，由调用方解析
   */
  sendMessage(question, sessionId) {
    return post('/api/chat/stream/', { question, session_id: sessionId }, { timeout: 60000 });
  },

  /** 获取聊天历史 */
  getHistory(sessionId, limit = 30) {
    return get('/api/chat/history/', { session_id: sessionId, limit });
  },

  /** 获取会话列表 */
  getSessionList(limit = 20) {
    return get('/api/chat/sessions/', { limit });
  },

  /** 提交反馈 */
  sendFeedback(interactionId, feedback) {
    return post('/api/chat/feedback/', { interaction_id: interactionId, feedback });
  },
};

// ═══════════════════════════════════════════════
//  数字人服务 API（Flask :5000）
// ═══════════════════════════════════════════════

const digitalHumanApi = {
  /** 文本转语音 */
  textToSpeech(text, voiceId) {
    const baseUrl = getDigitalHumanUrl();
    return post('/api/tts', { text, voice_id: voiceId || 'zh-CN-XiaoxiaoNeural' }, { baseUrl, timeout: 30000 });
  },

  /** 获取 TTS 音频播放地址 */
  getTtsAudioUrl(filename) {
    return getDigitalHumanUrl() + '/audio/' + filename;
  },

  /** 语音识别（上传录音文件） */
  speechToText(filePath) {
    return new Promise((resolve, reject) => {
      const baseUrl = getDigitalHumanUrl();
      const token = auth.getToken();

      wx.uploadFile({
        url: baseUrl + '/api/speech-to-text',
        filePath,
        name: 'audio',
        header: token ? { 'Authorization': `JWT ${token}` } : {},
        success(res) {
          try {
            const data = JSON.parse(res.data);
            if (data.success) {
              resolve(data);
            } else {
              reject({ message: data.error || '语音识别失败' });
            }
          } catch {
            reject({ message: '解析语音识别结果失败' });
          }
        },
        fail(err) {
          reject({ message: '语音上传失败', err });
        }
      });
    });
  },
};

/**
 * 解析 SSE 响应文本，提取 token 流
 * SSE 格式: data: {"type": "text", "token": "X"}\n\n
 */
function parseSSEResponse(sseText) {
  if (!sseText) return { tokens: [], fullText: '', interactionId: null, error: null };

  const tokens = [];
  let interactionId = null;
  let error = null;

  const lines = sseText.split('\n');
  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed || !trimmed.startsWith('data:')) continue;

    const dataPart = trimmed.slice(5).trim();
    if (dataPart === '[DONE]') break;

    try {
      const parsed = JSON.parse(dataPart);
      if (parsed.type === 'text' && parsed.token) {
        tokens.push(parsed.token);
      } else if (parsed.type === 'meta' && parsed.interaction_id) {
        interactionId = parsed.interaction_id;
      } else if (parsed.error) {
        error = parsed.error;
      }
    } catch {
      // 跳过无法解析的行
      continue;
    }
  }

  return {
    tokens,
    fullText: tokens.join(''),
    interactionId,
    error
  };
}

module.exports = {
  request,
  get,
  post,
  put,
  parseSSEResponse,
  userApi,
  chatApi,
  digitalHumanApi,
};
