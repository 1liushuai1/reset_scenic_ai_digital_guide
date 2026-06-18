"""
项目依赖一键下载脚本

用法:
    python download_models.py --ffmpeg         # 下载 ffmpeg（跨平台）
    python download_models.py --redis          # 下载 Redis（跨平台）
    python download_models.py --embedding      # 下载向量模型（~185MB）
    python download_models.py --all            # 下载全部依赖

说明:
    - Live2D 模型: 已内置在仓库 digital_human/static/model/ 中，无需下载
    - ffmpeg: 根据当前平台自动选择下载源
    - Redis: Windows 自动下载 tporadowski 移植版，Linux/Mac 引导安装
    - 向量模型 (BAAI/bge-small-zh): 通过 --embedding 或 --all 预下载，
      配合 backend 的 HF_HUB_OFFLINE=1 离线模式使用
"""

import os
import sys
import json
import time
import urllib.request
import urllib.parse
import urllib.error
import argparse
import zipfile
import platform

# Windows 终端强制 UTF-8 输出
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

# ============================================================
# 路径配置（均相对于脚本所在项目根目录）
# ============================================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

LIVE2D_TARGET = os.path.join(SCRIPT_DIR, "digital_human", "static", "model")
FFMPEG_TARGET = os.path.join(SCRIPT_DIR, "digital_human", "ffmpeg", "bin")
REDIS_TARGET = os.path.join(SCRIPT_DIR, "redis")

# OSS 公共读地址
OSS_BASE_URL = "https://live2d-model-ceshi.oss-cn-wuhan-lr.aliyuncs.com/model"


# ============================================================
# 工具函数
# ============================================================

def download_with_progress(url, dest_path):
    """下载单个文件，显示进度条；已存在则跳过"""
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)

    if os.path.exists(dest_path):
        print(f"  [跳过] {os.path.basename(dest_path)} (已存在)")
        return True

    encoded_url = urllib.parse.quote(url, safe=":/?=&")

    for attempt in range(3):
        try:
            req = urllib.request.Request(encoded_url)
            req.add_header("User-Agent", "ScenicAI-Setup/1.0")
            with urllib.request.urlopen(req, timeout=60) as resp:
                total = int(resp.headers.get("Content-Length", 0))
                data = bytearray()
                downloaded = 0
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    data.extend(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct = downloaded / total * 100
                        mb = downloaded / 1024 / 1024
                        total_mb = total / 1024 / 1024
                        print(f"\r  {pct:.0f}% ({mb:.1f}/{total_mb:.1f} MB)", end="", flush=True)
                with open(dest_path, "wb") as f:
                    f.write(data)
                if total > 0:
                    print()
                return True
        except Exception as e:
            if attempt < 2:
                print(f"\n    重试 {attempt + 2}/3...")
                time.sleep(2)
            else:
                print(f"\n  [失败] {os.path.basename(dest_path)}: {e}")
                return False
    return False


def _extract_zip_find(src_path, find_binaries, dest_dir):
    """解压 zip 并提取匹配的二进制文件到 dest_dir"""
    os.makedirs(dest_dir, exist_ok=True)

    with zipfile.ZipFile(src_path, "r") as zf:
        found = {}
        for member in zf.namelist():
            basename = os.path.basename(member)
            if basename in find_binaries and not member.endswith("/"):
                found[basename] = member

        if not found:
            print(f"  ⚠️ 压缩包中未找到目标文件")
            print(f"  压缩包内容（前20条）:")
            for m in zf.namelist()[:20]:
                print(f"    {m}")
            return []

        for basename, member_path in found.items():
            dest = os.path.join(dest_dir, basename)
            with zf.open(member_path) as src:
                with open(dest, "wb") as dst:
                    dst.write(src.read())
            if platform.system() != "Windows":
                os.chmod(dest, 0o755)
            print(f"  ✓ {basename}")

        return list(found.keys())


def _extract_tarxz_find(src_path, find_binaries, dest_dir):
    """解压 tar.xz 并提取匹配的二进制文件到 dest_dir"""
    import tarfile

    os.makedirs(dest_dir, exist_ok=True)

    with tarfile.open(src_path, "r:xz") as tf:
        found = {}
        for member in tf.getmembers():
            basename = os.path.basename(member.name)
            if basename in find_binaries and member.isfile():
                found[basename] = member

        if not found:
            # 模糊匹配
            for member in tf.getmembers():
                name = os.path.basename(member.name)
                if name in find_binaries and member.isfile():
                    found[name] = member

        if not found:
            print(f"  ⚠️ 压缩包中未找到目标文件")
            return []

        for basename, member in found.items():
            dest = os.path.join(dest_dir, basename)
            with tf.extractfile(member) as src:
                with open(dest, "wb") as dst:
                    dst.write(src.read())
            os.chmod(dest, 0o755)
            print(f"  ✓ {basename}")

        return list(found.keys())


# ============================================================
# Live2D 模型下载
# ============================================================

def download_live2d(base_url=None, force=False):
    """从 OSS 下载 Live2D 模型文件"""
    base_url = (base_url or OSS_BASE_URL).rstrip("/")

    if "<你的bucket>" in base_url:
        print("⚠️ 请先设置 OSS_BASE_URL 或通过 --url 参数传入，跳过 Live2D。")

        return

    print("=" * 60)
    print("Live2D 模型下载")
    print(f"OSS 地址: {base_url}")
    print(f"目标目录: {LIVE2D_TARGET}")
    print("=" * 60)

    # 1. manifest.json
    manifest_url = f"{base_url}/manifest.json"
    print(f"\n[1/2] 获取文件清单: {manifest_url}")
    try:
        req = urllib.request.Request(urllib.parse.quote(manifest_url, safe=":/?=&"))
        req.add_header("User-Agent", "ScenicAI-Setup/1.0")
        with urllib.request.urlopen(req, timeout=15) as resp:
            manifest = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"⚠️ 下载 manifest.json 失败: {e}，跳过 Live2D。")

        return

    files = manifest["files"]
    total_size = sum(f["size"] for f in files)
    print(f"   共 {len(files)} 个文件, 总计 {total_size / 1024 / 1024:.1f} MB")

    # 2. 逐个下载
    print(f"\n[2/2] 下载模型文件...")
    success, skipped, failed = 0, 0, 0
    start = time.time()

    for i, f in enumerate(files):
        name = f["path"]
        size = f["size"]
        file_url = f"{base_url}/{name}"
        dest = os.path.join(LIVE2D_TARGET, name.replace("/", os.sep))

        if not force and os.path.exists(dest) and os.path.getsize(dest) == size:
            skipped += 1
            continue

        desc = name if len(name) <= 40 else "..." + name[-37:]
        print(f"[{i+1}/{len(files)}] {desc}")

        if download_with_progress(file_url, dest):
            success += 1
        else:
            failed += 1

    elapsed = time.time() - start
    print(f"\n{'='*60}")
    print(f"Live2D 完成! 耗时 {elapsed:.1f}s")
    print(f"  下载: {success} | 跳过: {skipped} | 失败: {failed}")
    if failed > 0:
        print(f"  ⚠️  {failed} 个文件失败，重新运行可断点续传。")


# ============================================================
# ffmpeg 下载（跨平台）
# ============================================================

def _get_ffmpeg_source():
    """根据当前平台返回 ffmpeg 下载源信息"""
    system = platform.system()
    machine = platform.machine().lower()

    if system == "Windows":
        return {
            "name": "Windows (BtbN/GitHub)",
            "url": "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip",
            "archive_type": "zip",
            "find_binaries": ["ffmpeg.exe", "ffplay.exe", "ffprobe.exe"],
        }
    elif system == "Linux":
        arch = "amd64" if machine in ("x86_64", "amd64") else machine
        if arch in ("aarch64", "arm64"):
            arch = "arm64"
        return {
            "name": f"Linux {arch} (johnvansickle.com)",
            "url": f"https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-{arch}-static.tar.xz",
            "archive_type": "tar.xz",
            "find_binaries": ["ffmpeg", "ffplay", "ffprobe"],
        }
    elif system == "Darwin":
        return {
            "name": "macOS (evermeet.cx)",
            "url": "https://evermeet.cx/ffmpeg/get/zip",
            "archive_type": "zip",
            "find_binaries": ["ffmpeg"],
            "note": "仅包含 ffmpeg 主程序；ffplay/ffprobe 请通过 brew 安装",
        }
    return None


def download_ffmpeg(force=False):
    """下载 ffmpeg（跨平台）"""
    info = _get_ffmpeg_source()

    print("=" * 60)
    print("ffmpeg 下载")
    print(f"当前平台: {platform.system()} {platform.machine()}")
    print(f"目标目录: {FFMPEG_TARGET}")
    print("=" * 60)

    if info is None:
        print(f"\n❌ 不支持的平台: {platform.system()} {platform.machine()}")
        print("   请手动安装: https://ffmpeg.org/download.html")
        return

    print(f"\n下载源: {info['name']}")
    if "note" in info:
        print(f"注意: {info['note']}")

    # 检查已存在
    existing = []
    for exe in info["find_binaries"]:
        if os.path.exists(os.path.join(FFMPEG_TARGET, exe)):
            existing.append(exe)
    if existing and not force:
        print(f"\n  ffmpeg 已存在 ({', '.join(existing)})，跳过下载。")
        return

    # 下载
    url = info["url"]
    ext = "zip" if info["archive_type"] == "zip" else "tar.xz"
    archive_path = os.path.join(FFMPEG_TARGET, f"ffmpeg_download.{ext}")

    print(f"\n[1/2] 下载 ffmpeg 压缩包...")
    print(f"  URL: {url}")
    if not download_with_progress(url, archive_path):
        print("❌ 下载失败")
        return

    # 解压
    print(f"\n[2/2] 解压并提取二进制文件...")
    try:
        if info["archive_type"] == "zip":
            found = _extract_zip_find(archive_path, info["find_binaries"], FFMPEG_TARGET)
        else:
            found = _extract_tarxz_find(archive_path, info["find_binaries"], FFMPEG_TARGET)
    finally:
        if os.path.exists(archive_path):
            os.remove(archive_path)

    if found:
        print(f"\n✓ ffmpeg 安装完成: {FFMPEG_TARGET}")
    else:
        print(f"\n⚠️ 未能提取到 ffmpeg 二进制文件。")
        print(f"  请手动安装: https://ffmpeg.org/download.html")
        if platform.system() == "Darwin":
            print(f"  macOS: brew install ffmpeg")
        elif platform.system() == "Linux":
            print(f"  Ubuntu/Debian: sudo apt install ffmpeg")


# ============================================================
# Redis 下载（跨平台）
# ============================================================

def _get_redis_source():
    """
    根据当前平台返回 Redis 下载源信息。
    Windows: 使用 tporadowski/redis（社区维护的 Windows 移植版）
    Linux/Mac: 引导用户通过包管理器安装
    """
    system = platform.system()

    if system == "Windows":
        # 通过 GitHub API 获取 tporadowski/redis 最新 release 的 zip 下载地址
        try:
            api_url = "https://api.github.com/repos/tporadowski/redis/releases/latest"
            req = urllib.request.Request(api_url)
            req.add_header("User-Agent", "ScenicAI-Setup/1.0")
            with urllib.request.urlopen(req, timeout=15) as resp:
                release = json.loads(resp.read().decode("utf-8"))

            zip_url = None
            for asset in release.get("assets", []):
                name = asset["name"]
                if name.endswith(".zip") and "x64" in name:
                    zip_url = asset["browser_download_url"]
                    break
            # fallback: 取第一个 zip
            if not zip_url:
                for asset in release.get("assets", []):
                    if asset["name"].endswith(".zip"):
                        zip_url = asset["browser_download_url"]
                        break

            if not zip_url:
                return None

            return {
                "name": f"Windows (tporadowski/redis {release.get('tag_name', 'latest')})",
                "url": zip_url,
                "archive_type": "zip",
                "find_binaries": ["redis-server.exe", "redis-cli.exe"],
            }
        except Exception:
            return None

    elif system == "Linux":
        # Linux 上 Redis 应通过系统包管理器安装
        return None  # 返回 None 触发引导提示

    elif system == "Darwin":
        return None  # macOS 上通过 brew 安装

    return None


def download_redis(force=False):
    """下载 / 引导安装 Redis（跨平台）"""
    print("=" * 60)
    print("Redis 下载/安装")
    print(f"当前平台: {platform.system()} {platform.machine()}")
    print(f"目标目录: {REDIS_TARGET}")
    print("=" * 60)

    system = platform.system()

    # --- Windows: 自动下载 ---
    if system == "Windows":
        info = _get_redis_source()

        if info is None:
            print(f"\n⚠️ 无法获取 Redis Windows 版下载地址。")
            print(f"  请手动下载: https://github.com/tporadowski/redis/releases")
            print(f"  解压后将 redis-server.exe 放入: {REDIS_TARGET}")
            return

        print(f"\n下载源: {info['name']}")

        # 检查已存在
        existing = []
        for exe in info["find_binaries"]:
            if os.path.exists(os.path.join(REDIS_TARGET, exe)):
                existing.append(exe)
        if existing and not force:
            print(f"\n  Redis 已存在 ({', '.join(existing)})，跳过下载。")
            return

        # 下载
        archive_path = os.path.join(REDIS_TARGET, "redis_download.zip")

        print(f"\n[1/2] 下载 Redis 压缩包...")
        print(f"  URL: {info['url']}")
        if not download_with_progress(info["url"], archive_path):
            print("❌ 下载失败")
            return

        # 解压（Redis zip 内的 exe 可能在子目录，也可能在根目录）
        print(f"\n[2/2] 解压并提取二进制文件...")
        os.makedirs(REDIS_TARGET, exist_ok=True)

        # 先完整解压到一个临时目录，再搜索 exe
        temp_extract = os.path.join(REDIS_TARGET, "_temp_extract")
        try:
            with zipfile.ZipFile(archive_path, "r") as zf:
                zf.extractall(temp_extract)

            # 在解压目录中搜索目标 exe
            found = []
            for root, dirs, files in os.walk(temp_extract):
                for f in files:
                    if f in info["find_binaries"]:
                        src = os.path.join(root, f)
                        dst = os.path.join(REDIS_TARGET, f)
                        import shutil as _sh
                        _sh.move(src, dst)
                        found.append(f)
                        print(f"  ✓ {f}")

            if found:
                print(f"\n✓ Redis 安装完成: {REDIS_TARGET}")
                print(f"  启动方式: {os.path.join(REDIS_TARGET, 'redis-server.exe')}")
            else:
                print(f"\n⚠️ 未能找到 redis-server.exe，压缩包结构可能已变化。")
                print(f"  请手动下载: https://github.com/tporadowski/redis/releases")
        finally:
            # 清理临时目录和压缩包
            import shutil as _sh
            if os.path.exists(temp_extract):
                _sh.rmtree(temp_extract, ignore_errors=True)
            if os.path.exists(archive_path):
                os.remove(archive_path)

        return

    # --- Linux ---
    if system == "Linux":
        # 先检查是否已安装
        import shutil as _sh
        redis_bin = _sh.which("redis-server")
        if redis_bin:
            print(f"\n✓ Redis 已安装: {redis_bin}")
            return

        print(f"\n⚠️ 未检测到 redis-server。")
        print(f"  请通过包管理器安装：")
        print(f"    Ubuntu/Debian: sudo apt install redis-server")
        print(f"    CentOS/RHEL:   sudo yum install redis")
        print(f"    Arch:          sudo pacman -S redis")
        print(f"  安装后启动: sudo systemctl enable --now redis")
        return

    # --- macOS ---
    if system == "Darwin":
        import shutil as _sh
        redis_bin = _sh.which("redis-server")
        if redis_bin:
            print(f"\n✓ Redis 已安装: {redis_bin}")
            return

        print(f"\n⚠️ 未检测到 redis-server。")
        print(f"  请通过 Homebrew 安装：")
        print(f"    brew install redis")
        print(f"  安装后启动: brew services start redis")
        return

    # --- 未知平台 ---
    print(f"\n❌ 不支持的平台，请手动安装 Redis: https://redis.io/download/")


# ============================================================
# HuggingFace 向量模型下载
# ============================================================

def _load_env_file():
    """加载项目根目录的 .env 文件，读取 HF_ENDPOINT 到 os.environ（HF_HOME 由脚本自行决定）"""
    env_path = os.path.join(SCRIPT_DIR, ".env")
    if not os.path.exists(env_path):
        return

    try:
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                # 只读取 HF_ENDPOINT；HF_HOME 由脚本硬编码，避免相对路径歧义
                if key == "HF_ENDPOINT" and key not in os.environ:
                    os.environ[key] = value.strip()
    except OSError:
        pass  # .env 读不了就算了，用默认值


def _cleanup_incomplete_blobs(hf_home, model_name):
    """清理因下载中断留下的 .incomplete 残留文件，返回清理数量"""
    model_dir_name = "models--" + model_name.replace("/", "--")
    blobs_dir = os.path.join(hf_home, "hub", model_dir_name, "blobs")
    if not os.path.exists(blobs_dir):
        return 0

    cleaned = 0
    for f in os.listdir(blobs_dir):
        if f.endswith(".incomplete"):
            os.remove(os.path.join(blobs_dir, f))
            cleaned += 1
    return cleaned


def download_huggingface_model(force=False):
    """预下载 HuggingFace 向量模型 BAAI/bge-small-zh（~185MB），自动清理下载中断的残留"""
    print("=" * 60)
    print("向量模型下载 (BAAI/bge-small-zh)")
    print("=" * 60)

    # 加载 .env 中的 HF 配置
    _load_env_file()

    # 设置默认值（与 Django settings 保持一致：backend/huggingface/）
    hf_endpoint = os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    hf_home = os.environ.setdefault("HF_HOME", os.path.join(SCRIPT_DIR, "backend", "huggingface"))
    # 转为绝对路径（处理 .env 中可能存在的相对路径）
    if not os.path.isabs(hf_home):
        hf_home = os.path.join(SCRIPT_DIR, hf_home)
    os.environ["HF_HOME"] = os.path.abspath(hf_home)

    print(f"HF_ENDPOINT: {hf_endpoint}")
    print(f"HF_HOME:     {hf_home}")
    print(f"模型:        BAAI/bge-small-zh (~185 MB)")
    print()

    # 检查 huggingface_hub 是否可用
    try:
        import huggingface_hub
    except ImportError:
        print()
        print("!" * 60)
        print("!!  错误：向量模型下载失败")
        print("!!")
        print("!!  原因: 当前 Python 环境未安装 huggingface_hub")
        print("!!")
        print("!!  你可能是用系统 Python 执行了本脚本。")
        print("!!  请改用虚拟环境的 Python 重新执行：")
        print("!!")
        print("!!    Windows:")
        print("!!      backend\\backend_venv\\Scripts\\python.exe download_models.py --embedding")
        print("!!")
        print("!!    Linux:")
        print("!!      backend/backend_venv/bin/python download_models.py --embedding")
        print("!" * 60)
        print()
        return False

    MODEL_NAME = "BAAI/bge-small-zh"

    # 清理下载中断的残留文件
    cleaned = _cleanup_incomplete_blobs(hf_home, MODEL_NAME)
    if cleaned:
        print(f"  清理了 {cleaned} 个下载中断的残留文件，将重新下载。")

    # 检查是否已完整缓存（非 force 模式）
    if not force and not cleaned:
        try:
            local_dir = huggingface_hub.try_to_load_from_cache(
                MODEL_NAME, "config.json"
            )
        except Exception:
            local_dir = None

        if local_dir:
            # 进一步确认权重文件存在，防止缓存不完整
            snapshot_dir = os.path.dirname(local_dir)
            has_weights = (
                os.path.exists(os.path.join(snapshot_dir, "pytorch_model.bin"))
                or any(
                    f.endswith(".safetensors")
                    for f in os.listdir(snapshot_dir)
                    if os.path.isfile(os.path.join(snapshot_dir, f))
                )
            )
            if has_weights:
                print(f"  向量模型已缓存: {snapshot_dir}")
                print(f"  跳过下载（使用 --force 强制重新下载）。")
                return True

    # --- 下载（HF 镜像 → ModelScope 备用） ---
    print(f"正在下载向量模型（首次约 185MB）...")

    def _try_hf_download():
        """通过 HuggingFace 镜像下载"""
        huggingface_hub.snapshot_download(
            MODEL_NAME,
            force_download=force,
            resume_download=not force,
        )

    def _try_modelscope_download():
        """通过 ModelScope（魔搭）下载，然后将文件放入 HF 缓存目录结构"""
        try:
            from modelscope.hub.snapshot_download import snapshot_download as ms_snapshot_download
        except ImportError:
            print("  ModelScope 未安装，尝试自动安装...")
            import subprocess, sys as _sys
            subprocess.check_call([_sys.executable, "-m", "pip", "install", "modelscope", "-q"])
            from modelscope.hub.snapshot_download import snapshot_download as ms_snapshot_download

        # ModelScope 上的模型名可能有 v1.5 后缀
        ms_model_name = "BAAI/bge-small-zh-v1.5"
        print(f"  从 ModelScope 下载: {ms_model_name}")
        ms_cache = os.path.join(hf_home, "_modelscope_temp")
        os.makedirs(ms_cache, exist_ok=True)
        ms_dir = ms_snapshot_download(ms_model_name, cache_dir=ms_cache)
        print(f"  ModelScope 下载完成: {ms_dir}")

        # 将文件放入 HF 缓存目录结构，让 sentence-transformers 能直接使用
        import hashlib, shutil
        model_hash = hashlib.sha256(ms_dir.encode()).hexdigest()[:16]
        hf_snapshot_dir = os.path.join(
            hf_home, "hub", "models--BAAI--bge-small-zh", "snapshots", model_hash
        )
        os.makedirs(hf_snapshot_dir, exist_ok=True)

        for fname in os.listdir(ms_dir):
            src = os.path.join(ms_dir, fname)
            dst = os.path.join(hf_snapshot_dir, fname)
            if os.path.isfile(src) and not os.path.exists(dst):
                shutil.copy2(src, dst)

        # 写入 refs/main（Windows 上 symlink 可能失败，回退为文本文件）
        refs_dir = os.path.join(hf_home, "hub", "models--BAAI--bge-small-zh", "refs")
        os.makedirs(refs_dir, exist_ok=True)
        refs_main = os.path.join(refs_dir, "main")
        with open(refs_main, "w", encoding="utf-8") as f:
            f.write(model_hash)

        # 清理 ModelScope 临时文件
        shutil.rmtree(ms_cache, ignore_errors=True)
        print(f"  已迁移至 HF 缓存: {hf_snapshot_dir}")

    def _fix_pooling_config(hf_home):
        """
        旧版 bge-small-zh 模型使用 sentence-transformers v2.x 格式保存，
        缺少 1_Pooling/config.json。新版 ST（≥v4）要求该文件包含
        word_embedding_dimension。从模型 config.json 读取 hidden_size 并补全。
        """
        model_dir = os.path.join(
            hf_home, "hub", "models--BAAI--bge-small-zh"
        )
        if not os.path.isdir(model_dir):
            return
        # 找最新的 snapshot
        snapshots_dir = os.path.join(model_dir, "snapshots")
        if not os.path.isdir(snapshots_dir):
            return
        for snap in sorted(os.listdir(snapshots_dir), reverse=True):
            snap_path = os.path.join(snapshots_dir, snap)
            if not os.path.isdir(snap_path):
                continue
            # 读模型 config 获取 hidden_size
            config_path = os.path.join(snap_path, "config.json")
            if not os.path.exists(config_path):
                continue
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    config = json.load(f)
                hidden_size = config.get("hidden_size", 512)
            except Exception:
                hidden_size = 512

            pooling_dir = os.path.join(snap_path, "1_Pooling")
            pooling_config = os.path.join(pooling_dir, "config.json")
            if os.path.exists(pooling_config):
                break  # 已有，无需修复

            os.makedirs(pooling_dir, exist_ok=True)
            pooling_data = {
                "word_embedding_dimension": hidden_size,
                "pooling_mode_cls_token": True,
                "pooling_mode_mean_tokens": False,
                "pooling_mode_max_tokens": False,
                "pooling_mode_mean_sqrt_len_tokens": False,
                "pooling_mode_weightedmean_tokens": False,
                "pooling_mode_lasttoken": False,
            }
            with open(pooling_config, "w", encoding="utf-8") as f:
                json.dump(pooling_data, f, indent=2)
            print(f"  已补全 Pooling 配置: {pooling_config}")
            break

    for attempt, (label, download_fn) in enumerate([
        ("HF 镜像", _try_hf_download),
        ("ModelScope", _try_modelscope_download),
    ], 1):
        try:
            download_fn()
            print(f"✓ 向量模型下载完成（{label}）。")

            # 修复旧模型与新版 sentence-transformers 的兼容性
            _fix_pooling_config(hf_home)

            return True
        except Exception as e:
            print(f"  [{label}] 下载失败: {e}")
            if attempt == 2:
                print()
                print("!" * 60)
                print("!!  向量模型下载失败：HF 镜像和 ModelScope 均不可用")
                print("!!")
                print("!!  请检查网络连接后重试，或手动下载模型放入：")
                print(f"!!    {hf_home}/hub/models--BAAI--bge-small-zh/")
                print("!" * 60)
                print()
                return False
            else:
                print(f"  正在切换到备用渠道...")


# ============================================================
# 主入口
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="项目依赖一键下载（ffmpeg + Redis + 向量模型）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
    python download_models.py --ffmpeg          # 下载 ffmpeg
    python download_models.py --redis           # 下载/安装 Redis
    python download_models.py --embedding       # 下载向量模型
    python download_models.py --all             # 全部依赖
        """,
    )
    parser.add_argument("--force", action="store_true", help="强制重新下载")
    parser.add_argument("--ffmpeg", action="store_true", help="下载 ffmpeg")
    parser.add_argument("--redis", action="store_true", help="下载/安装 Redis")
    parser.add_argument("--embedding", action="store_true", help="下载向量模型 (BAAI/bge-small-zh)")
    parser.add_argument("--all", action="store_true", help="下载全部依赖（ffmpeg + Redis + 向量模型）")
    args = parser.parse_args()

    want_ffmpeg = args.ffmpeg or args.all
    want_redis = args.redis or args.all
    want_embedding = args.embedding or args.all

    if not any([want_ffmpeg, want_redis, want_embedding]):
        parser.print_help()
        print("\n提示: Live2D 模型已内置在仓库中 (digital_human/static/model/)，无需下载。")
        return

    print()
    print("=" * 60)
    print("  景区导览 AI 数字人 — 依赖下载工具")
    print("=" * 60)
    print()
    print("待下载:")
    print(f"  ffmpeg:              {'[Y]' if want_ffmpeg else '[N]'}")
    print(f"  Redis:               {'[Y]' if want_redis else '[N]'}")
    print(f"  向量模型 (bge-small): {'[Y]' if want_embedding else '[N]'}")
    print(f"  Live2D 模型:          [内置]")
    print()

    results = {}  # 收集各步骤结果

    if want_ffmpeg:
        results["ffmpeg"] = download_ffmpeg(force=args.force)

    if want_redis:
        results["redis"] = download_redis(force=args.force)

    if want_embedding:
        results["embedding"] = download_huggingface_model(force=args.force)

    print()
    print("=" * 60)

    # 汇总失败项
    failed = [name for name, ok in results.items() if ok is False]
    if failed:
        print(f"!!  以下 {len(failed)} 项下载失败: {', '.join(failed)}")
        print("!!  请解决上述问题后重新执行对应命令。")
        print("=" * 60)
        sys.exit(1)
    else:
        print("全部就绪！")
        print("=" * 60)


if __name__ == "__main__":
    main()
