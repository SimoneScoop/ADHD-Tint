# -*- coding: utf-8 -*-
"""Windows Win32 底层能力封装（纯 ctypes，严格 64 位安全签名，零全局鼠标钩子）。

涵盖：
- Per-Monitor DPI v2 感知声明
- 窗口鼠标穿透（WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE）
- 截屏自动排己（WDA_EXCLUDEFROMCAPTURE，Windows 10 2004+ & Win11）
- 原生 Acrylic 毛玻璃背景（SetWindowCompositionAttribute）
"""

import ctypes
from ctypes import wintypes
import sys

IS_WINDOWS = sys.platform == "win32"

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

WDA_NONE = 0x00000000
WDA_EXCLUDEFROMCAPTURE = 0x00000011

WCA_ACCENT_POLICY = 19
ACCENT_DISABLED = 0
ACCENT_ENABLE_ACRYLICBLURBEHIND = 4

DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = ctypes.c_void_p(-4)


class ACCENT_POLICY(ctypes.Structure):
    _fields_ = [
        ("AccentState", ctypes.c_int),
        ("AccentFlags", ctypes.c_int),
        ("GradientColor", ctypes.c_uint32),  # ABGR
        ("AnimationId", ctypes.c_int),
    ]


class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
    _fields_ = [
        ("Attribute", ctypes.c_int),
        ("Data", ctypes.POINTER(ACCENT_POLICY)),
        ("SizeOfData", ctypes.c_size_t),
    ]


def _setup_win32_prototypes():
    """显式声明 64 位安全的 Win32 API 参数与返回类型，防止句柄截断。"""
    if not IS_WINDOWS:
        return None
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = wintypes.LONG

    user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
    user32.SetWindowLongW.restype = wintypes.LONG

    user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.SetWindowDisplayAffinity.restype = wintypes.BOOL

    if hasattr(user32, "SetWindowCompositionAttribute"):
        user32.SetWindowCompositionAttribute.argtypes = [
            wintypes.HWND,
            ctypes.POINTER(WINDOWCOMPOSITIONATTRIBDATA),
        ]
        user32.SetWindowCompositionAttribute.restype = wintypes.BOOL

    if hasattr(user32, "SetProcessDpiAwarenessContext"):
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL

    return user32


_USER32 = _setup_win32_prototypes()


def enable_per_monitor_dpi():
    """在创建 QApplication 之前声明 Per-Monitor DPI v2，确保高分屏 1:1 坐标一致。"""
    if not IS_WINDOWS or _USER32 is None:
        return
    try:
        if hasattr(_USER32, "SetProcessDpiAwarenessContext"):
            _USER32.SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)
            return
    except Exception:
        pass
    try:
        shcore = ctypes.WinDLL("shcore", use_last_error=True)
        shcore.SetProcessDpiAwareness.argtypes = [ctypes.c_int]
        shcore.SetProcessDpiAwareness.restype = ctypes.c_long
        shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


def make_window_click_through(hwnd):
    """设置窗口为 100% 鼠标穿透、不抢焦点、不在 Alt+Tab/任务栏显示。"""
    if not IS_WINDOWS or _USER32 is None or not hwnd:
        return
    try:
        h = wintypes.HWND(int(hwnd))
        ex_style = _USER32.GetWindowLongW(h, GWL_EXSTYLE)
        ex_style |= WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        _USER32.SetWindowLongW(h, GWL_EXSTYLE, ex_style)
    except Exception:
        pass


def exclude_window_from_capture(hwnd):
    """令截屏 API 自动排除该窗口（透卡与控制面板均不干扰底层文档视觉追踪）。"""
    if not IS_WINDOWS or _USER32 is None or not hwnd:
        return False
    try:
        h = wintypes.HWND(int(hwnd))
        return bool(_USER32.SetWindowDisplayAffinity(h, WDA_EXCLUDEFROMCAPTURE))
    except Exception:
        return False


def set_acrylic_blur(hwnd, enable=True, dark=False, alpha=160):
    """为指定无边框窗口开启或关闭 Windows 原生 Acrylic 毛玻璃背景。"""
    if not IS_WINDOWS or _USER32 is None or not hwnd:
        return
    if not hasattr(_USER32, "SetWindowCompositionAttribute"):
        return
    try:
        policy = ACCENT_POLICY()
        if enable:
            a = max(24, min(230, int(alpha)))
            r, g, b = (18, 22, 30) if dark else (238, 241, 246)
            policy.AccentState = ACCENT_ENABLE_ACRYLICBLURBEHIND
            policy.AccentFlags = 2
            policy.GradientColor = (a << 24) | (b << 16) | (g << 8) | r
        else:
            policy.AccentState = ACCENT_DISABLED
            policy.AccentFlags = 0
            policy.GradientColor = 0

        data = WINDOWCOMPOSITIONATTRIBDATA()
        data.Attribute = WCA_ACCENT_POLICY
        data.Data = ctypes.pointer(policy)
        data.SizeOfData = ctypes.sizeof(policy)
        _USER32.SetWindowCompositionAttribute(wintypes.HWND(int(hwnd)), ctypes.byref(data))
    except Exception:
        pass
