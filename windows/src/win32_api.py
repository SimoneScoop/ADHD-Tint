# -*- coding: utf-8 -*-
"""Windows Win32 底层能力封装（纯 ctypes，严格 64 位安全签名，零全局鼠标钩子，零 SetWindowRgn 破坏毛玻璃）。

核心能力：
- Per-Monitor DPI v2 感知声明
- 全屏鼠标穿透（WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE）
- 真正 Windows 11 Acrylic 实时毛玻璃（ACCENT_ENABLE_ACRYLICBLURBEHIND=4，禁用 SetWindowRgn 防止退化纯色）
- 原子批量定位（BeginDeferWindowPos + DeferWindowPos + SWP_NOCOPYBITS | SWP_NOREDRAW），消除毛玻璃滞后并严守顶/底留白
- 原生异步 Raw Input（RIDEV_INPUTSINK，只读旁路通知，绝不阻塞鼠标）
- 原生全局快捷键（RegisterHotKey / UnregisterHotKey，默认 Alt+T）
"""

import ctypes
from ctypes import wintypes
import sys

from debug_log import log

IS_WINDOWS = sys.platform == "win32"


def get_windows_build():
    """返回 Windows Build 号（Win10 22H2=19045，Win11>=22000），非 Windows 返回 0。"""
    if not IS_WINDOWS:
        return 0
    try:
        return int(sys.getwindowsversion().build)
    except Exception:
        return 0


IS_WIN11 = get_windows_build() >= 22000

# 窗口样式与位置常量
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOREDRAW = 0x0008
SWP_NOACTIVATE = 0x0010
SWP_NOCOPYBITS = 0x0100

WCA_ACCENT_POLICY = 19
ACCENT_DISABLED = 0
ACCENT_ENABLE_BLURBEHIND = 3
ACCENT_ENABLE_ACRYLICBLURBEHIND = 4

# Windows 消息常量
WM_INPUT = 0x00FF
WM_HOTKEY = 0x0312

# Raw Input 常量
RID_INPUT = 0x10000003
RIDEV_INPUTSINK = 0x00000100
RIM_TYPEMOUSE = 0
RI_MOUSE_LEFT_BUTTON_DOWN = 0x0001
RI_MOUSE_LEFT_BUTTON_UP = 0x0002
RI_MOUSE_WHEEL = 0x0400

# 全局热键修饰键常量
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000

DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = ctypes.c_void_p(-4)


class ACCENT_POLICY(ctypes.Structure):
    _fields_ = [
        ("AccentState", ctypes.c_int),
        ("AccentFlags", ctypes.c_int),
        ("GradientColor", ctypes.c_uint32),
        ("AnimationId", ctypes.c_int),
    ]


class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
    _fields_ = [
        ("Attribute", ctypes.c_int),
        ("Data", ctypes.POINTER(ACCENT_POLICY)),
        ("SizeOfData", ctypes.c_size_t),
    ]


class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [
        ("usUsagePage", wintypes.USHORT),
        ("usUsage", wintypes.USHORT),
        ("dwFlags", wintypes.DWORD),
        ("hwndTarget", wintypes.HWND),
    ]


class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [
        ("dwType", wintypes.DWORD),
        ("dwSize", wintypes.DWORD),
        ("hDevice", wintypes.HANDLE),
        ("wParam", wintypes.WPARAM),
    ]


class _RAWMOUSE_BUTTONS(ctypes.Structure):
    _fields_ = [
        ("usButtonFlags", wintypes.USHORT),
        ("usButtonData", wintypes.USHORT),
    ]


class _RAWMOUSE_UNION(ctypes.Union):
    _fields_ = [
        ("ulButtons", wintypes.ULONG),
        ("s", _RAWMOUSE_BUTTONS),
    ]


class RAWMOUSE(ctypes.Structure):
    _fields_ = [
        ("usFlags", wintypes.USHORT),
        ("u", _RAWMOUSE_UNION),
        ("ulRawButtons", wintypes.ULONG),
        ("lLastX", wintypes.LONG),
        ("lLastY", wintypes.LONG),
        ("ulExtraInformation", wintypes.ULONG),
    ]


class RAWINPUT_MOUSE(ctypes.Structure):
    _fields_ = [
        ("header", RAWINPUTHEADER),
        ("mouse", RAWMOUSE),
    ]


def _setup_win32():
    if not IS_WINDOWS:
        return None
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = wintypes.LONG

    user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
    user32.SetWindowLongW.restype = wintypes.LONG

    user32.SetWindowPos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    user32.SetWindowPos.restype = wintypes.BOOL

    user32.BeginDeferWindowPos.argtypes = [ctypes.c_int]
    user32.BeginDeferWindowPos.restype = ctypes.c_void_p

    user32.DeferWindowPos.argtypes = [
        ctypes.c_void_p,
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    user32.DeferWindowPos.restype = ctypes.c_void_p

    user32.EndDeferWindowPos.argtypes = [ctypes.c_void_p]
    user32.EndDeferWindowPos.restype = wintypes.BOOL

    user32.RegisterRawInputDevices.argtypes = [
        ctypes.POINTER(RAWINPUTDEVICE),
        wintypes.UINT,
        wintypes.UINT,
    ]
    user32.RegisterRawInputDevices.restype = wintypes.BOOL

    user32.GetRawInputData.argtypes = [
        ctypes.c_void_p,
        wintypes.UINT,
        ctypes.c_void_p,
        ctypes.POINTER(wintypes.UINT),
        wintypes.UINT,
    ]
    user32.GetRawInputData.restype = wintypes.UINT

    user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    user32.RegisterHotKey.restype = wintypes.BOOL

    user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.UnregisterHotKey.restype = wintypes.BOOL

    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = wintypes.HWND

    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int

    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL

    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL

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


_USER32 = _setup_win32()
_DWMAPI = None
if IS_WINDOWS:
    try:
        _DWMAPI = ctypes.WinDLL("dwmapi", use_last_error=True)
        _DWMAPI.DwmFlush.argtypes = []
        _DWMAPI.DwmFlush.restype = ctypes.c_long
    except Exception:
        _DWMAPI = None

SW_HIDE = 0
SW_SHOWNOACTIVATE = 4


def enable_per_monitor_dpi():
    if not IS_WINDOWS or _USER32 is None:
        return
    try:
        if hasattr(_USER32, "SetProcessDpiAwarenessContext"):
            ok = bool(_USER32.SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2))
            log(f"DPI PerMonitorV2: ok={ok}")
            return
    except Exception as e:
        log(f"DPI PerMonitorV2 exception: {e}", level="WARN")
    try:
        shcore = ctypes.WinDLL("shcore", use_last_error=True)
        shcore.SetProcessDpiAwareness.argtypes = [ctypes.c_int]
        shcore.SetProcessDpiAwareness.restype = ctypes.c_long
        hr = shcore.SetProcessDpiAwareness(2)
        log(f"DPI shcore fallback hr={hr}")
    except Exception as e:
        log(f"DPI shcore fallback exception: {e}", level="WARN")


def make_window_click_through(hwnd):
    if not IS_WINDOWS or _USER32 is None or not hwnd:
        return False
    try:
        h = wintypes.HWND(int(hwnd))
        ex_style = _USER32.GetWindowLongW(h, GWL_EXSTYLE)
        new_style = ex_style | WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        if new_style != ex_style:
            _USER32.SetWindowLongW(h, GWL_EXSTYLE, new_style)
        return True
    except Exception as e:
        log(f"make_window_click_through error: {e}", level="WARN")
        return False


def defer_window_rects(rects):
    """原子批量定位并缩放窗口 [(hwnd, x, y, w, h), ...]，同步提交消除毛玻璃分离漂移。"""
    if not IS_WINDOWS or _USER32 is None or not rects:
        return False
    try:
        flags = SWP_NOZORDER | SWP_NOACTIVATE | SWP_NOCOPYBITS
        hdwp = _USER32.BeginDeferWindowPos(len(rects))
        if not hdwp:
            for hwnd, x, y, w, h in rects:
                _USER32.SetWindowPos(
                    wintypes.HWND(int(hwnd)), wintypes.HWND(0),
                    int(x), int(y), max(1, int(w)), max(1, int(h)), flags
                )
            return True
        for hwnd, x, y, w, h in rects:
            hdwp = _USER32.DeferWindowPos(
                hdwp,
                wintypes.HWND(int(hwnd)),
                wintypes.HWND(0),
                int(x),
                int(y),
                max(1, int(w)),
                max(1, int(h)),
                flags,
            )
            if not hdwp:
                return False
        return bool(_USER32.EndDeferWindowPos(hdwp))
    except Exception as e:
        log(f"defer_window_rects error: {e}", level="WARN")
        return False


def set_acrylic_blur(hwnd, enable=True, dark=False, alpha=88):
    """按系统版本智能启用零漂移真毛玻璃（Win10 用 BLURBEHIND=3 彻底告别拖拽漂移；Win11 用 ACRYLICBLURBEHIND=4）。

    说明：
    - Windows 10 (Build < 22000, 如 19045) 上 ACCENT_ENABLE_ACRYLICBLURBEHIND(4) 存在系统级
      Move/Resize 同步阻塞 Bug，鼠标移动时会导致毛玻璃严重上下漂移浮动；切换为 ACCENT_ENABLE_BLURBEHIND(3)
      即可获得 GPU 60fps 零滞后实时高斯磨砂，再由窗口自身叠柔和雾色精准控制浓淡。
    - Windows 11 (Build >= 22000) 使用 ACCENT_ENABLE_ACRYLICBLURBEHIND(4) + 低透明雾色。
    - 绝不配合 SetWindowRgn，确保 Win10/Win11 均呈现真实毛玻璃虚化而非纯色覆盖。
    """
    if not IS_WINDOWS or _USER32 is None or not hwnd:
        return False
    if not hasattr(_USER32, "SetWindowCompositionAttribute"):
        log("SetWindowCompositionAttribute unavailable", level="WARN")
        return False
    try:
        policy = ACCENT_POLICY()
        if enable:
            if IS_WIN11:
                a = max(16, min(125, int(alpha)))
                r, g, b = (20, 22, 28) if dark else (244, 242, 238)
                policy.AccentState = ACCENT_ENABLE_ACRYLICBLURBEHIND
                policy.AccentFlags = 2
                policy.GradientColor = (a << 24) | (b << 16) | (g << 8) | r
            else:
                # Windows 10: GPU 零延迟实时 BLURBEHIND（雾面色调与浓淡由窗口 paintEvent 零延迟绘制）
                policy.AccentState = ACCENT_ENABLE_BLURBEHIND
                policy.AccentFlags = 0
                policy.GradientColor = 0
        else:
            policy.AccentState = ACCENT_DISABLED
            policy.AccentFlags = 0
            policy.GradientColor = 0

        data = WINDOWCOMPOSITIONATTRIBDATA()
        data.Attribute = WCA_ACCENT_POLICY
        data.Data = ctypes.pointer(policy)
        data.SizeOfData = ctypes.sizeof(policy)
        ok = bool(_USER32.SetWindowCompositionAttribute(wintypes.HWND(int(hwnd)), ctypes.byref(data)))
        log(
            f"set_blur(win11={IS_WIN11}) hwnd={int(hwnd)} state={policy.AccentState} "
            f"enable={enable} dark={dark} alpha={alpha if enable else 0} grad=0x{policy.GradientColor:08X} ok={ok}"
        )
        return ok
    except Exception as e:
        log(f"set_acrylic_blur error: {e}", level="ERROR")
        return False


def register_raw_mouse_input(hwnd):
    """向指定窗口注册异步只读鼠标 Raw Input（不拦截、不钩子、绝不卡死鼠标）。"""
    if not IS_WINDOWS or _USER32 is None or not hwnd:
        return False
    try:
        rid = RAWINPUTDEVICE()
        rid.usUsagePage = 0x01  # Generic Desktop Controls
        rid.usUsage = 0x02      # Mouse
        rid.dwFlags = RIDEV_INPUTSINK
        rid.hwndTarget = wintypes.HWND(int(hwnd))
        ok = bool(_USER32.RegisterRawInputDevices(ctypes.byref(rid), 1, ctypes.sizeof(RAWINPUTDEVICE)))
        err = ctypes.get_last_error() if not ok else 0
        log(f"register_raw_mouse_input hwnd={int(hwnd)} ok={ok} last_err={err}")
        return ok
    except Exception as e:
        log(f"register_raw_mouse_input error: {e}", level="ERROR")
        return False


def parse_raw_mouse_event(lparam):
    """解析 WM_INPUT 的 lParam，返回 (wheel_delta, btn_flags) 或 None。"""
    if not IS_WINDOWS or _USER32 is None or not lparam:
        return None
    try:
        ri = RAWINPUT_MOUSE()
        size = wintypes.UINT(ctypes.sizeof(ri))
        res = _USER32.GetRawInputData(
            ctypes.c_void_p(int(lparam)),
            RID_INPUT,
            ctypes.byref(ri),
            ctypes.byref(size),
            ctypes.sizeof(RAWINPUTHEADER),
        )
        if res == 0xFFFFFFFF or ri.header.dwType != RIM_TYPEMOUSE:
            return None
        flags = int(ri.mouse.u.s.usButtonFlags)
        wheel = 0
        if flags & RI_MOUSE_WHEEL:
            wheel = int(ctypes.c_short(ri.mouse.u.s.usButtonData).value)
        return (wheel, flags)
    except Exception:
        return None


def register_global_toggle_hotkey(hwnd, hotkey_id=1001):
    """注册全局一键开/关透卡快捷键，依次尝试 Alt+T / Ctrl+Alt+T / Alt+Shift+T。"""
    if not IS_WINDOWS or _USER32 is None or not hwnd:
        return None
    candidates = [
        (MOD_ALT | MOD_NOREPEAT, ord("T"), "Alt+T"),
        (MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("T"), "Ctrl+Alt+T"),
        (MOD_ALT | MOD_SHIFT | MOD_NOREPEAT, ord("T"), "Alt+Shift+T"),
    ]
    h = wintypes.HWND(int(hwnd))
    for mods, vk, label in candidates:
        try:
            if _USER32.RegisterHotKey(h, int(hotkey_id), mods, vk):
                log(f"register_global_toggle_hotkey hwnd={int(hwnd)} ok={label}")
                return label
        except Exception:
            pass
    log(f"register_global_toggle_hotkey hwnd={int(hwnd)} all candidates failed", level="WARN")
    return None


def unregister_global_hotkey(hwnd, hotkey_id=1001):
    if not IS_WINDOWS or _USER32 is None or not hwnd:
        return
    try:
        _USER32.UnregisterHotKey(wintypes.HWND(int(hwnd)), int(hotkey_id))
    except Exception:
        pass


def get_foreground_window_sig():
    """轻量获取当前前台窗口标识 (hwnd, title, rect)，用于在切换窗口/标签时自动刷新毛玻璃背景。"""
    if not IS_WINDOWS or _USER32 is None:
        return None
    try:
        hwnd = _USER32.GetForegroundWindow()
        if not hwnd:
            return None
        buf = ctypes.create_unicode_buffer(128)
        _USER32.GetWindowTextW(hwnd, buf, 128)
        rc = wintypes.RECT()
        _USER32.GetWindowRect(hwnd, ctypes.byref(rc))
        return (int(hwnd), buf.value, (int(rc.left), int(rc.top), int(rc.right), int(rc.bottom)))
    except Exception:
        return None


def set_window_visible_noactivate(hwnd, visible):
    """通过 Win32 ShowWindow(SW_HIDE / SW_SHOWNOACTIVATE) 无感切换可见性，不丢样式、不抢焦点。"""
    if not IS_WINDOWS or _USER32 is None or not hwnd:
        return False
    try:
        _USER32.ShowWindow(wintypes.HWND(int(hwnd)), SW_SHOWNOACTIVATE if visible else SW_HIDE)
        return True
    except Exception:
        return False


def dwm_flush():
    """等待 Windows DWM 完成当前帧合成，确保隐藏后截屏 100% 采集纯净底层桌面，绝不二次叠糊。"""
    if not IS_WINDOWS or _DWMAPI is None:
        return False
    try:
        _DWMAPI.DwmFlush()
        return True
    except Exception:
        return False
