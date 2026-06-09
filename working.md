# 待办事项

## 情感分析模块

### P3 - 语音情感分析（多模态）
- 当前问题：只分析文本情绪，未利用语音语调信息
- 目标：接入语音情绪识别，实现多模态情感分析
- 涉及：FunASR 语音特征 + 情感分类

---

## 代码质量

### Q2 - 遗留调试代码清理
- 当前问题：前后端大量 `console.error`、`console.log`、`print()` 未清理
- 目标：前端移除或改用统一日志，后端改用 `logger.debug()`
- 涉及：`admin_ui/src/api/admin.js`、`chat.js`、`ChatWindow.vue`、`router/index.js`、`backend/apps/chat/views.py`、`backend/apps/users/views.py`、`middlewares.py`、`authentications.py`
- 注意：`chat/views.py` 和 `index.html` 不可动

---

## 长期重构（低优先级）

### R1 - 浅色/深色版代码重复
- 当前问题：6对文件 ~80%代码重复，改一处要改两处
- 目标：用 CSS 变量或主题 Provider 统一
- 涉及：`AdminLayout*.vue`、`DashboardView*.vue`、`KnowledgeManage*.vue`、`DigitalHumanManage*.vue`、`ReportView*.vue`

---

## 热力图模块 — 已知遗留问题（2026-06-07 审计）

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

> 注：#3, #7, #8 涉及 index.html，室友正在修改，暂不动
