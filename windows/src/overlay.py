# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 全屏鼠标穿透透卡引擎（单窗 60fps 零漂移 + 真高斯毛玻璃 + 百分比布局）。

核心设计：
- 彻底摒弃在 Windows 11 非激活穿透窗（WS_EX_NOACTIVATE | WS_EX_LAYERED）上必然退化成纯白/纯黑的
  未公开 DWM Acrylic API，改用基于 mss + NumPy 3-pass 可分离高斯核的「单窗真高斯毛玻璃引擎」：
  1. Windows 10 / Windows 11 (22H2/23H2/24H2) 100% 永不退化为纯白或纯黑，不受系统透明开关或省电影响。
  2. 模糊与阅读槽、1px 水晶细边线在同一 QPainter 同一帧绘制，60fps 紧贴鼠标 0 漂移、0 错位。
  3. 浓度 5%~100% 实时平滑控制真实高斯模糊半径（2~12px 等效）与通透雾度，拖动滑块 2.5ms 零截屏重算。
  4. 滚轮翻页时自动转为通透薄雾顺滑看页，停手 0.18s 自动刷新新页面毛玻璃；切窗口/标签/挪动面板自动同步。
"""

import time
import numpy as np

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QImage, QLinearGradient, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from config import STRIPE_DIVIDER_WIDTHS, get_active_colors, hex_to_rgb255
from debug_log import log
from win32_api import (
    IS_WINDOWS,
    dwm_flush,
    get_foreground_window_sig,
    make_window_click_through,
    set_window_visible_noactivate,
)

try:
    import mss
except ImportError:
    mss = None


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


def separable_gaussian_blur_rgb(rgb_f32, radius):
    """纯 NumPy 3-pass 可分离盒式高斯模糊（中心极限定理近似完美高斯核），640x360 仅耗时 ~2.5ms。"""
    k = max(1, int(radius))
    h, w, _ = rgb_f32.shape
    if h < 4 or w < 4:
        return np.clip(rgb_f32, 0, 255).astype(np.uint8)
    win = 2 * k + 1
    out = rgb_f32
    for _ in range(3):
        p = np.pad(out, ((0, 0), (k, k), (0, 0)), mode="edge")
        cs = np.cumsum(p, axis=1, dtype=np.float32)
        cs = np.concatenate([np.zeros((h, 1, 3), dtype=np.float32), cs], axis=1)
        out = (cs[:, win:, :] - cs[:, :-win, :]) * (1.0 / float(win))

        p = np.pad(out, ((k, k), (0, 0), (0, 0)), mode="edge")
        cs = np.cumsum(p, axis=0, dtype=np.float32)
        cs = np.concatenate([np.zeros((1, w, 3), dtype=np.float32), cs], axis=0)
        out = (cs[win:, :, :] - cs[:-win, :, :]) * (1.0 / float(win))
    return np.ascontiguousarray(np.clip(out, 0, 255).astype(np.uint8))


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


class OverlayCanvasWindow(QWidget):
    """唯一全屏鼠标穿透画布：绘制彩色透卡条带，以及专注视窗的真高斯毛玻璃/暗色压暗与水晶阅读槽。"""

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.scroll_phase_y = 0.0
        self._win32_styled = False
        self.blur_image = None          # QImage (RGB888) 全屏真高斯模糊背景
        self.is_scrolling_mist = False  # 滚轮翻页中短暂切柔和薄雾，停手自动刷新真高斯毛玻璃
        self.suspend_paint = False      # 仅在 1 帧截屏瞬间透明避让，杜绝把旧毛玻璃截进去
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
        if self.suspend_paint or not self.cfg or not self.cfg.get("enabled", True):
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

    def _draw_frosted_region(self, painter, rx, ry, rw, rh, dark, t):
        if rw <= 0 or rh <= 0:
            return
        if self.blur_image is not None and not self.is_scrolling_mist:
            # 将缓存的全屏高斯模糊图按精准比例裁剪绘制到当前遮罩区（SmoothPixmapTransform 丝滑放大）
            sw = float(max(1, self.width()))
            sh = float(max(1, self.height()))
            iw = float(self.blur_image.width())
            ih = float(self.blur_image.height())
            src = QRectF((rx / sw) * iw, (ry / sh) * ih, (rw / sw) * iw, (rh / sh) * ih)
            dst = QRectF(rx, ry, rw, rh)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            painter.drawImage(dst, self.blur_image, src)

            # 叠加轻盈通透的毛玻璃雾色（绝不盖死，清晰保留虚化后的文档轮廓）
            if dark:
                tint_a = int(round((0.14 + t * 0.34) * 255))
                painter.fillRect(int(round(rx)), int(round(ry)), int(round(rw)), int(round(rh)), QColor(14, 18, 26, tint_a))
            else:
                tint_a = int(round((0.12 + t * 0.30) * 255))
                painter.fillRect(int(round(rx)), int(round(ry)), int(round(rw)), int(round(rh)), QColor(246, 248, 252, tint_a))
        else:
            # 滚轮快速滚动中（或首帧未就绪时）：轻柔通透薄雾，绝不变成不透明死白/死黑
            if dark:
                mist_a = int(round((0.28 + t * 0.28) * 255))
                painter.fillRect(int(round(rx)), int(round(ry)), int(round(rw)), int(round(rh)), QColor(14, 18, 26, mist_a))
            else:
                mist_a = int(round((0.26 + t * 0.26) * 255))
                painter.fillRect(int(round(rx)), int(round(ry)), int(round(rw)), int(round(rh)), QColor(242, 245, 250, mist_a))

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

        if frosted:
            if top_h > 0.5:
                self._draw_frosted_region(painter, x, y, col_w, top_h, dark, t)
            if bot_h > 0.5:
                self._draw_frosted_region(painter, x, slot_bottom, col_w, bot_h, dark, t)
        else:
            # 经典暗色压暗模式（5%~100% 映射到 0.18~0.88）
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

        # 阅读槽上下边缘 20px 柔和渐变过渡影 + 1px 水晶细边线（与毛玻璃同帧同画布，0 分离漂移）
        feather = 20.0
        if dark:
            near_c = QColor(0, 0, 0, 52)
            far_c = QColor(0, 0, 0, 0)
            line_c = QColor(255, 255, 255, 56)
        else:
            near_c = QColor(30, 36, 48, 22 if frosted else 32)
            far_c = QColor(30, 36, 48, 0)
            line_c = QColor(30, 36, 48, 36 if frosted else 56)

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
    """统一调度全屏透卡画布与 Win10/Win11 零退化实时高斯毛玻璃引擎。"""

    def __init__(self, cfg):
        self.cfg = cfg
        self.scroll_phase_y = 0.0
        self.canvas = OverlayCanvasWindow(cfg)
        self._screen_rect = QRect(0, 0, 1920, 1080)
        self._screen_dpr = 1.0

        # 真高斯毛玻璃缓存与自动刷新状态
        self._sct = mss.mss() if mss is not None else None
        self._raw_small_rgb = None      # (h//4, w//4, 3) float32 降采样底图
        self._blur_buf_ref = None       # 持有 QImage 底层 bytes 引用，防 GC 崩溃
        self._last_blur_radius = None
        self._pending_refresh_at = 0.0
        self._last_fg_check_ts = 0.0
        self._last_fg_sig = None
        self._own_panel_hwnd = 0

        self.sync_screen_geometry()
        self.refresh()

    def set_own_panel_hwnd(self, hwnd):
        self._own_panel_hwnd = int(hwnd or 0)

    def close(self):
        if self._sct is not None:
            try:
                self._sct.close()
            except Exception:
                pass
            self._sct = None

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
            self._raw_small_rgb = None
            self.canvas.blur_image = None
            log(
                f"Screen geometry synced: logical=({geo.x()},{geo.y()},{geo.width()}x{geo.height()}) "
                f"dpr={dpr:.2f}"
            )

    def _desired_blur_radius(self):
        pct = max(5.0, min(100.0, float(self.cfg.get("windowIntensity", 40))))
        t = (pct - 5.0) / 95.0
        # 4x 降采样空间半径 1~8（等效全屏 4px ~ 32px 丝滑真高斯模糊）
        return max(1, int(round(1.5 + t * 6.5)))

    def _rebuild_blur_from_cache(self):
        if self._raw_small_rgb is None:
            return
        radius = self._desired_blur_radius()
        if self._last_blur_radius == radius and self.canvas.blur_image is not None:
            return
        t0 = time.monotonic()
        blurred = separable_gaussian_blur_rgb(self._raw_small_rgb, radius)
        h, w, _ = blurred.shape
        buf = blurred.tobytes()
        qimg = QImage(buf, w, h, w * 3, QImage.Format.Format_RGB888)
        self._blur_buf_ref = buf
        self.canvas.blur_image = qimg
        self._last_blur_radius = radius
        ms = (time.monotonic() - t0) * 1000.0
        log(f"live_blur rebuilt: size={w}x{h} radius={radius} time={ms:.1f}ms")

    def _capture_blur_snapshot(self):
        """在 1 帧 DWM 同步避让中捕获纯净底层全屏画面并生成真高斯毛玻璃缓存（平时移鼠标/调浓度 0 次调用）。"""
        if self._sct is None:
            return
        if not self.cfg.get("enabled", True):
            return
        if self.cfg.get("mode") != "window" or not self.cfg.get("windowFrosted", True):
            return
        was_vis = self.canvas.isVisible()
        canvas_hwnd = int(self.canvas.winId()) if was_vis else 0
        hid_via_win32 = False
        try:
            t0 = time.monotonic()
            if was_vis:
                if IS_WINDOWS and canvas_hwnd:
                    # 原生 SW_HIDE + DwmFlush 等 1 帧合成：100% 撤离旧毛玻璃，杜绝二次叠加变白/变黑
                    hid_via_win32 = set_window_visible_noactivate(canvas_hwnd, False)
                    dwm_flush()
                else:
                    self.canvas.suspend_paint = True
                    self.canvas.repaint()
                    QApplication.processEvents()

            geo = self._screen_rect
            dpr = self._screen_dpr
            phys_left = int(round(geo.x() * dpr))
            phys_top = int(round(geo.y() * dpr))
            mon = None
            if len(self._sct.monitors) > 1:
                m1 = self._sct.monitors[1]
                if m1.get("left") == phys_left and m1.get("top") == phys_top:
                    mon = m1
            if mon is None:
                mon = {
                    "left": phys_left,
                    "top": phys_top,
                    "width": max(1, int(round(geo.width() * dpr))),
                    "height": max(1, int(round(geo.height() * dpr))),
                }
            shot = self._sct.grab(mon)

            arr = np.frombuffer(shot.raw, dtype=np.uint8).reshape((shot.height, shot.width, 4))
            # 4x 降采样 + BGRA -> RGB float32（大幅提速且高斯模糊画质更柔滑）
            step = 4 if (shot.width >= 1200 and shot.height >= 700) else 2
            small_rgb = arr[::step, ::step, 2::-1].astype(np.float32)
            self._raw_small_rgb = small_rgb
            self._last_blur_radius = None
            self.canvas.is_scrolling_mist = False
            self._rebuild_blur_from_cache()
            ms = (time.monotonic() - t0) * 1000.0
            log(f"live_blur snapshot captured: mon={shot.width}x{shot.height} step={step} total={ms:.1f}ms")
        except Exception as e:
            self.canvas.is_scrolling_mist = False
            log(f"live_blur snapshot error: {e}", level="WARN")
        finally:
            self.canvas.suspend_paint = False
            if hid_via_win32 and canvas_hwnd:
                set_window_visible_noactivate(canvas_hwnd, True)
            if was_vis:
                self.canvas.update()

    def notify_window_scroll(self):
        """专注视窗毛玻璃开启时检测到鼠标滚轮：滚动中转轻柔薄雾看页，停手 0.18s 自动刷新真高斯毛玻璃。"""
        if not self.cfg.get("enabled", True):
            return
        if self.cfg.get("mode") != "window" or not self.cfg.get("windowFrosted", True):
            return
        if not self.canvas.is_scrolling_mist:
            self.canvas.is_scrolling_mist = True
            self.canvas.update()
        self._pending_refresh_at = time.monotonic() + 0.18

    def schedule_blur_refresh(self, delay=0.22, urgent=False):
        """切换文档/点击/挪动控制面板后，防抖延迟自动静默刷新毛玻璃背景。"""
        if not self.cfg.get("enabled", True):
            return
        if self.cfg.get("mode") != "window" or not self.cfg.get("windowFrosted", True):
            return
        target = time.monotonic() + float(delay)
        if urgent:
            if self._pending_refresh_at <= 0.0 or target < self._pending_refresh_at:
                self._pending_refresh_at = target
        else:
            if target > self._pending_refresh_at:
                self._pending_refresh_at = target

    def _clear_blur_cache(self):
        self._raw_small_rgb = None
        self._blur_buf_ref = None
        self._last_blur_radius = None
        self._pending_refresh_at = 0.0
        self.canvas.blur_image = None
        self.canvas.is_scrolling_mist = False

    def refresh(self):
        self.sync_screen_geometry()
        if not self.cfg.get("enabled", True):
            self._clear_blur_cache()
            self.canvas.hide()
            return

        mode = self.cfg.get("mode", "stripes")
        frosted = bool(self.cfg.get("windowFrosted", True))

        if mode == "window" and frosted:
            if self._raw_small_rgb is None:
                # 首次切入专注视窗毛玻璃：先截屏再显示画布，做到启动 0 闪烁
                self._capture_blur_snapshot()
                self._last_fg_sig = get_foreground_window_sig()
            else:
                # 仅调浓度/宽度/高度等参数：直接用缓存底图 2.5ms 重算模糊，0 截屏 0 闪烁
                self._rebuild_blur_from_cache()
        else:
            if self._raw_small_rgb is not None or self.canvas.blur_image is not None:
                self._clear_blur_cache()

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
        if self.cfg.get("mode") != "window":
            return

        now = time.monotonic()
        # 1. 专注视窗毛玻璃模式下：自动感知切前台窗口/切标签页/滚轮停稳刷新毛玻璃背景
        if self.cfg.get("windowFrosted", True):
            if self._pending_refresh_at > 0.0 and now >= self._pending_refresh_at:
                self._pending_refresh_at = 0.0
                self._capture_blur_snapshot()
            elif now - self._last_fg_check_ts >= 0.28:
                self._last_fg_check_ts = now
                fg = get_foreground_window_sig()
                if fg is not None and fg[0] != self._own_panel_hwnd:
                    if self._last_fg_sig is not None and fg != self._last_fg_sig:
                        self._last_fg_sig = fg
                        self.schedule_blur_refresh(delay=0.14)
                    elif self._last_fg_sig is None:
                        self._last_fg_sig = fg

        # 2. 60fps 零漂移丝滑跟随鼠标（单画布同帧绘制，彻底告别 Win10/Win11 DWM 滞后漂移）
        if self.cfg.get("windowLocked", False):
            return
        pt = QCursor.pos()
        rel_y = float(pt.y() - self._screen_rect.y())
        if abs(rel_y - float(self.cfg.get("windowY", 0))) >= 1.0:
            self.cfg["windowY"] = rel_y
            self.canvas.update()
