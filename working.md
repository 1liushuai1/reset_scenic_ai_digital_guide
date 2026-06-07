# 待办事项

## 情感分析模块

### P1 - 满意度指标修正
- 当前问题：Dashboard 满意度"92%"是写死的字符串，未用真实数据
- 目标：用 `emotion_label` 真实数据计算满意度
- 涉及：`backend/apps/myadmin/views.py` ReportView、`DashboardView.vue`

### P2 - 关键词词库扩充
- 当前问题：`label_emotion()` 正负向词库各仅11个词，覆盖不全面
- 目标：扩展词库，提升关键词匹配的准确率
- 涉及：`backend/apps/chat/views.py` POSITIVE_WORDS / NEGATIVE_WORDS

### P3 - 语音情感分析（多模态）
- 当前问题：只分析文本情绪，未利用语音语调信息
- 目标：接入语音情绪识别，实现多模态情感分析
- 涉及：FunASR 语音特征 + 情感分类

---

## 数据真实性问题

### D1 - Dashboard 数据硬编码
- 当前问题：满意度"92%"、可用率"99.8%"、会话时长"5分30秒"、小时分布、延迟分布全是假数据
- 目标：从后端接口获取真实统计数据
- 涉及：`DashboardView.vue`、`DashboardView2.vue`

### D2 - latency_ms 字段从未写入
- 当前问题：Interaction 模型有 `latency_ms` 字段，但创建记录时不赋值，延迟趋势永远为空
- 目标：在创建 Interaction 时计算并写入实际响应延迟
- 涉及：`backend/apps/chat/views.py`

### D3 - 报表3D散点图用 Math.random()
- 当前问题：热点话题3D散点图 X/Y/Z 坐标用随机数，可视化无实际意义
- 目标：改用有意义的数据维度（词频、情感分数、话题类别等）
- 涉及：`ReportView.vue`、`ReportView2.vue`

---

## Bug 修复

### B1 - KnowledgeManage 浅色版标签映射错误
- 当前问题：`getCategoryTagType` 用旧标签值（技术/产品/市场/运营）匹配新枚举（scenic_intro/history_culture/...），永远返回 default
- 目标：对齐 KnowledgeManage2.vue 的正确映射逻辑
- 涉及：`KnowledgeManage.vue`

---

## 代码质量

### Q1 - Cookie 工具函数重复4处
- 当前问题：`getCookie`/`deleteCookie` 在 `request.js`、`admin.js`、`router/index.js`、`Login.vue` 各写一遍
- 目标：抽取到 `src/utils/cookie.js` 统一引用
- 涉及：admin_ui 多个文件

### Q2 - 遗留调试代码清理
- 当前问题：前后端大量 `console.error`、`console.log`、`print()` 未清理
- 目标：前端移除或改用统一日志，后端改用 `logger.debug()`
- 涉及：`admin_ui/src/api/admin.js`、`chat.js`、`ChatWindow.vue`、`router/index.js`、`backend/apps/chat/views.py`、`backend/apps/users/views.py`、`middlewares.py`、`authentications.py`

### Q3 - 测试文件散落根目录
- 当前问题：`testa.py`(35KB)、`dump.rdb`(Redis快照)、`test_tts_output.mp3` 在项目根目录
- 目标：移入对应目录或删除
- 涉及：项目根目录

---

## 长期重构（低优先级）

### R1 - 浅色/炫酷版代码重复
- 当前问题：6对文件 ~80%代码重复，改一处要改两处
- 目标：用 CSS 变量或主题 Provider 统一
- 涉及：`AdminLayout*.vue`、`DashboardView*.vue`、`KnowledgeManage*.vue`、`DigitalHumanManage*.vue`、`ReportView*.vue`

---

## 热力图模块 — 已知遗留问题（2026-06-07 审计）

以下问题在审计中发现但暂不修复，优先级低，不影响核心功能：

| # | 优先级 | 问题 | 位置 |
|---|--------|------|------|
| 1 | 中 | `change_pct=100` 误导：上一小时无签到时显示+100% | `heatmap/views.py` |
| 2 | 中 | 中间件 `guest_allowed` 冗余条目 `/api/chat/` | `users/middlewares.py` |
| 3 | 中 | `catch (e)` 中 `error.message` 无效变量 | `index.html` |
| 4 | 低 | `USE_TZ=False` 与 `timezone.now()` 不一致 | `settings.py` |
| 5 | 低 | CSRF 中间件已禁用 | `settings.py` |
| 6 | 低 | 热力图强度值硬编码为 0.6 | `HeatmapView.vue` |
| 7 | 低 | 热力图 API 硬编码 `localhost:3000` | `index.html` |
| 8 | 低 | SMW 指令中心列表未展示 crowd 指令 | `index.html` |
