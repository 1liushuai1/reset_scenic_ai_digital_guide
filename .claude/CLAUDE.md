# CLAUDE.md

## 项目概述

这是一个 **AI 数字人智慧景区导览系统**（Live2D + RAG + TTS + ASR），为无锡灵山胜境景区定制。用户通过语音与 Live2D 虚拟角色互动，系统基于 DeepSeek LLM + ChromaDB 向量知识库生成自然语言回答，并通过 Edge-TTS 合成语音回复。

## 系统架构

```
admin_ui (Vue 3 + Element Plus, :3000)
      │
      └──→ backend (Django 5.2, DRF, :8000) ──→ MySQL + Redis + ChromaDB
                │
                └──→ digital_human (Flask, :5000)
                          ├── Live2D Cubism 4 WebGL 渲染
                          ├── Edge-TTS 语音合成
                          ├── FunASR (seaco_paraformer + VAD + 标点恢复)
                          └── ffmpeg 音频处理
```

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端框架 | Django 5.2.4 + DRF 3.16.1 |
| 数字人服务 | Flask 3.1.3 |
| 前端 | Vue 3 + Vite + Element Plus + Pinia + ECharts |
| 数据库 | MySQL 8.0 |
| 缓存 | Redis 6.0 (DB 1, prefix `scenic_guide`) |
| 向量库 | ChromaDB (本地持久化, collection `scenic_knowledge`) |
| LLM | DeepSeek Chat API (`deepseek-chat`) |
| 嵌入模型 | BAAI/bge-small-zh (sentence-transformers, 本地离线, ~185MB) |
| 语音识别 | FunASR seaco_paraformer + FSMN VAD + CT-Transformer 标点恢复 |
| 语音合成 | Edge-TTS (Microsoft Edge TTS API, 免费) |
| 2D 动画 | Live2D Cubism 4 SDK + PixiJS |
| 鉴权 | JWT (HS256, 7天过期) + 自定义中间件 |

## 核心模块

### backend/apps/
- **chat/** — 聊天会话 & RAG 问答：`Session`(短UUID主键) + `Interaction`(问答记录+情绪标签+延迟)。VAD 热词提升景区术语识别。
- **users/** — 用户认证：`TUser`(手机号登录), JWT 生成/解析, `LoginCheckMiddleware` 白名单拦截
- **myadmin/** — 管理后台 API：`KnowledgeDocument` CRUD + ChromaDB 联动删除, `DigitalHumanConfig` 单例(id=1), 控制面板/报表/助手
- **rag_service.py** — RAG 核心管道：`【】` 标题优先分割 → BGE 嵌入 → ChromaDB 检索 top-8 → DeepSeek 生成 (temperature 0.4, 3次重试)
- **embedding_provider.py** — 可插拔嵌入接口：本地 `BAAI/bge-small-zh` + OpenAI 兼容预留。离线优先(`HF_HUB_OFFLINE=1`)
- **init_knowledge_base.py** — 知识库初始化脚本（从 `backend/docinfo/` 读取文档）

### digital_human/
- `app.py` — Flask 服务：Live2D 页面渲染, `/api/chat`(聊天+TTS), `/api/tts`(MD5缓存), `/api/speech-to-text`(WebM→16kHz WAV→FunASR)
- `templates/index.html` — Live2D 交互主页面
- `templates/preview.html` — 模型预览 iframe

### admin_ui/
- 路由: `/` 聊天窗口, `/login`, `/myadmin/`(标准主题), `/myadmin2/`(高级主题)
- 视图: Dashboard, KnowledgeManage, DigitalHumanManage, ReportView

### deploy_scripts/
- `start_all.py` — 三服务统一启动器，支持单服务模式，彩色日志输出

## 启动方式

```bash
# 1. 安装依赖
cd backend && python -m venv backend_venv && pip install -r requirements.txt
cd ../digital_human && python -m venv digital_human_venv && pip install -r requirements.txt
cd ../admin_ui && npm install

# 2. 配置 .env (DJANGO_SECRET_KEY, DB, DEEPSEEK_API_KEY, CORS)

# 3. 下载模型 & 工具
python download_models.py --all

# 4. 初始化知识库
cd backend && python manage.py migrate && python init_knowledge_base.py

# 5. 启动 Redis (Windows: .\redis\redis-server.exe)

# 6. 一键启动
python deploy_scripts/start_all.py
```

访问：数字人 `localhost:5000` | 后台 `localhost:3000` | API `localhost:8000`

## 重要约定

### 数据流
用户语音 → FunASR 转文字 → Redis 缓存查询 → ChromaDB 检索(冷启动前需预热嵌入模型) → DeepSeek 生成 → Edge-TTS 合成语音 → 返回给前端

### 鉴权
- JWT 格式: `Authorization: JWT <token>`，7天过期
- 白名单: `/api/users/login/`, `/api/users/register/`, `/api/chat/`, GET `/api/myadmin/digital_human/`
- 其余 `/api/*` 全部需要 JWT
- CSRF 中间件已禁用，使用 CORS + JWT 替代

### 编码规范
- 主键使用 shortuuid，不用自增 ID
- `DigitalHumanConfig` 强制单例 (id=1)
- RAGService / EmbeddingProvider 使用模块级单例
- 离线优先：`HF_HUB_OFFLINE=1`，嵌入模型必须预下载
- TTS 音频按 MD5(text + voice_id) 缓存
- Q&A 按问题文本 Redis 缓存 1 小时
- Django 原生 admin 已禁用，管理全部通过 Vue 前端
- 知识文档分块：`【】` 标题优先 > 空行段落 > 固定 800 字符(150 重叠)

### 工作流程
- **执行前必须进行代码审核**：在修改任何文件前，先阅读并理解现有代码，确认改动范围和影响面，向用户汇报审核结果后再执行修改
- 修改前向用户确认改动计划，获批准后再动手

### 文件路径
- 知识文档: `backend/media/knowledge/`
- ChromaDB 数据: `backend/chroma_data/`
- HuggingFace 模型: `backend/huggingface/`
- TTS 音频缓存: `digital_human/audio/`
- Live2D 模型: `digital_human/static/models/`
- 日志: `logs/`

### Git 提交规范
- **提交前必须再次确认**：任何时候提到 git 提交（commit、push），在操作前必须向用户确认是否要执行。用户说"可以"才执行，不误操作。
- **分支工作流**：
  1. 本地提交始终在 `liushuai` 分支进行，**不在 master 直接提交**
  2. 推送流程：`git checkout master` → `git pull origin master`（拉最新）→ `git merge liushuai`（合并）→ `git push origin master`（推送）→ `git checkout liushuai`（切回开发分支）
  3. merge 有冲突时，用 `--theirs` 保留 liushuai 版本，或手动合并后提交

### 问答方式
- 在回答问题前，向我进行确认，杜绝擅自进行修改

## 比赛信息

本项目为 **AI数字人智慧景区导览赛题** 参赛作品。

### 赛题简介
国家大力推进文旅产业数字化转型，智慧景区建设已成为行业趋势。传统景区导览面临讲解资源不足、信息更新滞后、缺乏情感连接、管理存在盲区等痛点。本赛题旨在利用AI数字人技术，构建7×24小时在线的智能导游系统。

### 实现目标
开发具备多模态交互能力（语音、文本、表情）的AI数字人导游软件，提供实时智能问答、个性化路线讲解、情感互动，并为景区管理方提供游客反馈分析。

### 涉及技术
数字人建模与驱动、语音识别与合成、自然语言处理、大模型技术、多模态情感分析。

### 业务场景
- **痛点**：导游资源稀缺（旺季供不应求）、信息单向传递（录音导览无法互动）、缺乏情感连接、管理盲区（难以量化评估服务质量）
- **目标**：游客通过手机App或景区终端与数字人交互获得个性化服务；管理方通过数据看板科学决策

### 功能需求

**游客交互侧：**
1. 多模态交互：语音输入 + 文本输入，数字人以语音、表情、口型同步方式回答
2. 智能问答与讲解：准确回答景区历史、文化、景点特色等常见问题
3. 个性化推荐：根据游客兴趣推荐不同的游览路线和讲解重点

**管理后台侧：**
1. 知识库管理：上传、更新、维护景区讲解词、文史资料、FAQ等知识文档
2. 数字人形象管理：配置外观、服装、声音等
3. 游客感受度报告：分析交互记录，生成关注点分析、情感趋势报告及服务建议
4. 数据大屏概览：展示当日/本周服务人次、热门问答、满意度趋势等核心运营数据

### 非功能性需求
- 至少使用1个多模态大模型作为核心AI能力支撑
- 构建本地景区知识库，确保事实性问答准确率 ≥ 90%
- 口型同步、语音合成、表情配合自然
- 语音问答延迟 < 5秒，系统不应崩溃或长时间无响应
- （可选）GPS信号或难以定位场景的解决方案

### 技术条件
- 硬件、开发环境、语言均不限制
- 推荐开源或国产技术（如ParaTTS、Whisper、开源2D数字人SDK）
- 基于示范景区公开资料包进行开发与测试

### 评分标准
| 评分项 | 分值 | 说明 |
|--------|------|------|
| 功能完整度 | 40分 | 多模态交互、智能问答、管理后台等功能实现完整与稳定度 |
| 技术与创新性 | 30分 | 数字人技术集成度与表现力(15分) + 大模型与知识库应用的准确性与合理性(15分) |
| 行业实用与体验性 | 20分 | 对景区导览痛点的解决程度、数字人交互的自然度与用户体验 |
| 文档质量 | 10分 | 设计文档、演示视频思路清晰，充分展示作品亮点 |

### 提交要求
1. 产品源代码或可执行文件
2. 产品部署和使用手册
3. 产品总体设计文档
4. 产品方案介绍PPT（需求场景分析、整体方案设计、核心技术与模型、创新要点、产品展示、测试数据、团队介绍等）
5. 产品演示视频（.avi/.mp4/.wmv，不超过7分钟）


