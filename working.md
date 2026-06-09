# 待办事项

## 功能增强

### P3 - 语音情感分析（多模态）
- 当前问题：只分析文本情绪，未利用语音语调信息
- 目标：接入语音情绪识别，实现多模态情感分析
- 涉及：FunASR 语音特征 + 情感分类
- 备注：比赛加分项，时间允许再搞

---

## 长期重构（低优先级）

### R1 - 浅色/深色版代码重复
- 当前问题：6对文件 ~80%代码重复，改一处要改两处
- 目标：用 CSS 变量或主题 Provider 统一
- 涉及：`AdminLayout*.vue`、`DashboardView*.vue`、`KnowledgeManage*.vue`、`DigitalHumanManage*.vue`、`ReportView*.vue`
- 备注：风险高收益低，比赛阶段不推荐动

---

## 已完成（2026-06-09）

| # | 事项 | 提交 |
|---|------|------|
| P1 | 满意度指标修正 | ef155d0 |
| P2 | 关键词词库扩充 | ef155d0 |
| D1 | Dashboard 数据硬编码 | ef155d0 |
| D2 | latency_ms 字段写入 | ef155d0 |
| D3 | 报表3D散点图用 Math.random() | c6778d2 |
| B1 | KnowledgeManage 标签映射错误 | 483a99a |
| — | 数字人预览常驻渲染 + 850px | c6778d2 |
| 热力图#1 | change_pct=100 误导 → None | 待提交 |
| 热力图#2 | 中间件 guest_allowed 冗余条目 | 待提交 |
| 热力图#3 | catch(e) 中 error.message（已修复） | 室友提交 |
| 热力图#6 | 强度值硬编码 0.6 → 常量 | 待提交 |
| 热力图#7 | API 硬编码 localhost:3000 → 动态 | 待提交 |
| 热力图#8 | SMW 指令中心未展示 crowd | 待提交 |
| Q2 | 调试代码清理（18处） + logger 工具 | 待提交 |
