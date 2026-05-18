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
| Python 3.10+ | 后端 (Django) + 数字人 (Flask) |
| Node.js 18+ | 管理后台 (Vue 3) |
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

```bash
cp .env.example .env
```

编辑 `.env`，填写必填项：

```env
DJANGO_SECRET_KEY=你的密钥
DB_PASSWORD=你的数据库密码
DEEPSEEK_API_KEY=你的DeepSeek_API_Key
```

### 3. 创建 Python 虚拟环境

```bash
# 后端
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cd ..

# 数字人
cd digital_human
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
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

```bash
cd backend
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
| bge-small-zh 向量模型 | ~185MB | 脚本预下载（`--embedding`） |

### 7. 启动 Redis

**Windows**（已由脚本下载到 `redis/` 目录）：

```bash
redis\redis-server.exe
```

**Linux**：

```bash
sudo apt install redis-server     # 首次安装
sudo systemctl start redis        # 启动
```

**macOS**：

```bash
brew install redis                # 首次安装
brew services start redis         # 启动
```

### 8. 启动全部服务

```bash
python deploy_scripts/start_all.py
```

或分别启动：

```bash
cd backend    && python manage.py runserver 0.0.0.0:8000
cd digital_human && python app.py
cd admin_ui  && npm run dev
```

### 9. 访问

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
├── admin_ui/                  # Vue 3 管理后台
│   └── src/
│       ├── api/               # 后端接口封装
│       ├── views/             # 页面组件
│       ├── stores/            # Pinia 状态管理
│       └── router/            # 路由配置
├── backend/                   # Django 后端
│   ├── apps/
│   │   ├── chat/              # 对话 & RAG 服务
│   │   ├── users/             # 用户认证
│   │   └── myadmin/           # 后台管理 API
│   ├── docinfo/               # 景区知识文档
│   ├── chroma_data/           # 向量数据库
│   ├── rag_service.py         # RAG 检索增强生成
│   └── embedding_provider.py  # 向量化接口
├── digital_human/             # Flask 数字人服务
│   ├── static/
│   │   ├── model/             # Live2D 模型（脚本下载）
│   │   └── js/                # Live2D SDK
│   ├── templates/             # HTML 模板
│   └── app.py                 # 主程序
├── deploy_scripts/
│   └── start_all.py           # 三服务一键启动
├── download_models.py         # 依赖一键下载
├── config.json                # 服务编排配置
└── .env.example               # 环境变量模板
```

## 常见问题

### Q: 向量模型需要自己下载吗？

运行 `python download_models.py --embedding` 即可预下载（~185MB），下载完成后
`embedding_provider.py` 在 `HF_HUB_OFFLINE=1` 离线模式下可直接加载缓存，无需联网。
`.env` 中已配置 `HF_ENDPOINT=https://hf-mirror.com`（国内镜像），下载速度快很多。

### Q: ffmpeg 下载失败？

脚本已设置 3 次重试。如持续失败，可手动安装：

- **Windows**: https://github.com/BtbN/FFmpeg-Builds/releases → 解压 `bin/ffmpeg.exe` 到 `digital_human/ffmpeg/bin/`
- **macOS**: `brew install ffmpeg`
- **Linux**: `sudo apt install ffmpeg`

### Q: Redis 下载后无法连接？

确认 `redis-server` 正在运行。Windows 上需打开新终端运行 `redis\redis-server.exe`，不要关闭窗口。

### Q: 知识库问答不工作？

确保：
1. `.env` 中 `DEEPSEEK_API_KEY` 已配置
2. 向量模型已预下载（运行 `python download_models.py --embedding`）
3. 知识文档已通过管理后台上传，或通过 `rag_service.py` 导入
