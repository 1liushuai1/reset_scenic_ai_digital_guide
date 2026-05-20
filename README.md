# 景区导览 AI 数字人

基于 Live2D 的智能景区导览系统，支持语音问答、知识库检索、后台管理。

## 系统架构

```
admin_ui (Vue 3 :3000) ──→ backend (Django :8000) ──→ MySQL + Redis + ChromaDB
                                   │
digital_human (Flask :5000) ───────┘
    │
    ├── Live2D 渲染（前端 WebGL）
    ├── Edge-TTS 语音合成
    ├── Whisper 语音识别
    └── ffmpeg 音频处理
```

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
cd scenic_ai_digital_guide
```

### 2. 配置环境变量

在项目根目录创建 `.env` 文件，填入以下内容：

```env
# Django 配置
DJANGO_SECRET_KEY=你的密钥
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

# AI 大模型 API
DEEPSEEK_API_KEY=你的DeepSeek_API_Key
DEEPSEEK_API_BASE=https://api.deepseek.com/v1

# HuggingFace 镜像（国内加速）
HF_ENDPOINT=https://hf-mirror.com
HF_HOME=./huggingface
HF_HUB_OFFLINE=1

# 跨域
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:5000,http://127.0.0.1:3000,http://127.0.0.1:5000
```

> `.env` 已被 `.gitignore` 忽略，不会提交到仓库。
>
> ⚠️ **`DEEPSEEK_API_KEY` 必须填写**，否则 AI 对话和知识库问答无法正常工作。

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

确保 MySQL 服务已启动，然后创建数据库，并将数据库名和密码填入 `.env`：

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

```bash
python download_models.py --all
```

下载内容：

| 组件 | 大小 | 来源 |
|------|------|------|
| Live2D 模型 (9个) | ~223MB | 阿里云 OSS（不可用时自动跳过） |
| ffmpeg | ~100-580MB | 自动适配平台 |
| Redis (仅 Windows) | ~10MB | tporadowski/GitHub |
| bge-small-zh 向量模型 | ~185MB | HuggingFace（`--embedding`） |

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

```bash
python deploy_scripts/start_all.py
```

> 注：一键启动脚本暂未完善，当前请使用下方的"分别启动"方式。

或分别启动：

**Windows：**

```powershell
# 开三个终端分别执行
cd backend && backend_venv\Scripts\activate && python manage.py runserver 0.0.0.0:8000
cd digital_human && digital_human_venv\Scripts\activate && python app.py
cd admin_ui && npm run dev
```

**Linux：**

```bash
# 开三个终端分别执行
cd backend && source backend_venv/bin/activate && python manage.py runserver 0.0.0.0:8000
cd digital_human && source digital_human_venv/bin/activate && python app.py
cd admin_ui && npm run dev
```

### 10. 访问

| 服务 | 地址 |
|------|------|
| 数字人交互 | http://localhost:5000 |
| 管理后台 | http://localhost:3000 |
| 后端 API | http://localhost:8000 |
| 数字人预览 | http://localhost:5000/preview?model=Hiyori |

## 下载脚本用法

```bash
python download_models.py                 # 仅 Live2D 模型
python download_models.py --ffmpeg        # Live2D + ffmpeg
python download_models.py --redis         # Live2D + Redis
python download_models.py --embedding     # Live2D + 向量模型
python download_models.py --all           # 全部
python download_models.py --ffmpeg-only   # 仅 ffmpeg
python download_models.py --redis-only    # 仅 Redis
python download_models.py --force         # 强制重新下载
```

## 项目结构

```
scenic_ai_digital_guide/
├── admin_ui/                     # Vue 3 管理后台
│   └── src/
│       ├── api/                  # 后端接口封装
│       ├── views/                # 页面组件
│       ├── stores/               # Pinia 状态管理
│       └── router/               # 路由配置
├── backend/                      # Django 后端
│   ├── apps/
│   │   ├── chat/                 # 对话 & RAG 服务
│   │   ├── users/                # 用户认证
│   │   └── myadmin/              # 后台管理 API
│   ├── docinfo/                  # 景区知识文档（.docx / .txt）
│   ├── chroma_data/              # 向量数据库持久化
│   ├── huggingface/              # HuggingFace 模型缓存
│   ├── media/                    # 上传文件
│   ├── rag_service.py            # RAG 检索增强生成
│   ├── embedding_provider.py     # 向量化接口
│   ├── export_chroma_to_word.py  # 知识库导出工具
│   ├── init_knowledge_base.py    # 知识库初始化脚本
│   └── manage.py                 # Django 入口
├── digital_human/                # Flask 数字人服务
│   ├── static/
│   │   ├── model/                # Live2D 模型（脚本下载）
│   │   └── js/                   # Live2D SDK
│   ├── templates/                # HTML 页面
│   ├── ffmpeg/bin/               # ffmpeg 二进制（脚本下载）
│   └── app.py                    # 主程序
├── deploy_scripts/
│   └── start_all.py              # 三服务一键启动
├── download_models.py            # 依赖一键下载脚本
├── config.json                   # 服务编排配置
├── .env                          # 环境变量（本地，不提交）
└── .gitignore
```

## 常见问题

### Q: 向量模型需要自己下载吗？

运行 `python download_models.py --embedding` 即可预下载（~185MB）。下载完成后 `embedding_provider.py` 在 `HF_HUB_OFFLINE=1` 离线模式下可直接加载缓存，无需联网。`.env` 中已配置 `HF_ENDPOINT=https://hf-mirror.com`（国内镜像），下载速度快很多。

### Q: ffmpeg 下载失败？

脚本已设置 3 次重试。如持续失败，可手动安装：

- **Windows**: https://github.com/BtbN/FFmpeg-Builds/releases → 解压 `bin/ffmpeg.exe` 到 `digital_human/ffmpeg/bin/`
- **Linux**: `sudo apt install ffmpeg`

### Q: Redis 下载后无法连接？

确认 `redis-server` 正在运行。Windows 上需打开新终端运行 `.\redis\redis-server.exe`，不要关闭窗口。

### Q: 知识库问答不工作？

确保：
1. `.env` 中 `DEEPSEEK_API_KEY` 已配置
2. 向量模型已预下载（运行 `python download_models.py --embedding`）
3. 已执行 `init_knowledge_base.py` 初始化向量库
