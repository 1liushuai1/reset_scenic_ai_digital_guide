# 工作日志

## 2026-06-06

### feat: LLM从DeepSeek迁移到阿里云Qwen-Plus (`bfbad07`)
- API 端点从 `api.deepseek.com` 切换到 `dashscope.aliyuncs.com/compatible-mode/v1`
- 模型从 `deepseek-chat` 改为 `qwen-plus-latest`
- 配置变量 `DEEPSEEK_API_KEY` → `DASHSCOPE_API_KEY`
- 涉及文件：`backend/rag_service.py`、`backend/settings.py`、`backend/init_knowledge_base.py`

### feat: TTS共存方案 Edge-TTS + Qwen3-TTS (`dee8233`)
- 新增 `digital_human/tts_provider.py`：抽象基类 + Edge-TTS/Qwen3-TTS 两个实现
- `DigitalHumanConfig` 模型新增 `tts_provider` 字段（edge_tts / qwen_tts）
- 管理后台 TTS 提供者选择器 + 音色试听 + 按需加载数字人预览
- Flask `/api/tts/config` 新接口，支持动态获取可用音色列表
- Qwen3-TTS 通过 DashScope SDK (`MultiModalConversation.call`) 调用
- 新增 `dashscope>=1.24.5` 依赖

### fix: 修复管理后台侧边栏导航卡死 (`39177e3`)
- 根因：`el-menu` 的 `router` 属性导致 Element Plus 内部同步调用 `router.push()`，与菜单 active 状态 DOM 更新冲突，触发 `parentNode` null 错误
- 修复：去掉 `router` 属性，改用 `@select` 手动导航
- 管理后台路由守卫移除已废弃的 `next()` 回调
- 涉及文件：`AdminLayout.vue`、`AdminLayout2.vue`、`router/index.js`

### fix: 数字人会话交互修复 (`de9aa7f`)
- 数字人会话 bug 修复
- 管理指令路由优化
- 管理后台侧边栏修复

### fix: 主聊天框管理类关键词无响应
- 根因：`isUserAdmin()` 检测 `user_info` cookie 中的 `is_superuser` 字段，非管理员输入"打开后台"等关键词时 `isAdminQuery()` 返回 false，静默回退到普通 AI 对话，用户感知为"无反应"
- 修复：在 `sendMessage()` 管理意图分流前新增非管理员拦截层，检测到管理类关键词但无权限时，明确提示"此功能需要管理员权限"
- 与 SMW 指令中心 `smwExecCommand` → `case 'admin'` 的权限提示保持一致
- 涉及文件：`digital_human/templates/index.html`

## 2026-06-05

### fix: 修复语音异常 (`d0038aa`)
- 修复了语音相关异常问题

## 历史记录

### fix: 刷新恢复旧会话、思考动画错位、新对话空白及小窗遮挡回复 (`0ac7c5b`)
- 修复刷新页面后恢复旧会话
- 思考动画错位修正
- 新对话空白问题修复
- 小窗遮挡回复问题修复

### feat: 指令中心与会话式卡片交互升级 (`0c9a4d3`)
- 新增指令中心：对话/指令双模式切换，聊天气泡式反馈，关键词匹配引擎
- RAG 优化：三级 max_tokens（路线/详细512，默认256），DETAIL_SYSTEM_PROMPT
- Live2D 动作扩展：happy/sad1/agree 注册，点击卡片播放 agree
- 会话恢复：history.back() 回退时复用已有 session，不再创建新会话
- 景区详情页新增"AI导游"按钮，支持浏览器回退
- 修复换背景/换音色失效、新会话被复用、无效 session 卡死等 bug

### 景区导览地图功能
- 荣誉数据区域替换为景区导览地图 iframe
- 地图功能优化

### 前端界面优化
- 登录、注册、景区介绍、个人中心界面优化
- 数字人前端界面优化

### 语音生命周期绑定Live2D动作 (`8e8f140`)
- thinking → introduction → introduction_end 动作链
- 支持多语言问候检测

### fix: 修复一次问答内多个问题全输出问题 (`d92aee7`)
- 限制问答输出范围，防止一次回答涵盖多个问题

---

## 情感分析模块（待完成）

| 任务 | 优先级 | 状态 |
|------|--------|------|
| 满意度指标改用真实 emotion_label 数据 | P1 | 待做 |
| 正负向关键词词库扩充 | P2 | 待做 |
| 语音情感分析（多模态） | P3 | 待做 |
