# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 全屏鼠标穿透透卡引擎（PySide6 + Win11 真 Acrylic 毛玻璃双窗 + 百分比布局）。"""

import time

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QLinearGradient, QPainter
from PySide6.QtWidgets import QWidget

from config import STRIPE_DIVIDER_WIDTHS, get_active_colors, hex_to_rgb255
from debug_log import log
from win32_api import (
    IS_WIN11,
    defer_window_rects,
    make_window_click_through,
    set_acrylic_blur,
)


def compute_overlay_rect(screen_w, screen_h, cfg):
    """按屏幕比例计算透卡内容区 (x, y, col_w, avail_h)：
    - widthPct: 20~100（默认 100 = 铺满全屏）
    - posXPct: 0~100（0 紧贴最左边缘，50 居中，100 紧贴最右边缘）
    - topMarginPct / bottomMarginPct: 顶部与底部避让留白（占屏幕高度 0~25%）
    """
    w = float(screen_w)
    h = float(screen_h)
    top_pct = max(0.0, min(25.0, float(cfg.get("topMarginPct", 5))))
    bot_pct = max(0.0, min(25.0, float(cfg.get("bottomMarginPct", 5))))
    top_m = h * (top_pct / 100.0)
    bot_m = h * (bot_pct / 100.0)
    avail_h = max(40.0, h - top_m - bot_m)

    width_pct = max(20.0, min(100.0, float(cfg.get("widthPct", 100))))
    col_w = w * (width_pct / 100.0)
    pos_pct = max(0.0, min(100.0, float(cfg.get("posXPct", 50))))
    x = (w - col_w) * (pos_pct / 100.0)
    return (x, top_m, col_w, avail_h)


def compute_stripe_height(avail_h, cfg):
    """按可用高度比例计算色块行高（4%~68%）：最大值 68% 保证任何显示器仅显 1~2 块透卡。"""
    pct = max(4.0, min(68.0, float(cfg.get("stripeHeightPct", 12))))
    return max(24.0, float(avail_h) * (pct / 100.0))


def compute_window_height(avail_h, cfg):
    """按可用高度比例计算专注视窗高度（6%~45%）。"""
    pct = max(6.0, min(45.0, float(cfg.get("windowHeightPct", 16))))
    return max(44.0, min(float(avail_h), float(avail_h) * (pct / 100.0)))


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
    """专注视窗的真毛玻璃遮罩子窗（Win10 用零延迟 BLURBEHIND+柔和雾色，Win11 用 Acrylic；绝不用 SetWindowRgn）。"""

    def __init__(self, edge="bottom"):
        super().__init__()
        _apply_overlay_flags(self)
        self._edge = edge  # "bottom" = 上遮罩（底边贴阅读槽）；"top" = 下遮罩（顶边贴阅读槽）
        self._blur_enabled = False
        self._last_blur_key = None
        self._last_phys_rect = None
        self._tint_color = QColor(0, 0, 0, 1)
        self._line_color = QColor(43, 38, 34, 34)

    def showEvent(self, event):
        super().showEvent(event)
        make_window_click_through(int(self.winId()))

    def sync_blur(self, dark, intensity):
        # 5%~100% 映射到通透柔和的真毛玻璃雾度：保留底层排版轮廓，拉满也绝不发白发黑
        pct = max(5.0, min(100.0, float(intensity)))
        t = (pct - 5.0) / 95.0
        if dark:
            alpha = int(round(18 + t * 100))   # 18 ~ 118 (7%~46%)
            self._line_color = QColor(255, 255, 255, 52)
        else:
            alpha = int(round(16 + t * 89))    # 16 ~ 105 (6%~41%)
            self._line_color = QColor(43, 38, 34, 34)

        if IS_WIN11:
            self._tint_color = QColor(0, 0, 0, 1)
            key = (bool(dark), alpha)
            if key != self._last_blur_key or not self._blur_enabled:
                self._last_blur_key = key
                self._blur_enabled = True
                hwnd = int(self.winId())
                make_window_click_through(hwnd)
                set_acrylic_blur(hwnd, enable=True, dark=dark, alpha=alpha)
                self.update()
        else:
            # Windows 10: BLURBEHIND 只需启用一次，雾面色由 paintEvent 实时绘制，零 DWM 重建卡顿！
            tint = QColor(20, 22, 28, alpha) if dark else QColor(244, 242, 238, alpha)
            need_paint = (tint != self._tint_color)
            self._tint_color = tint
            if not self._blur_enabled:
                self._blur_enabled = True
                self._last_blur_key = ("win10_blur",)
                hwnd = int(self.winId())
                make_window_click_through(hwnd)
                set_acrylic_blur(hwnd, enable=True, dark=dark, alpha=alpha)
                need_paint = True
            if need_paint:
                self.update()

    def disable_blur(self):
        if self._blur_enabled or self._last_blur_key is not None or self.isVisible():
            set_acrylic_blur(int(self.winId()), enable=False)
        self._blur_enabled = False
        self._last_blur_key = None
        self._last_phys_rect = None

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        r = self.rect()
        painter.fillRect(r, self._tint_color)
        # 将 1px 玻璃细边线直接绘制在毛玻璃窗口自身边缘，彻底消除边线与毛玻璃异步分离错位感
        if r.height() >= 2:
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            if self._edge == "bottom":
                painter.fillRect(0, r.height() - 1, r.width(), 1, self._line_color)
            else:
                painter.fillRect(0, 0, r.width(), 1, self._line_color)


class OverlayCanvasWindow(QWidget):
    """主透明穿透画布：绘制彩色透卡条带，及专注视窗的暗色压暗、柔边投影与细边线。

    注意：不再对画布调用 WDA_EXCLUDEFROMCAPTURE，彻底规避 Windows 11 GDI BitBlt 截屏导致
    透明分层窗口闪烁的 DWM Bug（2D 水平边缘指纹已从数学上 100% 免疫水平彩色透卡）。
    """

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
        make_window_click_through(int(self.winId()))
        self._win32_styled = True

    def _compute_content_rect(self):
        return compute_overlay_rect(self.width(), self.height(), self.cfg)

    def _effective_alpha_255(self):
        # 5%~100% 浓度映射到舒适且饱满的透卡光学区间（默认 40% 约 0.24，拉满 100% 约 0.64）
        pct = max(5.0, min(100.0, float(self.cfg.get("intensity", 40))))
        t = (pct - 5.0) / 95.0
        max_a = 0.64 if not self.cfg.get("darkMode", False) else 0.54
        return int(round((0.05 + t * (max_a - 0.05)) * 255))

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
        stripe_h = compute_stripe_height(avail_h, self.cfg)
        period = stripe_h * len(colors)

        off_pct = max(0.0, min(100.0, float(self.cfg.get("stripeOffsetPct", 0))))
        manual_offset = period * (off_pct / 100.0)
        scroll_offset = self.scroll_phase_y if self.cfg.get("stripeScrollSync", True) else 0.0
        total_offset = (manual_offset + scroll_offset) % period

        cur_y = y - total_offset
        idx = 0
        end_y = y + avail_h + stripe_h
        xi = int(round(x))
        wi = int(round(col_w))

        # 透卡白色分割线（0=无，1=极细 ~ 5=加粗；色块底部透气留缝 + 轻柔白光，不遮挡文字）
        div_level = max(0, min(5, int(self.cfg.get("stripeDivider", 1))))
        raw_div = float(STRIPE_DIVIDER_WIDTHS[div_level])
        div_w = int(round(min(raw_div, stripe_h * 0.35))) if raw_div > 0.0 else 0
        dark = bool(self.cfg.get("darkMode", False))
        div_col = QColor(255, 255, 255, 40 if dark else 108)

        while cur_y < end_y:
            r, g, b = hex_to_rgb255(colors[idx % len(colors)])
            y0 = int(round(cur_y))
            y1 = int(round(cur_y + stripe_h))
            total_h = max(1, y1 - y0)
            body_h = max(1, total_h - div_w) if div_w > 0 else total_h
            painter.fillRect(xi, y0, wi, body_h, QColor(r, g, b, alpha))
            if div_w > 0 and total_h > body_h:
                painter.fillRect(xi, y0 + body_h, wi, total_h - body_h, div_col)
            cur_y += stripe_h
            idx += 1

    def _paint_window(self, painter, x, y, col_w, avail_h):
        win_h = compute_window_height(avail_h, self.cfg)
        win_y = float(self.cfg.get("windowY", y + avail_h * 0.4))
        slot_top = max(y, min(y + avail_h - win_h, win_y - win_h / 2.0))
        slot_bottom = slot_top + win_h

        frosted = bool(self.cfg.get("windowFrosted", True))
        clear_slot = bool(self.cfg.get("windowClearSlot", True))
        dark = bool(self.cfg.get("darkMode", False))
        pct = max(5.0, min(100.0, float(self.cfg.get("windowIntensity", 40))))
        t = (pct - 5.0) / 95.0

        xi = int(round(x))
        wi = int(round(col_w))
        top_h = max(0.0, slot_top - y)
        bot_h = max(0.0, (y + avail_h) - slot_bottom)

        # 未开启毛玻璃时绘制经典暗色压暗遮罩（5%~100% 映射到 0.18~0.88）
        if not frosted:
            dim_a = int(round((0.18 + t * 0.70) * 255))
            dim_col = QColor(12, 15, 22, dim_a)
            if top_h > 0:
                painter.fillRect(xi, int(round(y)), wi, int(round(top_h)), dim_col)
            if bot_h > 0:
                painter.fillRect(xi, int(round(slot_bottom)), wi, int(round(bot_h)), dim_col)

        # 若未勾选“视窗纯透明”，为中间阅读槽加轻微柔和底色
        if not clear_slot:
            colors = get_active_colors(self.cfg)
            r, g, b = hex_to_rgb255(colors[0])
            slot_a = int(round((0.04 + t * 0.24) * 255))
            painter.fillRect(xi, int(round(slot_top)), wi, int(round(win_h)), QColor(r, g, b, slot_a))

        # 暗色压暗模式由画布绘制柔和渐变与 1px 细边线；毛玻璃模式已由毛玻璃子窗自身同步绘制边线（杜绝分离错位）
        if not frosted:
            feather = 20.0
            if dark:
                near_c = QColor(0, 0, 0, 52)
                far_c = QColor(0, 0, 0, 0)
                line_c = QColor(255, 255, 255, 52)
            else:
                near_c = QColor(43, 38, 34, 32)
                far_c = QColor(43, 38, 34, 0)
                line_c = QColor(43, 38, 34, 56)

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
    """统一调度全屏透卡画布与专注视窗上下双 Acrylic 真毛玻璃窗。"""

    def __init__(self, cfg):
        self.cfg = cfg
        self.scroll_phase_y = 0.0
        self.top_blur = AcrylicMaskWindow(edge="bottom")
        self.bottom_blur = AcrylicMaskWindow(edge="top")
        self.canvas = OverlayCanvasWindow(cfg)
        self._screen_rect = QRect(0, 0, 1920, 1080)
        self._screen_dpr = 1.0
        self._last_blur_move_ts = 0.0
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
            log(
                f"Screen geometry synced: logical=({geo.x()},{geo.y()},{geo.width()}x{geo.height()}) "
                f"dpr={dpr:.2f}"
            )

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
        x, top_m, col_w, avail_h = compute_overlay_rect(geo.width(), geo.height(), self.cfg)
        bot_m = float(geo.height()) - (top_m + avail_h)

        win_h = compute_window_height(avail_h, self.cfg)
        win_y = float(self.cfg.get("windowY", top_m + avail_h * 0.4))
        slot_top = max(top_m, min(top_m + avail_h - win_h, win_y - win_h / 2.0))
        slot_bottom = slot_top + win_h

        dpr = max(1.0, float(self._screen_dpr))
        phys_geo_x = int(round(geo.x() * dpr))
        phys_geo_y = int(round(geo.y() * dpr))
        phys_x = phys_geo_x + int(round(x * dpr))
        phys_w = max(2, int(round(col_w * dpr)))
        phys_h_full = int(round(geo.height() * dpr))
        phys_top_m = int(round(top_m * dpr))
        phys_bot_m = int(round(bot_m * dpr))
        phys_slot_top = int(round(slot_top * dpr))
        phys_slot_bot = int(round(slot_bottom * dpr))

        dark = bool(self.cfg.get("darkMode", False))
        intensity = float(self.cfg.get("windowIntensity", 40))
        need_raise = False
        defer_list = []

        # 上半毛玻璃：严格位于 [phys_top_m, phys_slot_top]，绝不覆盖顶部留白；边缘归零时仅 hide 不反复销毁 blur 状态
        top_h = phys_slot_top - phys_top_m
        if top_h <= 2:
            if self.top_blur.isVisible():
                self.top_blur.hide()
                self.top_blur._last_phys_rect = None
        else:
            top_rect = (phys_x, phys_geo_y + phys_top_m, phys_w, top_h)
            if not self.top_blur.isVisible():
                self.top_blur.setGeometry(
                    geo.x() + int(round(x)),
                    geo.y() + int(round(top_m)),
                    max(2, int(round(col_w))),
                    max(2, int(round(slot_top - top_m))),
                )
                self.top_blur.show()
                need_raise = True
                self.top_blur._last_phys_rect = None
            if top_rect != self.top_blur._last_phys_rect:
                self.top_blur._last_phys_rect = top_rect
                defer_list.append((int(self.top_blur.winId()), *top_rect))
            self.top_blur.sync_blur(dark, intensity)

        # 下半毛玻璃：严格位于 [phys_slot_bot, phys_h_full - phys_bot_m]，绝不覆盖底部留白
        bot_h = (phys_h_full - phys_bot_m) - phys_slot_bot
        if bot_h <= 2:
            if self.bottom_blur.isVisible():
                self.bottom_blur.hide()
                self.bottom_blur._last_phys_rect = None
        else:
            bot_rect = (phys_x, phys_geo_y + phys_slot_bot, phys_w, bot_h)
            if not self.bottom_blur.isVisible():
                self.bottom_blur.setGeometry(
                    geo.x() + int(round(x)),
                    geo.y() + int(round(slot_bottom)),
                    max(2, int(round(col_w))),
                    max(2, int(round((geo.height() - bot_m) - slot_bottom))),
                )
                self.bottom_blur.show()
                need_raise = True
                self.bottom_blur._last_phys_rect = None
            if bot_rect != self.bottom_blur._last_phys_rect:
                self.bottom_blur._last_phys_rect = bot_rect
                defer_list.append((int(self.bottom_blur.winId()), *bot_rect))
            self.bottom_blur.sync_blur(dark, intensity)

        if defer_list:
            defer_window_rects(defer_list)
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
        ox, oy, ow, oh = compute_overlay_rect(geo.width(), geo.height(), self.cfg)
        return (ox <= px <= ox + ow) and (oy <= py <= oy + oh)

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
        if abs(new_p - self.scroll_phase_y) < 0.25:
            return
        self.scroll_phase_y = new_p
        self.canvas.scroll_phase_y = new_p
        self.canvas.update()

    def update_mouse_y(self):
        if not self.cfg.get("enabled", True):
            return
        if self.cfg.get("mode") != "window" or self.cfg.get("windowLocked", False):
            return
        now = time.monotonic()
        # Win10 BLURBEHIND 支持原生 60fps 零滞后紧贴鼠标；Win11 Acrylic 保留轻节流防队列堆积
        min_dt = 0.020 if IS_WIN11 else 0.012
        if now - self._last_blur_move_ts < min_dt:
            return
        pt = QCursor.pos()
        rel_y = float(pt.y() - self._screen_rect.y())
        if abs(rel_y - float(self.cfg.get("windowY", 0))) >= 1.0:
            self._last_blur_move_ts = now
            self.cfg["windowY"] = rel_y
            self._update_blur_windows()
            # 毛玻璃纯透明模式下边线已由毛玻璃窗自身绘制，仅非纯透明或非毛玻璃时才需重绘主画布
            if not self.cfg.get("windowFrosted", True) or not self.cfg.get("windowClearSlot", True):
                self.canvas.update()
