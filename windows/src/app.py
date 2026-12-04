# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 桌面版主入口（系统托盘 + 原生热键 + Raw Input 2D 视觉同步 + 单窗真高斯毛玻璃 + 开发日志）。"""

import ctypes
from ctypes import wintypes
import os
import sys
import time

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from debug_log import init_log, install_excepthook, log, open_log_file

init_log()
install_excepthook()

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

from PySide6.QtCore import QAbstractNativeEventFilter, QRectF, QTimer, Qt
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QGuiApplication,
    QIcon,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from config import I18N, load_config, save_config
from overlay import OverlayController
from panel import ControlPanel
from vision_sync import VisualScrollTracker

GLOBAL_HOTKEY_ID = 1001


class Win32NativeEventFilter(QAbstractNativeEventFilter):
    """拦截原生 WM_HOTKEY（一键开关）与异步只读 WM_INPUT（透卡滚轮追踪 + 毛玻璃滚轮/点击自动刷新）。"""

    def __init__(self, should_listen_raw, on_hotkey, on_raw_scroll, on_left_down=None, on_left_up=None):
        super().__init__()
        self._should_listen_raw = should_listen_raw
        self._on_hotkey = on_hotkey
        self._on_raw_scroll = on_raw_scroll
        self._on_left_down = on_left_down
        self._on_left_up = on_left_up
        self._logged_first_input = False

    def reset_state(self):
        pass

    def nativeEventFilter(self, eventType, message):
        if not IS_WINDOWS:
            return False, 0
        try:
            if bytes(eventType) != b"windows_generic_MSG":
                return False, 0
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and int(msg.wParam) == GLOBAL_HOTKEY_ID:
                log("WM_HOTKEY triggered -> toggle overlay")
                self._on_hotkey()
                return True, 0

            if msg.message == WM_INPUT:
                if not self._logged_first_input:
                    self._logged_first_input = True
                    log(f"First WM_INPUT received (hWnd={int(msg.hWnd or 0)})")
                if not self._should_listen_raw():
                    return False, 0
                parsed = parse_raw_mouse_event(msg.lParam)
                if parsed is not None:
                    wheel, flags = parsed
                    if flags & RI_MOUSE_LEFT_BUTTON_DOWN:
                        if self._on_left_down:
                            self._on_left_down()
                    if flags & RI_MOUSE_LEFT_BUTTON_UP:
                        if self._on_left_up:
                            self._on_left_up()
                    if wheel != 0:
                        self._on_raw_scroll(wheel)
        except Exception as e:
            log(f"nativeEventFilter error: {e}", level="WARN")
        return False, 0


def _render_icon_pixmap(size, active=True):
    """使用 ARGB32_Premultiplied QImage + QRectF 浮点居中绘制多分辨率图标，与 AppIcon.ico 100% 一致。"""
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    s = float(size)
    m = max(0.8, s * 0.035)
    box_s = s - 2.0 * m
    r = box_s * 0.22
    box = QRectF(m, m, box_s, box_s)

    # 三道横条严格垂直居中对称：上留白 0.215，下留白 0.215，间距 0.0675
    bars_norm = [
        (0.16, 0.2150, 0.50, "#D96B38"),
        (0.16, 0.4275, 0.68, "#E5AF37"),
        (0.16, 0.6400, 0.47, "#7E9A7A"),
    ]
    bh = max(2.0, box_s * 0.145)
    br = bh / 2.0

    if active:
        p.setBrush(QColor("#FFFFFF"))
        p.setPen(QPen(QColor("#C2BCB3"), max(1.0, s * 0.035)))
        p.drawRoundedRect(box, r, r)

        p.setPen(Qt.PenStyle.NoPen)
        for nx, ny, nw, col in bars_norm:
            p.setBrush(QColor(col))
            p.drawRoundedRect(QRectF(m + box_s * nx, m + box_s * ny, box_s * nw, bh), br, br)
    else:
        # 暂停态：与彩色态完全同尺寸、同坐标的 OddEvenFill 镂空暖灰标
        path = QPainterPath()
        path.setFillRule(Qt.FillRule.OddEvenFill)
        path.addRoundedRect(box, r, r)
        for nx, ny, nw, _ in bars_norm:
            path.addRoundedRect(QRectF(m + box_s * nx, m + box_s * ny, box_s * nw, bh), br, br)
        p.setBrush(QColor("#78716A"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(path)

    p.end()
    return QPixmap.fromImage(img)


def create_brand_icon(active=True):
    """构造多分辨率 QIcon（16/20/24/32/36/40/48/64/128px），任务栏/托盘/窗口标题栏/灰色暂停态 100% 统一。"""
    icon = QIcon()
    for sz in (16, 20, 24, 32, 36, 40, 48, 64, 128):
        icon.addPixmap(_render_icon_pixmap(sz, active=active))
    return icon


class ADHDTintWindowsApp:
    def __init__(self):
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
        self.qt_app = QApplication(sys.argv)
        self.qt_app.setQuitOnLastWindowClosed(False)

        self._active_icon = create_brand_icon(True)
        self._paused_icon = create_brand_icon(False)
        self.qt_app.setWindowIcon(self._active_icon)

        self.cfg = load_config()
        log(
            f"Config loaded: mode={self.cfg['mode']} widthPct={self.cfg['widthPct']} "
            f"posXPct={self.cfg['posXPct']} topPct={self.cfg['topMarginPct']} botPct={self.cfg['bottomMarginPct']} "
            f"stripeHPct={self.cfg['stripeHeightPct']} winHPct={self.cfg['windowHeightPct']} "
            f"frosted={self.cfg['windowFrosted']} sync={self.cfg['stripeScrollSync']}"
        )
        self._last_mode = self.cfg.get("mode", "stripes")
        self._last_enabled = bool(self.cfg.get("enabled", True))

        self.overlay = OverlayController(self.cfg)
        self.vision_tracker = VisualScrollTracker()
        self.panel = ControlPanel(
            self.cfg,
            self.on_config_changed,
            on_open_log=open_log_file,
            on_panel_moved=self._on_panel_moved,
        )
        self.panel.setWindowIcon(self._active_icon)

        self._hotkey_label = None
        self._native_filter = None
        self._msg_hwnd = None

        self._position_panel_initial()
        self.panel.show()
        self.panel.raise_()

        # 面板已映射后再将 Raw Input 与全局热键绑定到稳定常驻的 panel HWND（收起时仅 hide，永不销毁）
        self._msg_hwnd = int(self.panel.winId())
        self.overlay.set_own_panel_hwnd(self._msg_hwnd)
        self._setup_native_events()
        self._setup_tray()
        self._setup_timer()

        self.qt_app.aboutToQuit.connect(self._cleanup)

    def _setup_native_events(self):
        if not IS_WINDOWS:
            return
        self._native_filter = Win32NativeEventFilter(
            should_listen_raw=self._should_listen_raw,
            on_hotkey=self._on_global_hotkey,
            on_raw_scroll=self._on_raw_scroll,
            on_left_down=self._on_raw_left_down,
            on_left_up=self._on_raw_left_up,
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

    def _is_frosted_window_active(self):
        return (
            bool(self.cfg.get("enabled", True))
            and self.cfg.get("mode", "stripes") == "window"
            and bool(self.cfg.get("windowFrosted", True))
        )

    def _should_listen_raw(self):
        return self._should_track_scroll() or self._is_frosted_window_active()

    def _on_global_hotkey(self):
        self._menu_toggle_overlay()

    def _on_panel_moved(self, hidden=False):
        if self._is_frosted_window_active():
            self.overlay.schedule_blur_refresh(delay=0.08 if hidden else 0.18, urgent=hidden)

    def _on_raw_left_down(self):
        if self._should_track_scroll():
            self.vision_tracker.reset(with_cooldown=True)

    def _on_raw_left_up(self):
        if not self._is_frosted_window_active():
            return
        pt = QCursor.pos()
        panel_rect = self.panel.frameGeometry() if self.panel.isVisible() else None
        if panel_rect is not None and panel_rect.contains(pt):
            return
        self.overlay.schedule_blur_refresh(delay=0.22)

    def _on_raw_scroll(self, wheel_delta):
        pt = QCursor.pos()
        panel_rect = self.panel.frameGeometry() if self.panel.isVisible() else None
        if panel_rect is not None and panel_rect.contains(pt):
            return
        if self._is_frosted_window_active():
            self.overlay.notify_window_scroll()
            return
        if not self._should_track_scroll():
            return
        if wheel_delta != 0 and not self.overlay.is_point_in_overlay(pt.x(), pt.y()):
            return
        self.vision_tracker.notify_scroll(
            self.overlay,
            pt.x(),
            wheel_delta=wheel_delta,
            panel_rect=panel_rect,
        )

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
        enabled = bool(self.cfg.get("enabled", True))
        self._current_tray_icon = self._active_icon if enabled else self._paused_icon
        self.tray = QSystemTrayIcon(self._current_tray_icon, self.qt_app)
        self.tray.activated.connect(self._on_tray_activated)
        self._rebuild_tray_menu()
        self.tray.show()
        log(f"SystemTray initialized: available={QSystemTrayIcon.isSystemTrayAvailable()}")

    def _rebuild_tray_menu(self):
        enabled = bool(self.cfg.get("enabled", True))
        mode = self.cfg.get("mode", "stripes")
        self._current_tray_icon = self._active_icon if enabled else self._paused_icon
        self.tray.setIcon(self._current_tray_icon)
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

        act_log = QAction(self._t("menu_open_log"), menu)
        act_log.triggered.connect(open_log_file)
        menu.addAction(act_log)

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

        if state_switched:
            log(f"State switched: enabled={cur_enabled}, mode={cur_mode}")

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
        log("ADHD-Tint exiting cleanly.")
        if self._native_filter is not None:
            try:
                self.qt_app.removeNativeEventFilter(self._native_filter)
            except Exception:
                pass
        if IS_WINDOWS and self._msg_hwnd:
            unregister_global_hotkey(self._msg_hwnd, GLOBAL_HOTKEY_ID)
        self.overlay.close()
        self.vision_tracker.close()

    def run(self):
        sys.exit(self.qt_app.exec())


if __name__ == "__main__":
    ADHDTintWindowsApp().run()
