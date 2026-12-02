# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 桌面版主入口（系统托盘 + 原生全局热键 + 异步 Raw Input 2D 视觉同步 + 60fps 专注视窗）。"""

import ctypes
from ctypes import wintypes
import os
import sys
import time

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from win32_api import (
    IS_WINDOWS,
    RI_MOUSE_LEFT_BUTTON_DOWN,
    RI_MOUSE_LEFT_BUTTON_UP,
    WM_HOTKEY,
    WM_INPUT,
    enable_per_monitor_dpi,
    parse_raw_mouse_event,
    register_global_toggle_hotkey,
    register_raw_mouse_input,
    unregister_global_hotkey,
)

# 必须在 QApplication 初始化前声明 Per-Monitor DPI v2
enable_per_monitor_dpi()

from PySide6.QtCore import QAbstractNativeEventFilter, QTimer, Qt
from PySide6.QtGui import QAction, QColor, QCursor, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from config import I18N, load_config, save_config
from overlay import OverlayController
from panel import ControlPanel
from vision_sync import VisualScrollTracker

GLOBAL_HOTKEY_ID = 1001


class Win32NativeEventFilter(QAbstractNativeEventFilter):
    """拦截隐藏消息窗收到的原生 WM_HOTKEY（一键开关）与异步只读 WM_INPUT（鼠标滚轮唤醒）。"""

    def __init__(self, should_track_scroll, on_hotkey, on_raw_scroll):
        super().__init__()
        self._should_track_scroll = should_track_scroll
        self._on_hotkey = on_hotkey
        self._on_raw_scroll = on_raw_scroll
        self._left_down = False
        self._last_drag_notify = 0.0

    def reset_state(self):
        self._left_down = False
        self._last_drag_notify = 0.0

    def nativeEventFilter(self, eventType, message):
        if not IS_WINDOWS:
            return False, 0
        try:
            if bytes(eventType) != b"windows_generic_MSG":
                return False, 0
            msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
            if msg.message == WM_HOTKEY and int(msg.wParam) == GLOBAL_HOTKEY_ID:
                self._on_hotkey()
                return True, 0

            if msg.message == WM_INPUT:
                if not self._should_track_scroll():
                    return False, 0
                parsed = parse_raw_mouse_event(msg.lParam)
                if parsed is not None:
                    wheel, flags = parsed
                    if flags & RI_MOUSE_LEFT_BUTTON_DOWN:
                        self._left_down = True
                    if flags & RI_MOUSE_LEFT_BUTTON_UP:
                        self._left_down = False

                    if wheel != 0:
                        self._on_raw_scroll(wheel)
                    elif self._left_down:
                        now = time.monotonic()
                        if now - self._last_drag_notify >= 0.06:
                            self._last_drag_notify = now
                            self._on_raw_scroll(0)
        except Exception:
            pass
        return False, 0


def create_brand_icon(active=True):
    """程序化绘制 64x64 品牌图标：开启为白底三色条，暂停为纯白圆角块内三道透明镂空。"""
    S = 64
    pm = QPixmap(S, S)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    if active:
        painter.setBrush(QColor(255, 255, 255, 255))
        painter.setPen(QColor(24, 28, 40, 42))
        painter.drawRoundedRect(4, 4, S - 8, S - 8, 13, 13)

        bars = [
            (11, 15, 31, QColor(217, 107, 56)),
            (11, 28, 42, QColor(229, 175, 55)),
            (11, 40, 29, QColor(126, 154, 122)),
        ]
        painter.setPen(Qt.PenStyle.NoPen)
        for x, y, w, col in bars:
            painter.setBrush(col)
            painter.drawRoundedRect(x, y, w, 9, 4.5, 4.5)
    else:
        painter.setBrush(QColor(255, 255, 255, 245))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(4, 4, S - 8, S - 8, 13, 13)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        for x, y, w in [(11, 15, 31), (11, 28, 42), (11, 40, 29)]:
            painter.drawRoundedRect(x, y, w, 9, 4.5, 4.5)

    painter.end()
    return QIcon(pm)


class ADHDTintWindowsApp:
    def __init__(self):
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
        self.qt_app = QApplication(sys.argv)
        self.qt_app.setQuitOnLastWindowClosed(False)
        self.qt_app.setWindowIcon(create_brand_icon(True))

        self.cfg = load_config()
        self._last_mode = self.cfg.get("mode", "stripes")
        self._last_enabled = bool(self.cfg.get("enabled", True))

        self.overlay = OverlayController(self.cfg)
        self.vision_tracker = VisualScrollTracker()
        self.panel = ControlPanel(self.cfg, self.on_config_changed)

        self._msg_win = QWidget()
        self._msg_hwnd = int(self._msg_win.winId())
        self._hotkey_label = None
        self._native_filter = None

        self._setup_native_events()
        self._position_panel_initial()
        self._setup_tray()
        self._setup_timer()

        self.qt_app.aboutToQuit.connect(self._cleanup)
        self.panel.show()
        self.panel.raise_()

    def _setup_native_events(self):
        if not IS_WINDOWS:
            return
        self._native_filter = Win32NativeEventFilter(
            should_track_scroll=self._should_track_scroll,
            on_hotkey=self._on_global_hotkey,
            on_raw_scroll=self._on_raw_scroll,
        )
        self.qt_app.installNativeEventFilter(self._native_filter)
        register_raw_mouse_input(self._msg_hwnd)
        self._hotkey_label = register_global_toggle_hotkey(self._msg_hwnd, GLOBAL_HOTKEY_ID)
        if self._hotkey_label:
            self.panel.set_hotkey_label(self._hotkey_label)

    def _should_track_scroll(self):
        return (
            bool(self.cfg.get("enabled", True))
            and self.cfg.get("mode", "stripes") == "stripes"
            and bool(self.cfg.get("stripeScrollSync", True))
        )

    def _on_global_hotkey(self):
        self._menu_toggle_overlay()

    def _on_raw_scroll(self, wheel_delta):
        if not self._should_track_scroll():
            return
        pt = QCursor.pos()
        if self.panel.isVisible() and self.panel.frameGeometry().contains(pt):
            return
        if wheel_delta != 0 and not self.overlay.is_point_in_overlay(pt.x(), pt.y()):
            return
        self.vision_tracker.notify_scroll(self.overlay, pt.x(), wheel_delta=wheel_delta)

    def _t(self, key):
        lang = self.cfg.get("lang", "zh")
        return I18N.get(lang, I18N["zh"]).get(key, key)

    def _position_panel_initial(self):
        screen = QGuiApplication.primaryScreen()
        if not screen:
            return
        avail = screen.availableGeometry()
        self.panel.adjustSize()
        px = avail.right() - self.panel.width() - 24
        py = avail.top() + 28
        self.panel.move(max(avail.left() + 10, px), max(avail.top() + 10, py))

    def _setup_tray(self):
        self.tray = QSystemTrayIcon(create_brand_icon(bool(self.cfg.get("enabled", True))), self.qt_app)
        self.tray.activated.connect(self._on_tray_activated)
        self._rebuild_tray_menu()
        self.tray.show()

    def _rebuild_tray_menu(self):
        enabled = bool(self.cfg.get("enabled", True))
        mode = self.cfg.get("mode", "stripes")
        self.tray.setIcon(create_brand_icon(enabled))
        tip = self._t("app_name")
        if self._hotkey_label:
            tip = f"{tip} ({self._hotkey_label})"
        self.tray.setToolTip(tip)

        menu = QMenu()

        toggle_label = self._t("toggle_off") if enabled else self._t("toggle_on")
        if self._hotkey_label:
            toggle_label = f"{toggle_label} ({self._hotkey_label})"
        act_toggle = QAction(toggle_label, menu)
        act_toggle.triggered.connect(self._menu_toggle_overlay)
        menu.addAction(act_toggle)

        menu.addSeparator()

        act_stripes = QAction(self._t("mode_stripes"), menu)
        act_stripes.setCheckable(True)
        act_stripes.setChecked(enabled and mode == "stripes")
        act_stripes.triggered.connect(lambda: self._menu_switch_mode("stripes"))
        menu.addAction(act_stripes)

        act_window = QAction(self._t("mode_window"), menu)
        act_window.setCheckable(True)
        act_window.setChecked(enabled and mode == "window")
        act_window.triggered.connect(lambda: self._menu_switch_mode("window"))
        menu.addAction(act_window)

        menu.addSeparator()

        act_lock = QAction(self._t("menu_lock_window"), menu)
        act_lock.triggered.connect(self._menu_toggle_lock)
        menu.addAction(act_lock)

        act_panel = QAction(self._t("menu_show_panel"), menu)
        act_panel.triggered.connect(self._show_panel)
        menu.addAction(act_panel)

        menu.addSeparator()

        act_quit = QAction(self._t("menu_quit"), menu)
        act_quit.triggered.connect(self.qt_app.quit)
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)
        self._tray_menu_ref = menu

    def _on_tray_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._show_panel()

    def _setup_timer(self):
        self.timer = QTimer(self.qt_app)
        self.timer.setInterval(16)  # ~60fps
        self.timer.timeout.connect(self._on_tick)
        self.timer.start()

    def _on_tick(self):
        if not self.cfg.get("enabled", True):
            return
        mode = self.cfg.get("mode", "stripes")
        if mode == "window":
            self.overlay.update_mouse_y()
        elif mode == "stripes" and self.cfg.get("stripeScrollSync", True):
            new_phase = self.vision_tracker.tick(self.overlay)
            if new_phase is not None:
                self.overlay.set_scroll_phase(new_phase)

    def on_config_changed(self):
        save_config(self.cfg)
        cur_mode = self.cfg.get("mode", "stripes")
        cur_enabled = bool(self.cfg.get("enabled", True))
        state_switched = (cur_mode != self._last_mode) or (cur_enabled != self._last_enabled)

        if state_switched or not cur_enabled or cur_mode != "stripes" or not self.cfg.get("stripeScrollSync", True):
            self.vision_tracker.reset(with_cooldown=True)
            if self._native_filter is not None:
                self._native_filter.reset_state()

        self._last_mode = cur_mode
        self._last_enabled = cur_enabled

        self.overlay.refresh()
        if state_switched and self.panel.isVisible():
            self.panel.raise_()
        self._rebuild_tray_menu()

    def _menu_toggle_overlay(self):
        self.cfg["enabled"] = not bool(self.cfg.get("enabled", True))
        self.panel.sync_ui()
        self.on_config_changed()

    def _menu_switch_mode(self, mode):
        self.cfg["mode"] = mode
        self.cfg["enabled"] = True
        self.panel.sync_ui()
        self.on_config_changed()

    def _menu_toggle_lock(self):
        self.cfg["mode"] = "window"
        self.cfg["enabled"] = True
        self.cfg["windowLocked"] = not bool(self.cfg.get("windowLocked", False))
        self.panel.sync_ui()
        self.on_config_changed()

    def _show_panel(self):
        self.panel.sync_ui()
        self.panel.show()
        self.panel.raise_()
        self.panel.activateWindow()

    def _cleanup(self):
        if self._native_filter is not None:
            try:
                self.qt_app.removeNativeEventFilter(self._native_filter)
            except Exception:
                pass
        if IS_WINDOWS:
            unregister_global_hotkey(self._msg_hwnd, GLOBAL_HOTKEY_ID)
        self.vision_tracker.close()

    def run(self):
        sys.exit(self.qt_app.exec())


if __name__ == "__main__":
    ADHDTintWindowsApp().run()
