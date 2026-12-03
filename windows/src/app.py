# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 桌面版主入口（系统托盘 + 原生热键 + Raw Input 2D 视觉同步 + 真 Acrylic 毛玻璃 + 开发日志）。"""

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
    """拦截原生 WM_HOTKEY（一键开关）与异步只读 WM_INPUT（鼠标滚轮唤醒 + 左键切页冷却）。"""

    def __init__(self, should_track_scroll, on_hotkey, on_raw_scroll, on_left_click=None):
        super().__init__()
        self._should_track_scroll = should_track_scroll
        self._on_hotkey = on_hotkey
        self._on_raw_scroll = on_raw_scroll
        self._on_left_click = on_left_click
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
                if not self._should_track_scroll():
                    return False, 0
                parsed = parse_raw_mouse_event(msg.lParam)
                if parsed is not None:
                    wheel, flags = parsed
                    # 鼠标左键点击（切文档 / 切标签 / 划词）：立刻静默冷却防切页屏闪，绝不误当作滚动
                    if flags & RI_MOUSE_LEFT_BUTTON_DOWN:
                        if self._on_left_click:
                            self._on_left_click()
                    elif wheel != 0:
                        self._on_raw_scroll(wheel)
        except Exception as e:
            log(f"nativeEventFilter error: {e}", level="WARN")
        return False, 0


def _find_bundled_ico():
    """查找 PyInstaller 打包或开发目录下的原生多分辨率 AppIcon.ico。"""
    candidates = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(os.path.join(meipass, "AppIcon.ico"))
        candidates.append(os.path.join(os.path.dirname(sys.executable), "AppIcon.ico"))
    candidates.append(os.path.join(os.path.dirname(SRC_DIR), "assets", "AppIcon.ico"))
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


def _render_icon_pixmap(size, active=True):
    """使用 ARGB32_Premultiplied QImage + OddEvenFill 精确绘制任意尺寸清晰图标（浅/深任务栏均不空白）。"""
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    s = float(size)
    m = max(1.0, s * 0.06)
    r = s * 0.22
    box = QRectF(m, m, s - 2.0 * m, s - 2.0 * m)

    bars_norm = [
        (0.18, 0.24, 0.48, "#D96B38"),
        (0.18, 0.44, 0.64, "#E5AF37"),
        (0.18, 0.64, 0.45, "#7E9A7A"),
    ]
    bh = max(2.0, s * 0.145)

    if active:
        p.setBrush(QColor("#FFFFFF"))
        # 清晰暖灰细描边，保证在 Windows 11 浅色任务栏上同样轮廓分明
        p.setPen(QPen(QColor("#BDB6AC"), max(1.0, s * 0.045)))
        p.drawRoundedRect(box, r, r)

        p.setPen(Qt.PenStyle.NoPen)
        for nx, ny, nw, col in bars_norm:
            p.setBrush(QColor(col))
            p.drawRoundedRect(QRectF(s * nx, s * ny, s * nw, bh), bh / 2.0, bh / 2.0)
    else:
        # 暂停态：用 OddEvenFill 在温润中暖灰块内镂空三条（彻底告别易导致空白的 CompositionMode_Clear）
        path = QPainterPath()
        path.setFillRule(Qt.FillRule.OddEvenFill)
        path.addRoundedRect(box, r, r)
        for nx, ny, nw, _ in bars_norm:
            path.addRoundedRect(QRectF(s * nx, s * ny, s * nw, bh), bh / 2.0, bh / 2.0)
        p.setBrush(QColor("#78716A"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(path)

    p.end()
    return QPixmap.fromImage(img)


def create_brand_icon(active=True):
    """构造多分辨率 QIcon（16/24/32/48/64px），彻底解决 Windows 11 托盘与底部任务栏图标空白。"""
    if active:
        ico_path = _find_bundled_ico()
        if ico_path:
            ico = QIcon(ico_path)
            if not ico.isNull():
                return ico

    icon = QIcon()
    for sz in (16, 24, 32, 48, 64):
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
        self.panel = ControlPanel(self.cfg, self.on_config_changed, on_open_log=open_log_file)
        self.panel.setWindowIcon(self._active_icon)

        self._hotkey_label = None
        self._native_filter = None
        self._msg_hwnd = None

        self._position_panel_initial()
        self.panel.show()
        self.panel.raise_()

        # 面板已映射后再将 Raw Input 与全局热键绑定到稳定常驻的 panel HWND（收起时仅 hide，永不销毁）
        self._msg_hwnd = int(self.panel.winId())
        self._setup_native_events()
        self._setup_tray()
        self._setup_timer()

        self.qt_app.aboutToQuit.connect(self._cleanup)

    def _setup_native_events(self):
        if not IS_WINDOWS:
            return
        self._native_filter = Win32NativeEventFilter(
            should_track_scroll=self._should_track_scroll,
            on_hotkey=self._on_global_hotkey,
            on_raw_scroll=self._on_raw_scroll,
            on_left_click=lambda: self.vision_tracker.reset(with_cooldown=True),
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
        panel_rect = self.panel.frameGeometry() if self.panel.isVisible() else None
        if panel_rect is not None and panel_rect.contains(pt):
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
        self.vision_tracker.close()

    def run(self):
        sys.exit(self.qt_app.exec())


if __name__ == "__main__":
    ADHDTintWindowsApp().run()
