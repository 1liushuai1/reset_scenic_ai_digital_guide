#!/usr/bin/env python3
"""
三服务一键启动脚本 —— Django(8000) + Flask(5000) + Vue(3000)

用法:
    python start_all.py              # 启动全部
    python start_all.py --django-only
    python start_all.py -c my_config.json
"""

import os
import sys
import json
import time
import signal
import logging
import threading
import subprocess
from logging.handlers import RotatingFileHandler
from pathlib import Path

# ── 路径 ──────────────────────────────────────────────
SCRIPT_DIR   = Path(__file__).resolve().parent
CONFIG_PATH  = SCRIPT_DIR.parent / "config.json"
LOG_DIR      = SCRIPT_DIR / "logs"

# ── 终端颜色 (Windows 10+ / Linux / macOS 均支持) ──────
C = {
    "django":   "\033[92m",   # bright green
    "flask":    "\033[96m",   # bright cyan
    "frontend": "\033[95m",   # bright magenta
    "warn":     "\033[93m",
    "err":      "\033[91m",
    "dim":      "\033[2m",
    "bold":     "\033[1m",
    "rst":      "\033[0m",
}

# ── 全局 ──────────────────────────────────────────────
_shutdown    = threading.Event()
_processes   = []          # list[dict]


# ═══════════════════════════════════════════════════════
# 工具函数
# ═══════════════════════════════════════════════════════

def _tag(tag: str, text: str) -> str:
    """给文本套上颜色标签（tag 同服务 key）"""
    return f"{C.get(tag, '')}{text}{C['rst']}"


def _venv_python(venv_rel: str | None) -> str:
    """返回 venv 中 python 可执行文件的绝对路径；无 venv 时用当前解释器"""
    if not venv_rel:
        return sys.executable
    base = (SCRIPT_DIR / venv_rel).resolve()
    if sys.platform == "win32":
        return str(base / "Scripts" / "python.exe")
    return str(base / "bin" / "python")


def _build_cmd(cfg: dict) -> list[str]:
    """根据配置构造命令行"""
    cmd = list(cfg["command"])
    venv = cfg.get("venv")
    if venv and cmd[0].endswith(".py"):
        cmd = [_venv_python(venv)] + cmd
    elif venv and cmd[0] == "manage.py":
        cmd = [_venv_python(venv)] + cmd
    return cmd


# ═══════════════════════════════════════════════════════
# 输出流读取
# ═══════════════════════════════════════════════════════

def _stream_reader(pipe, tag: str, log_path: Path):
    """在线程中持续读取子进程 stdout，输出到控制台 + 日志文件（自动轮转）"""
    log_path.parent.mkdir(parents=True, exist_ok=True)

    # 为每个服务创建独立的 RotatingFileHandler（10MB/3个备份）
    logger_name = f"start_all.{tag}"
    logger = logging.getLogger(logger_name)
    logger.propagate = False
    logger.handlers.clear()
    handler = RotatingFileHandler(
        str(log_path), maxBytes=10 * 1024 * 1024, backupCount=3,
        encoding='utf-8', delay=False,
    )
    handler.setFormatter(logging.Formatter('[%(asctime)s] [%(name)s] %(message)s'))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

    prefix = _tag(tag, f"[{tag}]")
    for raw in iter(pipe.readline, ""):
        if _shutdown.is_set():
            break
        line = raw.rstrip("\n\r")
        if not line:
            continue
        print(f"{prefix} {line}")
        logger.info(line)


# ═══════════════════════════════════════════════════════
# 启动 / 停止
# ═══════════════════════════════════════════════════════

def launch(cfg: dict, key: str) -> subprocess.Popen | None:
    """启动一个服务，返回 Popen 对象"""
    name   = cfg["name"]
    cwd    = str((SCRIPT_DIR / cfg["cwd"]).resolve())
    cmd    = _build_cmd(cfg)
    port   = cfg.get("port", "-")
    log_fn = cfg.get("log", f"{key}.log")
    log_path = LOG_DIR / log_fn

    print(_tag("bold", f"  ⏳ {name} 启动中... (端口 {port})"))

    popen_kw = {
        "cwd": cwd,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "bufsize": 1,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if sys.platform == "win32":
        popen_kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP

    proc = subprocess.Popen(cmd, **popen_kw)

    t = threading.Thread(
        target=_stream_reader,
        args=(proc.stdout, key, log_path),
        daemon=True,
    )
    t.start()

    print(_tag("warn", f"  ✓ {name} 已启动 (PID={proc.pid})"))
    return proc


def stop_all():
    """优雅关闭所有子进程"""
    if _shutdown.is_set():
        return
    _shutdown.set()
    print(_tag("warn", "\n⏳ 正在关闭所有服务..."))

    for entry in reversed(_processes):
        proc = entry["proc"]
        try:
            if sys.platform == "win32":
                proc.terminate()
            else:
                proc.send_signal(signal.SIGINT)
        except OSError:
            pass

    deadline = time.time() + 10
    for entry in _processes:
        timeout = max(0.0, deadline - time.time())
        try:
            entry["proc"].wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            entry["proc"].kill()

    _processes.clear()
    print(_tag("warn", "✓ 所有服务已停止。\n"))


def _sig_handler(signum, frame):
    stop_all()
    sys.exit(0)


# ═══════════════════════════════════════════════════════
# 配置
# ═══════════════════════════════════════════════════════

def load_config(path: Path) -> dict:
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
            print(_tag("dim", f"📄 已加载配置: {path}"))
            return cfg
    print(_tag("warn", f"⚠ 未找到 {path}，使用内置默认配置"))
    return {
        "services": {
            "django": {
                "name": "Django 后端",
                "enabled": True,
                "cwd": "backend",
                "venv": "backend_venv",
                "command": ["manage.py", "runserver", "0.0.0.0:8000"],
                "port": 8000,
                "log": "django.log",
            },
            "flask": {
                "name": "Flask 数字人",
                "enabled": True,
                "cwd": "digital_human",
                "venv": "digital_human_venv",
                "command": ["app.py"],
                "port": 5000,
                "log": "flask.log",
            },
            "frontend": {
                "name": "Vue 前端",
                "enabled": True,
                "cwd": "admin_ui",
                "venv": None,
                "command": ["npm", "run", "dev"],
                "port": 3000,
                "log": "frontend.log",
            },
        }
    }


# ═══════════════════════════════════════════════════════
# 入口
# ═══════════════════════════════════════════════════════

def main():
    import argparse

    parser = argparse.ArgumentParser(description="一键启动 Django + Flask + Vue")
    parser.add_argument(
        "-c", "--config", default=str(CONFIG_PATH),
        help=f"配置文件路径 (默认: {CONFIG_PATH})",
    )
    parser.add_argument("--django-only", action="store_true")
    parser.add_argument("--flask-only", action="store_true")
    parser.add_argument("--frontend-only", action="store_true")
    args = parser.parse_args()

    config = load_config(Path(args.config))

    # 注册退出信号
    signal.signal(signal.SIGINT, _sig_handler)
    signal.signal(signal.SIGTERM, _sig_handler)

    # 横幅
    print()
    print(_tag("bold", "=" * 52))
    print(_tag("bold", "  🚀 Django :8000  |  Flask :5000  |  Vue :3000"))
    print(_tag("bold", "=" * 52))
    print()

    # 逐一启动
    for key, cfg in config["services"].items():
        if not cfg.get("enabled", True):
            print(_tag("dim", f"  ⊘ {cfg['name']} 已禁用，跳过"))
            continue
        # 单选模式
        if args.django_only and key != "django":
            continue
        if args.flask_only and key != "flask":
            continue
        if args.frontend_only and key != "frontend":
            continue

        try:
            proc = launch(cfg, key)
            _processes.append({"key": key, "name": cfg["name"], "proc": proc})
        except Exception as e:
            print(_tag("err", f"  ✗ 启动 {cfg['name']} 失败: {e}"))

    if not _processes:
        print(_tag("warn", "没有需要启动的服务，退出。"))
        return

    print()
    print(_tag("dim", "  按 Ctrl+C 停止所有服务..."))
    print(_tag("dim", f"  日志目录: {LOG_DIR}"))
    print()

    # 主循环：监控进程状态
    try:
        while not _shutdown.is_set():
            for entry in _processes[:]:
                ret = entry["proc"].poll()
                if ret is not None:
                    if ret != 0:
                        print(_tag("err",
                            f"⚠ {entry['name']} 异常退出 (code={ret})，"
                            f"查看日志: {LOG_DIR / config['services'][entry['key']].get('log', '')}"
                        ))
                    else:
                        print(_tag("dim", f"  ⊘ {entry['name']} 正常退出"))
                    _processes.remove(entry)
            if not _processes:
                print(_tag("warn", "所有服务均已退出。"))
                break
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        stop_all()


if __name__ == "__main__":
    main()
