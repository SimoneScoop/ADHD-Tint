# -*- coding: utf-8 -*-
"""Windows Win32 底层能力封装（纯 ctypes，严格 64 位安全签名，零全局鼠标钩子）。

核心能力：
- Per-Monitor DPI v2 感知声明
- 全屏鼠标穿透（WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE）
- 截屏排己（WDA_EXCLUDEFROMCAPTURE）
- 极速纯平移（SWP_NOSIZE）+ 矩形区域裁切（SetWindowRgn），让固定高度毛玻璃精准遵守顶/底留白且零滞后
- 原生异步 Raw Input（RIDEV_INPUTSINK，只读旁路通知，绝不阻塞或卡死系统鼠标）
- 原生全局快捷键（RegisterHotKey / UnregisterHotKey，一键开关透卡）
"""

import ctypes
from ctypes import wintypes
import sys

IS_WINDOWS = sys.platform == "win32"

# 窗口样式与位置常量
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

SWP_NOSIZE = 0x0001
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010

WDA_EXCLUDEFROMCAPTURE = 0x00000011

WCA_ACCENT_POLICY = 19
ACCENT_DISABLED = 0
ACCENT_ENABLE_BLURBEHIND = 3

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
        return None, None
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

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

    user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.SetWindowDisplayAffinity.restype = wintypes.BOOL

    user32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HRGN, wintypes.BOOL]
    user32.SetWindowRgn.restype = ctypes.c_int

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

    if hasattr(user32, "SetWindowCompositionAttribute"):
        user32.SetWindowCompositionAttribute.argtypes = [
            wintypes.HWND,
            ctypes.POINTER(WINDOWCOMPOSITIONATTRIBDATA),
        ]
        user32.SetWindowCompositionAttribute.restype = wintypes.BOOL

    if hasattr(user32, "SetProcessDpiAwarenessContext"):
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL

    gdi32.CreateRectRgn.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    gdi32.CreateRectRgn.restype = wintypes.HRGN

    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteObject.restype = wintypes.BOOL

    return user32, gdi32


_USER32, _GDI32 = _setup_win32()


def enable_per_monitor_dpi():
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
    if not IS_WINDOWS or _USER32 is None or not hwnd:
        return False
    try:
        return bool(_USER32.SetWindowDisplayAffinity(wintypes.HWND(int(hwnd)), WDA_EXCLUDEFROMCAPTURE))
    except Exception:
        return False


def move_window_fast(hwnd, phys_x, phys_y):
    """仅平移窗口位置（SWP_NOSIZE），避免触发 DWM 毛玻璃表面重建。"""
    if not IS_WINDOWS or _USER32 is None or not hwnd:
        return False
    try:
        return bool(
            _USER32.SetWindowPos(
                wintypes.HWND(int(hwnd)),
                wintypes.HWND(0),
                int(phys_x),
                int(phys_y),
                0,
                0,
                SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
            )
        )
    except Exception:
        return False


def clip_window_rect(hwnd, left, top, right, bottom):
    """用 Win32 矩形 Region 极速裁切固定尺寸毛玻璃窗的可见区，精确保留顶部与底部留白。"""
    if not IS_WINDOWS or _USER32 is None or _GDI32 is None or not hwnd:
        return False
    try:
        hrgn = _GDI32.CreateRectRgn(int(left), int(top), int(right), int(bottom))
        if not hrgn:
            return False
        # SetWindowRgn 成功后系统接管 hrgn 所有权，失败时需手动释放防泄漏；bRedraw=True 确保拖动留白滑条即时刷新
        ok = _USER32.SetWindowRgn(wintypes.HWND(int(hwnd)), hrgn, True)
        if not ok:
            _GDI32.DeleteObject(hrgn)
        return bool(ok)
    except Exception:
        return False


def set_acrylic_blur(hwnd, enable=True, dark=False, alpha=140):
    """启用或关闭轻量级高速 DWM 实时毛玻璃（ACCENT_ENABLE_BLURBEHIND）。"""
    if not IS_WINDOWS or _USER32 is None or not hwnd:
        return
    if not hasattr(_USER32, "SetWindowCompositionAttribute"):
        return
    try:
        policy = ACCENT_POLICY()
        if enable:
            a = max(20, min(210, int(alpha)))
            r, g, b = (18, 22, 30) if dark else (240, 243, 248)
            policy.AccentState = ACCENT_ENABLE_BLURBEHIND
            policy.AccentFlags = 0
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
        return bool(
            _USER32.RegisterRawInputDevices(ctypes.byref(rid), 1, ctypes.sizeof(RAWINPUTDEVICE))
        )
    except Exception:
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
    """注册全局一键开/关透卡快捷键，依次尝试 Alt+T / Ctrl+Alt+T / Alt+Shift+T（避开显卡 Alt+R 冲突）。

    返回注册成功的快捷键展示文案（如 'Alt+T'），全部被占则返回 None。
    """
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
                return label
        except Exception:
            pass
    return None


def unregister_global_hotkey(hwnd, hotkey_id=1001):
    if not IS_WINDOWS or _USER32 is None or not hwnd:
        return
    try:
        _USER32.UnregisterHotKey(wintypes.HWND(int(hwnd)), int(hotkey_id))
    except Exception:
        pass
