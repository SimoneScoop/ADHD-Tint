# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 桌面版主入口（系统托盘常驻 + 1:1 视觉滚动同步 + 60fps 专注视窗）。"""

import os
import sys

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from win32_api import GlobalMouseActivityHook, enable_per_monitor_dpi

# 必须在 QApplication 初始化前声明 Per-Monitor DPI v2
enable_per_monitor_dpi()

from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QColor, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from config import I18N, load_config, save_config
from overlay import OverlayController
from panel import ControlPanel
from vision_sync import VisualScrollTracker


def create_brand_icon(active=True):
    """程序化绘制 64x64 高清黑底三色条品牌图标（与 macOS 与浏览器版完全一致）。"""
    S = 64
    pm = QPixmap(S, S)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    bg_a = 245 if active else 110
    painter.setBrush(QColor(24, 24, 27, bg_a))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(4, 4, S - 8, S - 8, 14, 14)

    bar_a = 255 if active else 130
    bars = [
        (16, 17, 32, QColor(110, 232, 184, bar_a)),
        (13, 29, 38, QColor(125, 212, 252, bar_a)),
        (19, 41, 26, QColor(252, 224, 71, bar_a)),
    ]
    for x, y, w, col in bars:
        painter.setBrush(col)
        painter.drawRoundedRect(x, y, w, 6, 3, 3)

    painter.end()
    return QIcon(pm)


class ActivityBridge(QObject):
    """将后台 Win32 鼠标钩子线程的事件安全桥接到 Qt 主线程。"""

    activity = Signal(str, int, int)


class ADHDTintWindowsApp:
    def __init__(self):
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
        self.qt_app = QApplication(sys.argv)
        self.qt_app.setQuitOnLastWindowClosed(False)
        self.qt_app.setWindowIcon(create_brand_icon(True))

        self.cfg = load_config()
        self.overlay = OverlayController(self.cfg)
        self.vision_tracker = VisualScrollTracker()
        self.panel = ControlPanel(self.cfg, self.on_config_changed)

        self._position_panel_initial()
        self._setup_tray()
        self._setup_activity_hook()
        self._setup_timer()

        self.qt_app.aboutToQuit.connect(self._cleanup)
        self.panel.show()
        self.panel.raise_()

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
        self.tray.setToolTip(self._t("app_name"))

        menu = QMenu()

        act_toggle = QAction(self._t("toggle_off") if enabled else self._t("toggle_on"), menu)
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
        self._tray_menu_ref = menu  # 保持引用防止被 GC

    def _on_tray_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self._show_panel()

    def _setup_activity_hook(self):
        self.bridge = ActivityBridge()
        self.bridge.activity.connect(self._on_global_activity)
        self.mouse_hook = GlobalMouseActivityHook(
            lambda kind, px, py: self.bridge.activity.emit(kind, px, py)
        )
        self.mouse_hook.start()

    def _on_global_activity(self, kind, phys_x, phys_y):
        if not self.cfg.get("enabled", True):
            return
        if self.cfg.get("mode", "stripes") != "stripes":
            return
        if not self.cfg.get("stripeScrollSync", True):
            return

        dpr = max(1.0, float(self.overlay.screen_dpr()))
        lx = float(phys_x) / dpr
        ly = float(phys_y) / dpr

        # 排除在控制面板上方滚动
        if self.panel.isVisible() and self.panel.frameGeometry().contains(int(lx), int(ly)):
            return
        if kind == "wheel" and not self.overlay.is_point_in_overlay(lx, ly):
            return

        self.vision_tracker.notify_activity(self.overlay, lx)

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
        if not self.cfg.get("enabled", True) or self.cfg.get("mode") != "stripes":
            self.vision_tracker.reset()
        self.overlay.refresh()
        if self.panel.isVisible():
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
        self.mouse_hook.stop()
        self.vision_tracker.close()

    def run(self):
        sys.exit(self.qt_app.exec())


if __name__ == "__main__":
    ADHDTintWindowsApp().run()
