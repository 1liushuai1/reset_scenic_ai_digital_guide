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

### 文件路径
- 知识文档: `backend/media/knowledge/`
- ChromaDB 数据: `backend/chroma_data/`
- HuggingFace 模型: `backend/huggingface/`
- TTS 音频缓存: `digital_human/audio/`
- Live2D 模型: `digital_human/static/models/`
- 日志: `logs/`

### Git 提交规范
- **提交前必须再次确认**：任何时候提到 git 提交（commit、push），在操作前必须向用户确认是否要执行。用户说"可以"才执行，不误操作。

### 问答方式
- 在回答问题前，向我进行确认，杜绝擅自进行修改