# -*- coding: utf-8 -*-
"""Windows Win32 底层能力封装（纯 ctypes，无需 C 编译器）。

涵盖：
- Per-Monitor DPI v2 感知声明
- 窗口鼠标穿透（WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE）
- 截屏自动排己（WDA_EXCLUDEFROMCAPTURE，Windows 10 2004+ & Win11）
- 原生 Acrylic 毛玻璃背景（SetWindowCompositionAttribute）
- 轻量级低级全局鼠标钩子（WH_MOUSE_LL，仅监测滚轮与拖拽滚动条以唤醒视觉同步）
"""

import ctypes
from ctypes import wintypes
import sys
import threading

IS_WINDOWS = sys.platform == "win32"

# Win32 常量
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
ACCENT_ENABLE_BLURBEHIND = 3
ACCENT_ENABLE_ACRYLICBLURBEHIND = 4

WH_MOUSE_LL = 14
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_MOUSEWHEEL = 0x020A
WM_QUIT = 0x0012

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


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt", POINT),
        ("mouseData", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
        ("time", ctypes.c_uint32),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


def enable_per_monitor_dpi():
    """在创建 QApplication 之前声明 Per-Monitor DPI v2，确保高分屏 1:1 坐标一致。"""
    if not IS_WINDOWS:
        return
    try:
        user32 = ctypes.windll.user32
        user32.SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2)
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass


def make_window_click_through(hwnd):
    """设置窗口为 100% 鼠标穿透、不抢焦点、不在 Alt+Tab/任务栏显示。"""
    if not IS_WINDOWS or not hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        ex_style = user32.GetWindowLongW(int(hwnd), GWL_EXSTYLE)
        ex_style |= WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        user32.SetWindowLongW(int(hwnd), GWL_EXSTYLE, ex_style)
    except Exception:
        pass


def exclude_window_from_capture(hwnd):
    """令截屏 API 自动排除该窗口（透卡与控制面板均不干扰底层文档视觉追踪）。"""
    if not IS_WINDOWS or not hwnd:
        return False
    try:
        ok = ctypes.windll.user32.SetWindowDisplayAffinity(int(hwnd), WDA_EXCLUDEFROMCAPTURE)
        return bool(ok)
    except Exception:
        return False


def set_acrylic_blur(hwnd, enable=True, dark=False, alpha=160):
    """为指定无边框窗口开启或关闭 Windows 原生 Acrylic 毛玻璃背景。"""
    if not IS_WINDOWS or not hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        set_wca = user32.SetWindowCompositionAttribute
        policy = ACCENT_POLICY()
        if enable:
            # Acrylic 需要非零 alpha 的 ABGR 柔和底色
            a = max(24, min(230, int(alpha)))
            if dark:
                r, g, b = 18, 22, 30
            else:
                r, g, b = 238, 241, 246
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
        set_wca(int(hwnd), ctypes.byref(data))
    except Exception:
        pass


class GlobalMouseActivityHook:
    """后台轻量低级鼠标钩子：仅检测滚轮与左键拖动事件并回调，绝不阻塞系统鼠标。"""

    def __init__(self, on_activity):
        self.on_activity = on_activity
        self._thread = None
        self._thread_id = None
        self._running = False
        self._left_down = False
        self._hook = None
        self._proc_ref = None

    def start(self):
        if not IS_WINDOWS or self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, name="ADHDTintMouseHook", daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if IS_WINDOWS and self._thread_id:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            except Exception:
                pass

    def _run(self):
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = kernel32.GetCurrentThreadId()

        HOOKPROC = ctypes.WINFUNCTYPE(
            ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM
        )

        def _callback(nCode, wParam, lParam):
            if nCode >= 0:
                if wParam == WM_MOUSEWHEEL:
                    try:
                        info = ctypes.cast(lParam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                        self.on_activity("wheel", int(info.pt.x), int(info.pt.y))
                    except Exception:
                        pass
                elif wParam == WM_LBUTTONDOWN:
                    self._left_down = True
                elif wParam == WM_LBUTTONUP:
                    self._left_down = False
                elif wParam == WM_MOUSEMOVE and self._left_down:
                    try:
                        info = ctypes.cast(lParam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                        self.on_activity("drag", int(info.pt.x), int(info.pt.y))
                    except Exception:
                        pass
            return user32.CallNextHookEx(self._hook, nCode, wParam, lParam)

        self._proc_ref = HOOKPROC(_callback)
        self._hook = user32.SetWindowsHookExW(WH_MOUSE_LL, self._proc_ref, 0, 0)
        if not self._hook:
            self._running = False
            return

        msg = wintypes.MSG()
        while self._running and user32.GetMessageW(ctypes.byref(msg), 0, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        if self._hook:
            user32.UnhookWindowsHookEx(self._hook)
            self._hook = None
