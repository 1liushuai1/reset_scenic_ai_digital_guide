"""
下载 Live2D 模型文件（从阿里云 OSS 公共读桶）

用法:
    python download_models.py

第一次运行前，先修改下面的 OSS_BASE_URL 为你的桶地址。
脚本会自动下载 manifest.json（文件清单），然后逐个下载模型文件。
已存在的文件会自动跳过，支持断点续传。
"""
import os
import json
import urllib.request
import urllib.parse
import urllib.error
import sys
import time
import argparse

# ============================================================
# 这里改成你自己的 OSS 公共读地址
# 格式: https://<bucket>.oss-<region>.aliyuncs.com/digital_human/static/model
# ============================================================
OSS_BASE_URL = "https://live2d-model-ceshi.oss-cn-wuhan-lr.aliyuncs.com/model"

# 模型下载到哪个目录（相对于脚本所在目录）
TARGET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "digital_human", "static", "model")

# ============================================================

def download_file(url, dest_path, expected_size=None):
    """下载单个文件，显示进度条"""
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)

    # 检查是否已存在
    if os.path.exists(dest_path):
        actual_size = os.path.getsize(dest_path)
        if expected_size and actual_size == expected_size:
            print(f"  [跳过] {os.path.basename(dest_path)} (已存在)")
            return True
        elif not expected_size:
            print(f"  [跳过] {os.path.basename(dest_path)} (已存在)")
            return True
        else:
            print(f"  [覆盖] {os.path.basename(dest_path)} (大小不匹配)")

    # URL 编码（处理空格等特殊字符）
    encoded_url = urllib.parse.quote(url, safe=":/?=&")

    max_retries = 3
    for attempt in range(max_retries):
        try:
            req = urllib.request.Request(encoded_url)
            req.add_header("User-Agent", "Live2D-Model-Downloader/1.0")
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = resp.read()
                with open(dest_path, "wb") as f:
                    f.write(data)
            return True
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"    重试 {attempt + 2}/{max_retries}...")
                time.sleep(1)
            else:
                print(f"  [失败] {os.path.basename(dest_path)}: {e}")
                return False
    return False


def main():
    parser = argparse.ArgumentParser(description="下载 Live2D 模型文件")
    parser.add_argument("--url", help="OSS 公共读地址（覆盖脚本中的默认值）")
    parser.add_argument("--force", action="store_true", help="强制重新下载所有文件")
    args = parser.parse_args()

    base_url = (args.url or OSS_BASE_URL).rstrip("/")

    if "<你的bucket>" in base_url:
        print("❌ 请先修改脚本中的 OSS_BASE_URL 为你的 OSS 桶地址")
        print("   或通过 --url 参数传入，例如：")
        print('   python download_models.py --url "https://my-bucket.oss-cn-hangzhou.aliyuncs.com/digital_human/static/model"')
        sys.exit(1)

    print("=" * 60)
    print("Live2D 模型下载工具")
    print(f"OSS 地址: {base_url}")
    print(f"目标目录: {TARGET_DIR}")
    print("=" * 60)

    # 1. 下载 manifest.json
    manifest_url = f"{base_url}/manifest.json"
    print(f"\n[1/2] 获取文件清单: {manifest_url}")
    try:
        req = urllib.request.Request(urllib.parse.quote(manifest_url, safe=":/?=&"))
        req.add_header("User-Agent", "Live2D-Model-Downloader/1.0")
        with urllib.request.urlopen(req, timeout=15) as resp:
            manifest = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"❌ 下载 manifest.json 失败: {e}")
        print("   请确保 manifest.json 已经上传到 OSS 桶中")
        sys.exit(1)

    files = manifest["files"]
    total_size = sum(f["size"] for f in files)
    print(f"   共 {len(files)} 个文件, 总计 {total_size / 1024 / 1024:.1f} MB")

    # 2. 逐个下载
    print(f"\n[2/2] 下载模型文件...")
    success = 0
    skipped = 0
    failed = 0
    downloaded_size = 0
    start = time.time()

    for i, f in enumerate(files):
        name = f["path"]
        size = f["size"]
        file_url = f"{base_url}/{name}"
        dest = os.path.join(TARGET_DIR, name.replace("/", os.sep))

        # 检查跳过
        if not args.force and os.path.exists(dest) and os.path.getsize(dest) == size:
            skipped += 1
            downloaded_size += size
            continue

        # 进度
        prefix = f"[{i+1}/{len(files)}]"
        desc = name if len(name) <= 40 else "..." + name[-37:]

        if download_file(file_url, dest, expected_size=size):
            success += 1
            downloaded_size += size
        else:
            failed += 1

        # 每10个文件打印汇总
        if (i + 1) % 10 == 0:
            pct = (i + 1) / len(files) * 100
            elapsed = time.time() - start
            mb = downloaded_size / 1024 / 1024
            speed = mb / elapsed if elapsed > 0 else 0
            print(f"  进度: {i+1}/{len(files)} ({pct:.0f}%) | {mb:.1f}MB | {speed:.1f}MB/s")

    elapsed = time.time() - start
    print(f"\n{'='*60}")
    print(f"完成! 耗时 {elapsed:.1f}s")
    print(f"  下载: {success} | 跳过: {skipped} | 失败: {failed}")
    print(f"  总计: {downloaded_size / 1024 / 1024:.1f} MB")
    print(f"  路径: {TARGET_DIR}")

    if failed > 0:
        print(f"\n⚠️  {failed} 个文件下载失败，重新运行脚本可断点续传。")


if __name__ == "__main__":
    main()
