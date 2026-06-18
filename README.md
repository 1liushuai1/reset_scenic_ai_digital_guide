# 灵犀智旅 — 大模型驱动的景区智慧导览系统

基于 Live2D 的智能景区导览系统，支持语音问答、知识库检索、后台管理。为无锡灵山胜境景区定制。

> 详细设计文档见 [DESIGN_DOC.md](./DESIGN_DOC.md)

## 系统架构

```
admin_ui (Vue 3 :3000) ──→ backend (Django :8000) ──→ MySQL + Redis + ChromaDB
                                   │
digital_human (Flask :5000) ───────┘
    │
    ├── Live2D 渲染（PIXI.js + Cubism 4 SDK）
    ├── Edge-TTS 语音合成（微软免费云 TTS，默认）+ Qwen-TTS（阿里云百炼，可选）
    ├── FunASR 语音识别（Paraformer + VAD + 标点恢复）
    ├── emotion2vec 语音情感识别（阿里达摩院，~1.9GB）
    └── ffmpeg 音频处理

小程序 (WeChat Mini Program) ──→ backend (Django :8000)
    │
    ├── AI 语音对话
    ├── 景区热力图（定位上传 + 实时渲染）
    └── 景点导览
```

## 核心功能

| 功能 | 说明 |
|------|------|
| **多模态交互** | 文字输入 + 语音输入（FunASR），文字输出 + 语音输出（Edge-TTS / Qwen-TTS，14 款精选音色） |
| **多模态情感分析** | 语音情感（emotion2vec）+ 文本情感（LLM）→ 双通道融合 → Live2D 表情实时驱动 |
| **RAG 增强问答** | ChromaDB 向量检索 + BM25 关键词检索 → RRF 融合 → DeepSeek 流式生成 |
| **Live2D 数字人** | 3 款精选 Live2D 角色（March7th / Haru / Natori），支持拖拽、动作触发、口型同步、情感表情实时驱动 |
| **多会话管理** | 会话永不过期，侧边栏历史查看与切换，消息点赞/踩反馈 |
| **管理后台** | Vue 3 双主题，知识库文档上传与管理、数字人配置、数据仪表盘、分析报表、Excel 导出 |
| **三级鉴权** | JWT（HS256）白名单/游客/强制三级，Flask 与 Django 共用密钥 |

## 环境要求

| 依赖 | 说明 |
|------|------|
| Python 3.12+ | 后端 (Django) + 数字人 (Flask) |
| Node.js 20+ | 管理后台 (Vue 3) |
| MySQL 8.0+ | 数据持久化 |
| Redis 6.0+ | 缓存服务 |
| ffmpeg | 音频格式转换（脚本可一键下载） |

## 快速开始

### 1. 克隆项目

```bash
git clone <repo-url>
cd reset_scenic_ai_digital_guide
```

### 2. 配置环境变量

在项目根目录创建 `.env` 文件（可从 `.env.example` 复制后修改）。

首先需要生成一个 Django 密钥（纯 Python，无需安装任何依赖）：

```bash
python -c "import secrets; print('django-insecure-' + secrets.token_urlsafe(50))"
```

> 也可以在步骤 3 创建虚拟环境后，用 Django 内置工具生成：
> ```bash
> cd backend && backend_venv\Scripts\activate
> python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
> ```

将生成的密钥填入 `.env`：

```env
# Django 配置
DJANGO_SECRET_KEY=<将上面生成的密钥粘贴到这里>
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

# 数据库
DB_ENGINE=django.db.backends.mysql
DB_NAME=scenic_ai_guide
DB_USER=root
DB_PASSWORD=你的数据库密码
DB_HOST=127.0.0.1
DB_PORT=3306

# Redis
REDIS_URL=redis://127.0.0.1:6379/1

# AI 大模型 API（DeepSeek，用于 RAG 知识库问答）
# DEEPSEEK_API_KEY 未设置时自动复用 DASHSCOPE_API_KEY
DEEPSEEK_API_KEY=sk-你的DeepSeek密钥
LLM_API_BASE=https://api.deepseek.com/v1
LLM_MODEL=deepseek-v4-flash

# AI 大模型 API（阿里云百炼 DashScope，用于 TTS 语音合成）
DASHSCOPE_API_KEY=sk-你的阿里云API_Key

# TTS 提供者: edge_tts (微软免费，默认) | qwen_tts (阿里云百炼)
TTS_PROVIDER=edge_tts

# HuggingFace 镜像（国内加速）
HF_ENDPOINT=https://hf-mirror.com
HF_HOME=./huggingface
HF_HUB_OFFLINE=1

# 跨域
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:5000,http://127.0.0.1:3000,http://127.0.0.1:5000
```

> `.env` 已被 `.gitignore` 忽略，不会提交到仓库。
>
> ⚠️ **`DEEPSEEK_API_KEY` 必须填写**（RAG 知识库问答依赖 DeepSeek），未设置时自动复用 `DASHSCOPE_API_KEY`。`DASHSCOPE_API_KEY` 同时用于 TTS 语音合成。
>
> ⚠️ **`DJANGO_SECRET_KEY` 必须设置**，否则 Django 启动时会报错退出。生产环境请使用随机强密钥，切勿使用示例值。

### 3. 创建 Python 虚拟环境

**Windows：**

```powershell
# 后端
cd backend
py -3.12 -m venv backend_venv
backend_venv\Scripts\activate
pip install -r requirements.txt
cd ..

# 数字人
cd digital_human
py -3.12 -m venv digital_human_venv
digital_human_venv\Scripts\activate
pip install -r requirements.txt
cd ..
```

**Linux：**

```bash
cd backend
python3.12 -m venv backend_venv
source backend_venv/bin/activate
pip install -r requirements.txt
cd ..

cd digital_human
python3.12 -m venv digital_human_venv
source digital_human_venv/bin/activate
pip install -r requirements.txt
cd ..
```

### 4. 安装前端依赖

```bash
cd admin_ui
npm install
cd ..
```

### 5. 初始化数据库

确保 MySQL 服务已启动，然后创建数据库：

```sql
CREATE DATABASE scenic_ai_guide CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

执行迁移：

**Windows：**

```powershell
cd backend
backend_venv\Scripts\activate
python manage.py migrate
cd ..
```

**Linux：**

```bash
cd backend
source backend_venv/bin/activate
python manage.py migrate
cd ..
```

### 6. 一键下载模型和工具

> 向量模型下载需要 `huggingface_hub`，该包已在步骤 3 的虚拟环境中安装，因此请用**虚拟环境 Python** 执行。

**Windows：**

```powershell
backend\backend_venv\Scripts\python.exe download_models.py --all
```

**Linux：**

```bash
backend/backend_venv/bin/python download_models.py --all
```

也可单独下载向量模型（其余已内置）：

```bash
# 仅下载向量模型 (~185MB)
backend\backend_venv\Scripts\python.exe download_models.py --embedding   # Windows
backend/backend_venv/bin/python download_models.py --embedding           # Linux
```

下载内容：

| 组件 | 大小 | 来源 |
|------|------|------|
| Live2D 模型 (3个) | ~29MB | 已内置仓库 |
| ffmpeg | ~100-580MB | 自动适配平台 |
| Redis (仅 Windows) | ~10MB | tporadowski/GitHub |
| bge-small-zh 向量模型 | ~185MB | HuggingFace（`--embedding`） |
| emotion2vec 语音情感模型 | ~1.9GB | ModelScope（首次使用时自动下载） |

### 7. 初始化知识库

向量模型和文档都准备好后，运行以下命令将景区知识写入 ChromaDB：

**Windows：**

```powershell
cd backend
backend_venv\Scripts\activate
python init_knowledge_base.py
cd ..
```

**Linux：**

```bash
cd backend
source backend_venv/bin/activate
python init_knowledge_base.py
cd ..
```

> 这一步会读取 `docinfo/` 下的知识文档，分块向量化后存入 `chroma_data/`。只须执行一次，后续启动服务即可直接检索。

### 8. 启动 Redis

**Windows**（已由脚本下载到 `redis/` 目录）：

```powershell
.\redis\redis-server.exe
```

**Linux**：

```bash
sudo apt install redis-server     # 首次安装
sudo systemctl start redis        # 启动
```

### 9. 启动全部服务

分别打开三个终端启动：

**Windows：**

```powershell
# 终端 1
cd backend && backend_venv\Scripts\activate && python manage.py runserver 0.0.0.0:8000

# 终端 2
cd digital_human && digital_human_venv\Scripts\activate && python app.py

# 终端 3
cd admin_ui && npm run dev
```

**Linux：**

```bash
# 终端 1
cd backend && source backend_venv/bin/activate && python manage.py runserver 0.0.0.0:8000

# 终端 2
cd digital_human && source digital_human_venv/bin/activate && python app.py

# 终端 3
cd admin_ui && npm run dev
```

### 10. 访问

| 服务 | 地址 |
|------|------|
| 数字人交互 | http://localhost:5000 |
| 管理后台 | http://localhost:3000 |
| 后端 API | http://localhost:8000 |
| 数字人预览 | http://localhost:5000/preview?model=March7th |

## 下载脚本用法

```bash
# 用虚拟环境 Python 执行（Windows 示例）
backend\backend_venv\Scripts\python.exe download_models.py --ffmpeg        # 下载 ffmpeg
backend\backend_venv\Scripts\python.exe download_models.py --redis         # 下载/安装 Redis
backend\backend_venv\Scripts\python.exe download_models.py --embedding     # 下载向量模型
backend\backend_venv\Scripts\python.exe download_models.py --all           # 全部依赖
backend\backend_venv\Scripts\python.exe download_models.py --force         # 强制重新下载
```

> Live2D 模型已内置在 `digital_human/static/model/` 中，无需额外下载。

## 项目结构

```
reset_scenic_ai_digital_guide/
├── admin_ui/                     # Vue 3 管理后台
│   └── src/
│       ├── api/                  # 后端接口封装（axios 实例）
│       │   ├── admin.js          # 管理后台 API（知识库/数字人/报表/仪表盘/助手）
│       │   ├── chat.js           # 聊天 API（会话/问答）
│       │   └── request.js        # 基础请求实例（JWT 拦截器）
│       ├── components/           # 共享组件
│       │   ├── ChatWindow.vue    # 管理端聊天窗口（SSE 流式）
│       │   └── AdminAssistant.vue # 浮动管理助手（关键词指令）
│       ├── views/
│       │   ├── admin/            # 管理后台视图（双主题）
│       │   │   ├── DashboardView.vue     # 浅色仪表盘（KPI + 3D 趋势 + 热问）
│       │   │   ├── DashboardView2.vue    # 暗色仪表盘
│       │   │   ├── KnowledgeManage.vue   # 知识库管理（上传/删除）
│       │   │   ├── KnowledgeManage2.vue  # 暗色知识库
│       │   │   ├── DigitalHumanManage.vue # 数字人配置（模型/音色）
│       │   │   ├── DigitalHumanManage2.vue
│       │   │   ├── ReportView.vue        # 数据报表（3D 图表 + Excel 导出）
│       │   │   ├── ReportView2.vue
│       │   │   ├── AdminLayout.vue       # 浅色布局
│       │   │   └── AdminLayout2.vue      # 暗色布局
│       │   └── Login.vue         # 登录中转页
│       ├── stores/               # Pinia 状态管理
│       └── router/               # 路由配置
├── Wechat/                       # 微信小程序（AI导览 + 景区热力图）
│   ├── pages/
│   │   ├── heatmap/              # 景区热力图（全屏地图 + 4层同心圆）
│   │   └── ...
│   └── utils/
│       └── heatmap.js            # 热力图工具（颜色映射/聚类/模拟数据）
├── backend/                      # Django 后端
│   ├── apps/
│   │   ├── chat/                 # 对话 & 会话管理
│   │   │   ├── models.py         # Session + Interaction 模型
│   │   │   ├── views.py          # SSE 流式聊天 / 历史 / 反馈 / 会话列表
│   │   │   └── management/       # 管理命令（情感标签回填 / 会话清理）
│   │   ├── users/                # 用户认证
│   │   ├── myadmin/              # 后台管理 API
│   │   └── heatmap/              # 景区热力图（位置签到 + 数据查询）
│   ├── docinfo/                  # 景区知识文档（.docx / .txt）
│   ├── chroma_data/              # 向量数据库持久化
│   ├── huggingface/              # HuggingFace 模型缓存
│   ├── media/                    # 上传文件（知识库文档 / 用户头像）
│   ├── tests/                    # RAG 评估脚本（evaluate_rag / evaluate_full / show_failures）
│   ├── rag_service.py            # RAG 检索增强生成（混合检索 + RRF 融合 + 流式生成）
│   ├── embedding_provider.py     # 文本向量化（本地 BGE + 远程接口预留）
│   ├── cache_service.py          # Redis 缓存封装（穿透/击穿/雪崩三层防御）
│   ├── init_knowledge_base.py    # 知识库初始化脚本
│   ├── export_chroma_to_word.py  # 知识库导出工具
│   └── manage.py                 # Django 入口
├── digital_human/                # Flask 数字人服务
│   ├── templates/                # HTML 页面
│   │   ├── index.html            # 核心交互页（Live2D + SSE 聊天 + TTS + ASR）
│   │   ├── login.html            # 三模式登录（游客/用户/管理员）
│   │   ├── navigate.html         # 景区导航首页
│   │   ├── profile.html          # 用户个人信息管理
│   │   ├── register.html         # 用户注册
│   │   ├── scenic_detail.html    # 景点详情展示
│   │   ├── preview.html          # 数字人预览（管理后台 iframe）
│   │   └── home.html             # 登录后中转页
│   ├── static/
│   │   ├── model/                # Live2D 模型（3个，已内置仓库）
│   │   ├── js/                   # Live2D SDK（Cubism 4 + PIXI.js）
│   │   └── preview/              # TTS 音色试听文件（14 音色 × 4 句式预生成）
│   ├── app.py                    # Flask 主程序（TTS/ASR 端点 + JWT 校验）
│   ├── generated_audio/          # TTS 音频缓存（MD5 命名，3 天自动清理）
│   ├── temp_audio/               # ASR 临时文件
│   └── requirements.txt
├── deploy_scripts/              # 部署辅助脚本
├── download_models.py            # 模型/工具一键下载（Live2D + ffmpeg + Redis + Embedding）
├── test_edge_tts_concurrency.py  # Edge-TTS 并发性能测试
├── config.json                   # 服务编排配置
├── DESIGN_DOC.md                 # 项目设计文档
├── .env                          # 环境变量（本地，不提交）
├── .gitignore
└── requirements.txt              # 根目录占位（实际依赖在各子目录）
```

## 关键设计

### 鉴权策略

```
请求进入 → LoginCheckMiddleware
  ├── /api/users/login/ | /api/users/register/      → 直接放行（白名单）
  ├── /api/chat/* | GET /api/myadmin/digital_human/ → 尝试解析 JWT，失败当游客
  ├── /media/ | /static/ | /admin/                  → 直接放行（静态资源）
  └── 其余 /api/*                                     → 强制 JWT，无效 403
```

### RAG 管道

```
用户问题 → Query Expansion（补全景区上下文）
         → 向量检索（ChromaDB 余弦 top_k×3）
         → BM25 关键词检索（jieba 分词）
         → RRF 融合排序
         → System Prompt（导游人设）+ 历史 15 轮 + 检索上下文
         → DeepSeek 流式生成（temperature=0.4，3 次重试）
         → SSE 逐 token 推送
         → Redis 缓存（TTL 1h）
         → TTS 合成 → Live2D 播放
```

### 会话生命周期

- 会话**永不过期**，手动结束的会话再次使用自动复活
- 登录用户最多 5 个活跃会话，超出自动结束最旧的
- `select_for_update()` 行级锁防止并发竞态

### 多模态情感分析

用户语音 → FunASR 识别文字同时提取语音情感（emotion2vec）→ 与 LLM 文本情感分析结果双通道融合 → 实时驱动 Live2D 表情 + Qwen-TTS 情感语音

**融合策略**：一致增强（同向 → 强度提升）｜语音主导（文本中性 → 语音信号主导）｜冲突降权（矛盾 → 文本主导降强度）

| 组件 | 模型 | 说明 |
|------|------|------|
| 语音情感 | emotion2vec (iic/emotion2vec_plus_large) | 阿里达摩院自监督语音情感模型，输出 8 种情绪 + 置信度，~1.9GB |
| 文本情感 | DeepSeek LLM | 11 种细腻情感标签（happy/sad/angry/surprised/worried/neutral/grateful/curious/confused/disappointed/hopeful）|
| 降级路径 | librosa 声学特征 | emotion2vec 加载失败时自动切换规则映射（positive/negative/neutral）|
| 表情驱动 | Live2D Cubism 4 | SSE 实时推送情感结果 → setModelEmotion() 驱动角色表情 |

### TTS 提供者

系统支持双 TTS 引擎，通过 `.env` 中 `TTS_PROVIDER` 切换，共 14 款精选音色：

| 提供者 | 标识 | 音色数 | 说明 |
|--------|------|--------|------|
| Edge-TTS | `edge_tts`（默认） | 5 款 | 微软免费云 TTS（晓晓/晓伊/云希/云健/云扬） |
| Qwen-TTS | `qwen_tts` | 9 款 | 阿里云百炼 TTS，支持情感语音（通过自然语言指令控制情绪表达） |

Qwen-TTS 集成 11 种情感指令（如 happy → "用开心活泼的语气说话"），根据对话情感自动调整语音表现力。

```env
# .env
TTS_PROVIDER=qwen_tts          # 切换到阿里云 TTS
DASHSCOPE_API_KEY=sk-...       # 阿里云 API Key
```

### TTS 缓存

- Key：`MD5(文本 + 音色 ID)`
- 先写 `.tmp` 临时文件，成功后 `os.replace()` 原子重命名为正式缓存
- 超过 3 天的缓存文件自动清理
- 防止网络超时残留损坏文件污染缓存

## 常见问题

### Q: 向量模型需要自己下载吗？

运行 `backend\backend_venv\Scripts\python.exe download_models.py --embedding` 即可预下载（~185MB）。下载完成后 `embedding_provider.py` 在 `HF_HUB_OFFLINE=1` 离线模式下可直接加载缓存，无需联网。若 HF 镜像下载失败，脚本会自动切换 ModelScope（魔搭）备用渠道。

### Q: ffmpeg 下载失败？

脚本已设置 3 次重试。如持续失败，可手动安装：

- **Windows**: https://github.com/BtbN/FFmpeg-Builds/releases → 解压 `bin/ffmpeg.exe` 到 `digital_human/ffmpeg/bin/`
- **Linux**: `sudo apt install ffmpeg`

### Q: Redis 下载后无法连接？

确认 `redis-server` 正在运行。Windows 上需打开新终端运行 `.\redis\redis-server.exe`，不要关闭窗口。

### Q: 知识库问答不工作？

确保：
1. `.env` 中 `DEEPSEEK_API_KEY` 已配置（或 `DASHSCOPE_API_KEY` 作为 fallback）
2. 向量模型已预下载（运行 `backend\backend_venv\Scripts\python.exe download_models.py --embedding`）
3. 已执行 `init_knowledge_base.py` 初始化向量库
4. Redis 服务正在运行

### Q: 语音识别不工作？

确保：
1. FunASR 模型已在 `digital_human/app.py` 启动时自动加载（控制台输出 `✓ FunASR 模型加载成功！`）
2. ffmpeg 路径正确（控制台输出 `✓ 使用项目内 ffmpeg` 或 `✓ 使用系统 ffmpeg`）
3. GPU 显存充足（FunASR Paraformer + VAD + 标点恢复约需 3~4GB VRAM），显存不足会自动回退 CPU

### Q: TTS 语音合成失败？

系统已内置 TTS 冷启动预热（Flask 启动时自动执行一次合成），正常使用不受影响。若 Edge-TTS 网络不稳定：
- 切换 `TTS_PROVIDER=qwen_tts` 使用阿里云百炼 TTS（需 DashScope API Key）
- Qwen-TTS 支持 11 种情感语音自动切换，音质和稳定性均优于 Edge-TTS

### Q: emotion2vec 模型在哪下载？

首次调用语音情感分析时，funasr 自动从 ModelScope 下载（~1.9GB），缓存到 `~/.cache/modelscope/`。国内网络下载速度约 2-3MB/s，约 10 分钟。下载失败会自动降级到 librosa 规则。

### Q: 首次请求特别慢？

这是本地 Embedding 模型（bge-small-zh）的 PyTorch 首次加载，Windows 上约 30~60 秒（JIT 编译）。`ChatConfig.ready()` 已在 Django 启动时预热，但首次调用时仍可能有轻微延迟。部署到 Linux 服务器可大幅缩短。
