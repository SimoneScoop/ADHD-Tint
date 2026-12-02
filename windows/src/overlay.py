# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 全屏鼠标穿透透卡引擎（PySide6 + Win32 Acrylic 毛玻璃双窗架构）。"""

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QLinearGradient, QPainter
from PySide6.QtWidgets import QWidget

from config import get_active_colors, hex_to_rgb255
from win32_api import (
    clip_window_rect,
    exclude_window_from_capture,
    make_window_click_through,
    move_window_fast,
    set_acrylic_blur,
)


def _apply_overlay_flags(widget):
    widget.setWindowFlags(
        Qt.WindowType.FramelessWindowHint
        | Qt.WindowType.WindowStaysOnTopHint
        | Qt.WindowType.Tool
        | Qt.WindowType.WindowTransparentForInput
        | Qt.WindowType.WindowDoesNotAcceptFocus
    )
    widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
    widget.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)


class AcrylicMaskWindow(QWidget):
    """固定尺寸的专注视窗毛玻璃遮罩子窗（只平移不缩放，实现 60fps 零滞后跟手）。"""

    def __init__(self):
        super().__init__()
        _apply_overlay_flags(self)
        self._last_blur_key = None
        self._fixed_size = None
        self._last_clip = None

    def showEvent(self, event):
        super().showEvent(event)
        hwnd = int(self.winId())
        make_window_click_through(hwnd)
        exclude_window_from_capture(hwnd)

    def ensure_fixed_size(self, w, h):
        sz = (int(w), int(h))
        if sz != self._fixed_size:
            self._fixed_size = sz
            self._last_clip = None
            self.resize(sz[0], sz[1])

    def move_fast_physical(self, phys_x, phys_y, dpr):
        hwnd = int(self.winId())
        # 优先使用 Win32 SetWindowPos(SWP_NOSIZE) 零开销平移，避免 DWM 重建毛玻璃缓存导致滞后
        if not move_window_fast(hwnd, int(phys_x), int(phys_y)):
            scale = max(1.0, float(dpr))
            self.move(int(round(phys_x / scale)), int(round(phys_y / scale)))

    def clip_visible_rect(self, left, top, right, bottom):
        rect = (int(left), int(top), int(right), int(bottom))
        if rect != self._last_clip:
            self._last_clip = rect
            clip_window_rect(int(self.winId()), *rect)

    def sync_blur(self, dark, intensity):
        alpha = min(200, int(75 + (intensity / 45.0) * 115))
        key = (bool(dark), alpha)
        if key != self._last_blur_key:
            self._last_blur_key = key
            hwnd = int(self.winId())
            make_window_click_through(hwnd)
            exclude_window_from_capture(hwnd)
            set_acrylic_blur(hwnd, enable=True, dark=dark, alpha=alpha)

    def disable_blur(self):
        if self._last_blur_key is not None or self.isVisible():
            set_acrylic_blur(int(self.winId()), enable=False)
        self._last_blur_key = None
        self._last_clip = None

    def paintEvent(self, event):
        painter = QPainter(self)
        # 极轻半透明填充，增强 DWM BLURBEHIND 的柔和雾面层次感
        painter.fillRect(self.rect(), QColor(242, 245, 250, 28))


class OverlayCanvasWindow(QWidget):
    """主透明穿透画布：绘制彩色透卡条带，及专注视窗的暗色压暗、柔边投影与水晶边线。"""

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.scroll_phase_y = 0.0
        self._win32_styled = False
        _apply_overlay_flags(self)

    def showEvent(self, event):
        super().showEvent(event)
        self.ensure_win32_styles(force=True)

    def hideEvent(self, event):
        super().hideEvent(event)
        self._win32_styled = False

    def ensure_win32_styles(self, force=False):
        if not force and self._win32_styled:
            return
        hwnd = int(self.winId())
        make_window_click_through(hwnd)
        exclude_window_from_capture(hwnd)
        self._win32_styled = True

    def _compute_content_rect(self):
        w = float(self.width())
        h = float(self.height())
        top_m = max(0.0, float(self.cfg.get("topMargin", 48)))
        bot_m = max(0.0, float(self.cfg.get("bottomMargin", 48)))
        avail_h = max(10.0, h - top_m - bot_m)

        if self.cfg.get("scope", "center") == "full":
            return (0.0, top_m, w, avail_h)

        col_w = min(w, max(320.0, float(self.cfg.get("width", 1000))))
        offset_x = float(self.cfg.get("offsetX", 0))
        x = (w - col_w) / 2.0 + offset_x
        return (x, top_m, col_w, avail_h)

    def _effective_alpha_255(self):
        intensity = max(4.0, min(50.0, float(self.cfg.get("intensity", 16))))
        scale = 0.72 if not self.cfg.get("darkMode", False) else 0.62
        return int(round(min(0.45, (intensity / 100.0) * scale) * 255))

    def paintEvent(self, event):
        if not self.cfg or not self.cfg.get("enabled", True):
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        x, y, col_w, avail_h = self._compute_content_rect()
        painter.setClipRect(int(round(x)), int(round(y)), int(round(col_w)), int(round(avail_h)))

        mode = self.cfg.get("mode", "stripes")
        if mode == "window":
            self._paint_window(painter, x, y, col_w, avail_h)
        else:
            self._paint_stripes(painter, x, y, col_w, avail_h)

    def _paint_stripes(self, painter, x, y, col_w, avail_h):
        colors = get_active_colors(self.cfg)
        alpha = self._effective_alpha_255()
        stripe_h = max(24.0, float(self.cfg.get("stripeHeight", 110)))
        period = stripe_h * len(colors)

        manual_offset = float(self.cfg.get("stripeOffsetY", 0))
        scroll_offset = self.scroll_phase_y if self.cfg.get("stripeScrollSync", True) else 0.0
        total_offset = (manual_offset + scroll_offset) % period

        cur_y = y - total_offset
        idx = 0
        end_y = y + avail_h + stripe_h
        xi = int(round(x))
        wi = int(round(col_w))

        while cur_y < end_y:
            r, g, b = hex_to_rgb255(colors[idx % len(colors)])
            y0 = int(round(cur_y))
            y1 = int(round(cur_y + stripe_h))
            painter.fillRect(xi, y0, wi, max(1, y1 - y0), QColor(r, g, b, alpha))
            cur_y += stripe_h
            idx += 1

    def _paint_window(self, painter, x, y, col_w, avail_h):
        win_h = min(avail_h, max(48.0, float(self.cfg.get("windowHeight", 150))))
        win_y = float(self.cfg.get("windowY", y + avail_h * 0.4))
        slot_top = max(y, min(y + avail_h - win_h, win_y - win_h / 2.0))
        slot_bottom = slot_top + win_h

        frosted = bool(self.cfg.get("windowFrosted", True))
        clear_slot = bool(self.cfg.get("windowClearSlot", True))
        dark = bool(self.cfg.get("darkMode", False))
        intensity = max(4.0, min(50.0, float(self.cfg.get("intensity", 16))))

        xi = int(round(x))
        wi = int(round(col_w))
        top_h = max(0.0, slot_top - y)
        bot_h = max(0.0, (y + avail_h) - slot_bottom)

        # 未开启毛玻璃时绘制经典暗色压暗遮罩
        if not frosted:
            dim_a = int(round(min(0.72, 0.22 + (intensity / 100.0) * 0.90) * 255))
            dim_col = QColor(12, 15, 22, dim_a)
            if top_h > 0:
                painter.fillRect(xi, int(round(y)), wi, int(round(top_h)), dim_col)
            if bot_h > 0:
                painter.fillRect(xi, int(round(slot_bottom)), wi, int(round(bot_h)), dim_col)

        # 若未勾选“视窗纯透明”，为中间阅读槽加轻微柔和底色
        if not clear_slot:
            colors = get_active_colors(self.cfg)
            r, g, b = hex_to_rgb255(colors[0])
            slot_a = int(round(min(0.22, (intensity / 100.0) * 0.42) * 255))
            painter.fillRect(xi, int(round(slot_top)), wi, int(round(win_h)), QColor(r, g, b, slot_a))

        # 阅读槽上下边缘 22px 柔和渐变投影 + 1px 水晶细边线
        feather = 22.0
        if dark:
            near_c = QColor(0, 0, 0, 56)
            far_c = QColor(0, 0, 0, 0)
            line_c = QColor(255, 255, 255, 56)
        else:
            near_c = QColor(15, 23, 42, 24 if frosted else 36)
            far_c = QColor(15, 23, 42, 0)
            line_c = QColor(15, 23, 42, 38 if frosted else 60)

        if top_h > 1.0:
            y_top_grad = max(y, slot_top - feather)
            grad = QLinearGradient(0, slot_top, 0, y_top_grad)
            grad.setColorAt(0.0, near_c)
            grad.setColorAt(1.0, far_c)
            painter.fillRect(xi, int(round(y_top_grad)), wi, int(round(slot_top - y_top_grad)), grad)

        if bot_h > 1.0:
            y_bot_grad = min(y + avail_h, slot_bottom + feather)
            grad = QLinearGradient(0, slot_bottom, 0, y_bot_grad)
            grad.setColorAt(0.0, near_c)
            grad.setColorAt(1.0, far_c)
            painter.fillRect(xi, int(round(slot_bottom)), wi, int(round(y_bot_grad - slot_bottom)), grad)

        painter.fillRect(xi, int(round(slot_top)), wi, 1, line_c)
        painter.fillRect(xi, int(round(slot_bottom)) - 1, wi, 1, line_c)


class OverlayController:
    """统一调度全屏透卡画布与专注视窗上下双 Acrylic 毛玻璃窗。"""

    def __init__(self, cfg):
        self.cfg = cfg
        self.scroll_phase_y = 0.0
        self.top_blur = AcrylicMaskWindow()
        self.bottom_blur = AcrylicMaskWindow()
        self.canvas = OverlayCanvasWindow(cfg)
        self._screen_rect = QRect(0, 0, 1920, 1080)
        self._screen_dpr = 1.0
        self.sync_screen_geometry()
        self.refresh()

    def screen_rect(self):
        return self._screen_rect

    def screen_dpr(self):
        return self._screen_dpr

    def sync_screen_geometry(self):
        screen = QGuiApplication.primaryScreen()
        if not screen:
            return
        geo = screen.geometry()
        dpr = float(screen.devicePixelRatio())
        if geo != self._screen_rect or abs(dpr - self._screen_dpr) > 0.01:
            self._screen_rect = geo
            self._screen_dpr = dpr
            self.canvas.setGeometry(geo)

    def _hide_blurs(self):
        self.top_blur.disable_blur()
        if self.top_blur.isVisible():
            self.top_blur.hide()
        self.bottom_blur.disable_blur()
        if self.bottom_blur.isVisible():
            self.bottom_blur.hide()

    def _update_blur_windows(self):
        mode = self.cfg.get("mode", "stripes")
        frosted = bool(self.cfg.get("windowFrosted", True))
        if not self.cfg.get("enabled", True) or mode != "window" or not frosted:
            self._hide_blurs()
            return

        geo = self._screen_rect
        w = float(geo.width())
        h = float(geo.height())
        top_m = max(0.0, float(self.cfg.get("topMargin", 48)))
        bot_m = max(0.0, float(self.cfg.get("bottomMargin", 48)))
        avail_h = max(10.0, h - top_m - bot_m)

        if self.cfg.get("scope", "center") == "full":
            x, col_w = 0.0, w
        else:
            col_w = min(w, max(320.0, float(self.cfg.get("width", 1000))))
            x = (w - col_w) / 2.0 + float(self.cfg.get("offsetX", 0))

        win_h = min(avail_h, max(48.0, float(self.cfg.get("windowHeight", 150))))
        win_y = float(self.cfg.get("windowY", top_m + avail_h * 0.4))
        slot_top = max(top_m, min(top_m + avail_h - win_h, win_y - win_h / 2.0))
        slot_bottom = slot_top + win_h

        wi = int(round(col_w))
        hi = int(round(h))
        dpr = max(1.0, float(self._screen_dpr))

        # 统一使用同一套物理整数坐标定位与裁切，杜绝 1px 缝隙或溢出顶/底留白
        phys_geo_x = int(round(geo.x() * dpr))
        phys_geo_y = int(round(geo.y() * dpr))
        phys_x = phys_geo_x + int(round(x * dpr))
        phys_w = int(round(wi * dpr))
        phys_h = int(round(hi * dpr))
        phys_top_m = int(round(top_m * dpr))
        phys_bot_m = int(round(bot_m * dpr))
        phys_slot_top = int(round(slot_top * dpr))
        phys_slot_bot = int(round(slot_bottom * dpr))

        dark = bool(self.cfg.get("darkMode", False))
        intensity = float(self.cfg.get("intensity", 16))
        need_raise = False

        # 关键性能+留白方案：固定全屏高度只平移不缩放（0滞后）+ SetWindowRgn 极速裁切顶/底留白
        top_vis_h = phys_slot_top - phys_top_m
        if top_vis_h <= 1:
            self.top_blur.disable_blur()
            if self.top_blur.isVisible():
                self.top_blur.hide()
        else:
            self.top_blur.ensure_fixed_size(wi, hi)
            if not self.top_blur.isVisible():
                self.top_blur.show()
                need_raise = True
            self.top_blur.move_fast_physical(phys_x, phys_geo_y + phys_slot_top - phys_h, dpr)
            self.top_blur.clip_visible_rect(0, max(0, phys_h - top_vis_h), phys_w + 2, phys_h)
            self.top_blur.sync_blur(dark, intensity)

        bot_vis_h = (phys_h - phys_bot_m) - phys_slot_bot
        if bot_vis_h <= 1:
            self.bottom_blur.disable_blur()
            if self.bottom_blur.isVisible():
                self.bottom_blur.hide()
        else:
            self.bottom_blur.ensure_fixed_size(wi, hi)
            if not self.bottom_blur.isVisible():
                self.bottom_blur.show()
                need_raise = True
            self.bottom_blur.move_fast_physical(phys_x, phys_geo_y + phys_slot_bot, dpr)
            self.bottom_blur.clip_visible_rect(0, 0, phys_w + 2, min(phys_h, bot_vis_h))
            self.bottom_blur.sync_blur(dark, intensity)

        if need_raise:
            self.canvas.raise_()

    def refresh(self):
        self.sync_screen_geometry()
        if not self.cfg.get("enabled", True):
            self._hide_blurs()
            self.canvas.hide()
            return

        self._update_blur_windows()
        if not self.canvas.isVisible():
            self.canvas.show()
        self.canvas.ensure_win32_styles()
        self.canvas.scroll_phase_y = self.scroll_phase_y
        self.canvas.update()

    def is_point_in_overlay(self, x_logical, y_logical):
        geo = self._screen_rect
        px = float(x_logical) - float(geo.x())
        py = float(y_logical) - float(geo.y())
        top_m = max(0.0, float(self.cfg.get("topMargin", 48)))
        bot_m = max(0.0, float(self.cfg.get("bottomMargin", 48)))
        if py < top_m or py > float(geo.height()) - bot_m:
            return False
        if self.cfg.get("scope", "center") == "full":
            return 0.0 <= px <= float(geo.width())
        col_w = min(float(geo.width()), max(320.0, float(self.cfg.get("width", 1000))))
        x = (float(geo.width()) - col_w) / 2.0 + float(self.cfg.get("offsetX", 0))
        return x <= px <= x + col_w

    def reset_scroll_phase(self):
        self.scroll_phase_y = 0.0
        self.canvas.scroll_phase_y = 0.0
        self.canvas.update()

    def set_scroll_phase(self, phase_y):
        if not self.cfg.get("enabled", True):
            return
        if self.cfg.get("mode", "stripes") != "stripes":
            return
        if not self.cfg.get("stripeScrollSync", True):
            return
        new_p = float(phase_y)
        if abs(new_p - self.scroll_phase_y) < 0.15:
            return
        self.scroll_phase_y = new_p
        self.canvas.scroll_phase_y = new_p
        self.canvas.update()

    def update_mouse_y(self):
        if not self.cfg.get("enabled", True):
            return
        if self.cfg.get("mode") != "window" or self.cfg.get("windowLocked", False):
            return
        pt = QCursor.pos()
        rel_y = float(pt.y() - self._screen_rect.y())
        if abs(rel_y - float(self.cfg.get("windowY", 0))) >= 0.8:
            self.cfg["windowY"] = rel_y
            self._update_blur_windows()
            self.canvas.update()
