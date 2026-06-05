# 灵山AI数字人导游 - 微信小程序

基于「AI数字人智慧景区导览系统」的微信小程序端，提供语音对话、智能问答、景点导览等功能。

## 功能概览

| 功能 | 说明 |
|------|------|
| 🤖 AI智能对话 | 基于DeepSeek大模型的景区知识问答 |
| 🎤 语音输入 | 按住说话，自动识别为文字发送 |
| 🔊 语音播报 | AI回复自动转为语音播放 |
| 🏞️ 景点导览 | 12大热门景点详细介绍 |
| 🔥 景区热力图 | 实时人流热力分布，GPS定位自动上传，多层同心圆渲染 |
| 💬 聊天记录 | 历史对话查阅与管理 |
| 👤 用户系统 | 手机号注册登录 |

## 技术栈

- **框架**: 微信小程序原生开发
- **后端API**: Django REST Framework (端口8000)
- **数字人服务**: Flask (端口5000)
- **AI模型**: DeepSeek Chat + BGE Embedding
- **语音识别**: FunASR (seaco_paraformer)
- **语音合成**: Edge-TTS

## 快速开始

### 1. 启动后端服务

确保后端 Django 和 Flask 服务已启动：

```bash
# 启动 Django 后端
cd backend && python manage.py runserver 0.0.0.0:8000

# 启动 Flask 数字人服务
cd digital_human && python app.py
```

### 2. 配置 API 地址

编辑 `app.js` 中的 API 地址（如需局域网访问）：

```javascript
globalData: {
  apiBaseUrl: 'http://192.168.x.x:8000',   // 改为你的局域网IP
  digitalHumanUrl: 'http://192.168.x.x:5000',
}
```

> **注意**：微信小程序要求 API 地址必须是 `https` 域名或 localhost（仅开发工具）。正式发布前需将后端部署到 HTTPS 域名并配置到小程序后台。

### 3. 打开微信开发者工具

1. 下载安装 [微信开发者工具](https://developers.weixin.qq.com/miniprogram/dev/devtools/download.html)
2. 新建项目 → 导入项目
3. 选择 `Wechat/` 目录
4. 输入你的 AppID（测试可选"测试号"）
5. **设置 → 项目设置 → 勾选「不校验合法域名」**（开发阶段）

### 4. 生成 Tab 图标（可选）

如果在开发者工具中看到图标加载失败，运行：

```bash
cd Wechat && python generate_icons.py
```

> 建议后续替换 `images/` 下的占位图标为设计师设计的精美图标。

## 项目结构

```
Wechat/
├── app.js                     # 应用入口 & 全局数据
├── app.json                   # 应用配置（页面路由、TabBar）
├── app.wxss                   # 全局样式
├── project.config.json        # 微信开发者工具配置
├── sitemap.json               # 站点地图
├── utils/
│   ├── api.js                 # API 请求封装（JWT、SSE解析）
│   ├── auth.js                # 认证工具（Token管理）
│   ├── util.js                # 通用工具函数
│   ├── heatmap.js             # 热力图工具（颜色映射/4层同心圆/空间聚类）
│   ├── poi-manager.js         # POI管理器（景点坐标/最近匹配）
│   └── storage.js             # 本地存储（签到记录/配置持久化）
├── pages/
│   ├── index/                 # 首页 - 景区概览
│   ├── chat/                  # AI导游 - 核心聊天
│   ├── heatmap/               # 景区热力图（全屏地图/定位上传/控制面板）
│   ├── login/                 # 登录
│   ├── register/              # 注册
│   ├── profile/               # 我的 - 个人中心
│   ├── history/               # 聊天记录列表
│   ├── history-detail/        # 聊天记录详情
│   └── spots/                 # 景点导览
├── images/                    # 图标资源
├── generate_icons.py          # 图标生成脚本
└── README.md                  # 本文档
```

## API 接口对接

### Django 后端 (port 8000)

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/users/login/` | 手机号登录 |
| POST | `/api/users/register/` | 注册账号 |
| GET  | `/api/users/profile/` | 获取个人信息 |
| POST | `/api/chat/start/` | 创建聊天会话 |
| POST | `/api/chat/stream/` | SSE流式聊天 |
| GET  | `/api/chat/history/` | 聊天历史 |
| GET  | `/api/chat/sessions/` | 会话列表 |
| POST | `/api/chat/feedback/` | 点赞/踩反馈 |

### 热力图 API (port 8000)

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/heatmap/checkin/` | 上传定位坐标（无需登录） |
| GET  | `/api/heatmap/checkins/public/` | 获取全量签到数据（无需登录） |

### Flask 数字人服务 (port 5000)

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/tts` | 文字转语音 |
| POST | `/api/speech-to-text` | 语音识别 |

## 核心特性

### 聊天页 SSE 解析
后端使用 SSE (Server-Sent Events) 流式返回 AI 回答，小程序端通过统一的 POST 请求获取完整响应后在客户端解析 token 流，确保消息流畅展示。

### JWT 认证
- Authorization 头格式：`JWT <token>`
- 7天有效期
- 部分接口支持游客模式

### 语音交互流程
1. 按住录音按钮 → 微信原生录音 (16kHz mono)
2. 上传音频到 `/api/speech-to-text`
3. FunASR 识别返回文字
4. 文字自动填入聊天输入框并发送
5. AI 回复后可通过 TTS 播放语音

## 底部 Tab 栏

```
🏠首页    🤖AI导游    🔥热力图    👤我的
```

## 开发注意事项

1. **域名配置**：正式发布前需在小程序后台配置合法域名（request、uploadFile合法域名）
2. **录音权限**：小程序需要用户授权 `scope.record` 权限
3. **定位权限**：热力图功能需要用户授权 `scope.userLocation` 权限（`app.json` 已声明）
4. **API 地址**：开发阶段使用局域网IP，正式发布使用HTTPS域名
5. **图标优化**：`images/` 下的图标为程序生成的占位图标，建议替换为精美设计图
6. **AppID**：`project.config.json` 中的 `appid` 字段需要填写真实AppID
7. **热力图数据**：定位后自动上传到后端 `heatmap_checkin` 表；无真实数据时使用模拟数据兜底

## License

内部项目 &copy; 灵山胜境 AI数字人导游团队
