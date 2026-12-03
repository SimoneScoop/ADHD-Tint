# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 开发与诊断日志模块（静默写入 %APPDATA%\\ADHD-Tint\\debug.log，支持一键打开）。"""

import datetime
import os
import platform
import sys
import traceback

APPDATA_ROOT = os.environ.get("APPDATA") or os.path.expanduser("~")
LOG_DIR = os.path.join(APPDATA_ROOT, "ADHD-Tint")
LOG_PATH = os.path.join(LOG_DIR, "debug.log")
MAX_LOG_BYTES = 2 * 1024 * 1024  # 超过 2MB 自动轮转

_initialized = False


def init_log():
    global _initialized
    if _initialized:
        return
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > MAX_LOG_BYTES:
            bak = LOG_PATH + ".1"
            try:
                if os.path.exists(bak):
                    os.remove(bak)
                os.replace(LOG_PATH, bak)
            except Exception:
                pass
        _initialized = True
        log("=" * 64)
        log(
            f"ADHD-Tint 启动 | OS={platform.platform()} | "
            f"Py={sys.version.split()[0]} | Frozen={getattr(sys, 'frozen', False)}"
        )
    except Exception:
        pass


def log(msg, level="INFO"):
    try:
        if not _initialized:
            init_log()
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        line = f"[{ts}] [{level}] {msg}\n"
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:
        pass


def log_exception(prefix, exc=None):
    if exc is None:
        tb = traceback.format_exc()
    else:
        tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    log(f"{prefix}:\n{tb.rstrip()}", level="ERROR")


def install_excepthook():
    def _hook(exc_type, exc_value, exc_tb):
        tb = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        log(f"未捕获异常:\n{tb.rstrip()}", level="FATAL")
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = _hook


def open_log_file():
    """在系统默认文本编辑器中打开 debug.log；若不存在则打开日志目录。"""
    try:
        if not _initialized:
            init_log()
        if sys.platform == "win32":
            if os.path.exists(LOG_PATH):
                os.startfile(LOG_PATH)
            else:
                os.startfile(LOG_DIR)
            return True
    except Exception as e:
        log(f"open_log_file failed: {e}", level="WARN")
    return False
