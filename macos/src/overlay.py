# -*- coding: utf-8 -*-
"""ADHD-Tint macOS 原生全屏鼠标穿透透卡渲染引擎（彩色透卡滚轮同步 + 柔光毛玻璃专注视窗）。"""

import AppKit
import Quartz
import objc

from config import STRIPE_DIVIDER_WIDTHS, get_active_colors, hex_to_rgba


def compute_overlay_rect(screen_w, screen_h, cfg):
    """按屏幕比例计算透卡内容区 (x, top_m, col_w, avail_h)。"""
    w = float(screen_w)
    h = float(screen_h)
    top_m = h * (max(0.0, min(25.0, float(cfg.get("topMarginPct", 5)))) / 100.0)
    bot_m = h * (max(0.0, min(25.0, float(cfg.get("bottomMarginPct", 5)))) / 100.0)
    avail_h = max(40.0, h - top_m - bot_m)
    col_w = w * (max(20.0, min(100.0, float(cfg.get("widthPct", 100)))) / 100.0)
    x = (w - col_w) * (max(0.0, min(100.0, float(cfg.get("posXPct", 50)))) / 100.0)
    return (x, top_m, col_w, avail_h)


def compute_stripe_height(avail_h, cfg):
    """按可用高度比例计算行高（4%~68%）：最大 68% 保证任何显示器仅显 1~2 块透卡。"""
    pct = max(4.0, min(68.0, float(cfg.get("stripeHeightPct", 12))))
    return max(24.0, float(avail_h) * (pct / 100.0))


def compute_window_height(avail_h, cfg):
    """按可用高度比例计算专注视窗高度（6%~45%）。"""
    pct = max(6.0, min(45.0, float(cfg.get("windowHeightPct", 16))))
    return max(44.0, min(float(avail_h), float(avail_h) * (pct / 100.0)))


class OverlayCanvasView(AppKit.NSView):
    """自绘透卡层：绘制彩色透卡及专注视窗的柔雾调色、立体渐变投影与水晶边线。"""

    def initWithFrame_(self, frame):
        self = objc.super(OverlayCanvasView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.cfg = {}
        self.scroll_phase_y = 0.0
        return self

    def isFlipped(self):
        return True

    def isOpaque(self):
        return False

    def setConfig_(self, cfg):
        self.cfg = cfg
        self.setNeedsDisplay_(True)

    @objc.python_method
    def set_scroll_phase(self, phase_y):
        self.scroll_phase_y = float(phase_y)
        self.setNeedsDisplay_(True)

    @objc.python_method
    def _compute_content_rect(self, bounds):
        return compute_overlay_rect(bounds.size.width, bounds.size.height, self.cfg)

    def drawRect_(self, dirtyRect):
        if not self.cfg or not self.cfg.get("enabled", True):
            return

        ctx = AppKit.NSGraphicsContext.currentContext().CGContext()
        bounds = self.bounds()
        Quartz.CGContextClearRect(ctx, bounds)

        mode = self.cfg.get("mode", "stripes")
        x, y, col_w, avail_h = self._compute_content_rect(bounds)
        clip_rect = Quartz.CGRectMake(x, y, col_w, avail_h)

        Quartz.CGContextSaveGState(ctx)
        Quartz.CGContextClipToRect(ctx, clip_rect)

        if mode == "window":
            self._draw_window(ctx, x, y, col_w, avail_h)
        else:
            self._draw_stripes(ctx, x, y, col_w, avail_h)

        Quartz.CGContextRestoreGState(ctx)

    @objc.python_method
    def _effective_alpha(self):
        # 5%~100% 浓度映射到舒适且饱满的透卡光学区间（默认 40% 约 0.24，拉满 100% 约 0.64）
        pct = max(5.0, min(100.0, float(self.cfg.get("intensity", 40))))
        t = (pct - 5.0) / 95.0
        max_a = 0.64 if not self.cfg.get("darkMode", False) else 0.54
        return 0.05 + t * (max_a - 0.05)

    @objc.python_method
    def _draw_stripes(self, ctx, x, y, col_w, avail_h):
        colors = get_active_colors(self.cfg)
        alpha = self._effective_alpha()
        stripe_h = compute_stripe_height(avail_h, self.cfg)
        period = stripe_h * len(colors)

        off_pct = max(0.0, min(100.0, float(self.cfg.get("stripeOffsetPct", 0))))
        manual_offset = period * (off_pct / 100.0)
        scroll_offset = self.scroll_phase_y if self.cfg.get("stripeScrollSync", True) else 0.0
        total_offset = (manual_offset + scroll_offset) % period

        # 透卡白色分割线（0=无，1=极细 ~ 5=加粗；色块底部透气留缝 + 轻柔白光，不遮挡文字）
        div_level = max(0, min(5, int(self.cfg.get("stripeDivider", 1))))
        raw_div = float(STRIPE_DIVIDER_WIDTHS[div_level])
        div_w = min(raw_div, stripe_h * 0.35) if raw_div > 0.0 else 0.0
        body_h = max(1.0, stripe_h - div_w)
        dark = bool(self.cfg.get("darkMode", False))
        div_alpha = 0.16 if dark else 0.42

        # 从 y - total_offset 开始铺满整个可视区域
        cur_y = y - total_offset
        idx = 0
        end_y = y + avail_h + stripe_h
        while cur_y < end_y:
            r, g, b, a = hex_to_rgba(colors[idx % len(colors)], alpha)
            Quartz.CGContextSetRGBFillColor(ctx, r, g, b, a)
            Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(x, cur_y, col_w, body_h))
            if div_w > 0.0:
                Quartz.CGContextSetRGBFillColor(ctx, 1.0, 1.0, 1.0, div_alpha)
                Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(x, cur_y + body_h, col_w, div_w))
            cur_y += stripe_h
            idx += 1

    @objc.python_method
    def _draw_soft_edge_shadow(self, ctx, x, y_start, y_end, col_w, start_rgba, end_rgba):
        """在毛玻璃遮罩与阅读槽交界处绘制细腻渐变投影，消除生硬切线。"""
        cs = Quartz.CGColorSpaceCreateDeviceRGB()
        comps = list(start_rgba) + list(end_rgba)
        grad = Quartz.CGGradientCreateWithColorComponents(cs, comps, [0.0, 1.0], 2)
        rect_y = min(y_start, y_end)
        rect_h = abs(y_end - y_start)
        if rect_h <= 0.5:
            return
        Quartz.CGContextSaveGState(ctx)
        Quartz.CGContextClipToRect(ctx, Quartz.CGRectMake(x, rect_y, col_w, rect_h))
        Quartz.CGContextDrawLinearGradient(
            ctx,
            grad,
            Quartz.CGPointMake(x, y_start),
            Quartz.CGPointMake(x, y_end),
            0,
        )
        Quartz.CGContextRestoreGState(ctx)

    @objc.python_method
    def _draw_window(self, ctx, x, y, col_w, avail_h):
        win_h = compute_window_height(avail_h, self.cfg)
        win_y = float(self.cfg.get("windowY", y + avail_h * 0.4))
        half_h = win_h / 2.0
        slot_top = max(y, min(y + avail_h - win_h, win_y - half_h))
        slot_bottom = slot_top + win_h

        frosted = bool(self.cfg.get("windowFrosted", True))
        clear_slot = bool(self.cfg.get("windowClearSlot", True))
        dark = bool(self.cfg.get("darkMode", False))
        pct = max(5.0, min(100.0, float(self.cfg.get("windowIntensity", 40))))
        t = (pct - 5.0) / 95.0

        top_h = max(0.0, slot_top - y)
        bot_h = max(0.0, (y + avail_h) - slot_bottom)

        if not frosted:
            # 经典暗色压暗模式：5%~100% 平滑映射到 0.18 ~ 0.85
            dim_alpha = 0.18 + t * 0.67
            Quartz.CGContextSetRGBFillColor(ctx, 0.05, 0.06, 0.09, dim_alpha)
            if top_h > 0:
                Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(x, y, col_w, top_h))
            if bot_h > 0:
                Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(x, slot_bottom, col_w, bot_h))
        # 毛玻璃模式不再叠实色底膜，完全交由单层通透 NSVisualEffectView 展现真磨砂质感

        # 若关闭“视窗纯透明”，则给中间阅读槽加轻微柔和底色
        if not clear_slot:
            colors = get_active_colors(self.cfg)
            slot_alpha = 0.04 + t * 0.24
            r, g, b, a = hex_to_rgba(colors[0], slot_alpha)
            Quartz.CGContextSetRGBFillColor(ctx, r, g, b, a)
            Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(x, slot_top, col_w, win_h))

        # 在上下遮罩靠近阅读槽的 22px 处绘制柔和渐变过渡阴影，打造悬浮水晶阅读窗观感
        feather = 22.0
        if dark:
            edge_near = (0.0, 0.0, 0.0, 0.22)
            edge_far = (0.0, 0.0, 0.0, 0.0)
            line_rgba = (1.0, 1.0, 1.0, 0.22)
        else:
            edge_near = (0.06, 0.09, 0.16, 0.09 if frosted else 0.14)
            edge_far = (0.06, 0.09, 0.16, 0.0)
            line_rgba = (0.06, 0.09, 0.16, 0.14 if frosted else 0.24)

        if top_h > 1.0:
            self._draw_soft_edge_shadow(
                ctx, x, slot_top, max(y, slot_top - feather), col_w, edge_near, edge_far
            )
        if bot_h > 1.0:
            self._draw_soft_edge_shadow(
                ctx, x, slot_bottom, min(y + avail_h, slot_bottom + feather), col_w, edge_near, edge_far
            )

        # 1px 极克制玻璃边线
        Quartz.CGContextSetRGBFillColor(ctx, *line_rgba)
        Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(x, slot_top - 0.5, col_w, 1.0))
        Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(x, slot_bottom - 0.5, col_w, 1.0))


class OverlayController:
    """管理全屏穿透窗口与原生 NSVisualEffectView 柔光毛玻璃层。"""

    def __init__(self, cfg):
        self.cfg = cfg
        self.screen_frame = AppKit.NSScreen.mainScreen().frame()
        self.scroll_phase_y = 0.0
        self._is_visible = False

        self.window = self._create_overlay_window()

        bounds = AppKit.NSMakeRect(0, 0, self.screen_frame.size.width, self.screen_frame.size.height)
        self.root_view = AppKit.NSView.alloc().initWithFrame_(bounds)
        self.root_view.setWantsLayer_(True)
        self.window.setContentView_(self.root_view)

        # 单层通透原生毛玻璃上下遮罩（不叠双层、不发白发黑，高浓度依然保留底层文档轮廓）
        self.top_blur = self._make_blur_view()
        self.bottom_blur = self._make_blur_view()
        self.root_view.addSubview_(self.top_blur)
        self.root_view.addSubview_(self.bottom_blur)

        # 矢量透卡绘制层（位于毛玻璃上方，GPU CoreAnimation 图层合成防高速滚动撕裂闪烁）
        self.canvas = OverlayCanvasView.alloc().initWithFrame_(bounds)
        self.canvas.setWantsLayer_(True)
        self.root_view.addSubview_(self.canvas)

        self.refresh()

    def _create_overlay_window(self):
        win = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            self.screen_frame,
            AppKit.NSWindowStyleMaskBorderless,
            AppKit.NSBackingStoreBuffered,
            False,
        )
        win.setOpaque_(False)
        win.setBackgroundColor_(AppKit.NSColor.clearColor())
        win.setHasShadow_(False)
        win.setIgnoresMouseEvents_(True)
        win.setLevel_(AppKit.NSFloatingWindowLevel)
        win.setCollectionBehavior_(
            AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
            | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
            | AppKit.NSWindowCollectionBehaviorStationary
            | AppKit.NSWindowCollectionBehaviorIgnoresCycle
        )
        return win

    def _make_blur_view(self):
        v = AppKit.NSVisualEffectView.alloc().initWithFrame_(AppKit.NSZeroRect)
        v.setBlendingMode_(AppKit.NSVisualEffectBlendingModeBehindWindow)
        v.setState_(AppKit.NSVisualEffectStateActive)
        v.setMaterial_(AppKit.NSVisualEffectMaterialMenu)
        v.setHidden_(True)
        return v

    def sync_screen_frame(self):
        screen = AppKit.NSScreen.mainScreen()
        if not screen:
            return
        frame = screen.frame()
        if (
            abs(frame.size.width - self.screen_frame.size.width) > 1
            or abs(frame.size.height - self.screen_frame.size.height) > 1
            or abs(frame.origin.x - self.screen_frame.origin.x) > 1
            or abs(frame.origin.y - self.screen_frame.origin.y) > 1
        ):
            self.screen_frame = frame
            self.window.setFrame_display_(frame, False)
            bounds = AppKit.NSMakeRect(0, 0, frame.size.width, frame.size.height)
            self.root_view.setFrame_(bounds)
            self.canvas.setFrame_(bounds)

    def refresh(self):
        self.sync_screen_frame()
        enabled = bool(self.cfg.get("enabled", True))
        if not enabled:
            self.top_blur.setHidden_(True)
            self.bottom_blur.setHidden_(True)
            self.window.orderOut_(None)
            self._is_visible = False
            return

        self._update_blur_views()
        self.canvas.setConfig_(self.cfg)
        if not self._is_visible:
            self.window.orderFrontRegardless()
            self._is_visible = True

    def _update_blur_views(self):
        mode = self.cfg.get("mode", "stripes")
        frosted = bool(self.cfg.get("windowFrosted", True))
        if mode != "window" or not frosted:
            self.top_blur.setHidden_(True)
            self.bottom_blur.setHidden_(True)
            return

        w = self.screen_frame.size.width
        h = self.screen_frame.size.height
        x, top_m, col_w, avail_h = compute_overlay_rect(w, h, self.cfg)
        bot_m = max(0.0, h - (top_m + avail_h))

        win_h = compute_window_height(avail_h, self.cfg)
        win_y = float(self.cfg.get("windowY", top_m + avail_h * 0.4))
        slot_top = max(top_m, min(top_m + avail_h - win_h, win_y - win_h / 2.0))
        slot_bottom = slot_top + win_h

        top_mask_h = max(0.0, slot_top - top_m)
        top_mask_cocoa_y = h - slot_top
        bottom_mask_h = max(0.0, (top_m + avail_h) - slot_bottom)
        bottom_mask_cocoa_y = bot_m

        dark = bool(self.cfg.get("darkMode", False))
        # 浅色用 Menu（透亮轻盈磨砂），深色用 HUDWindow（通透烟熏玻璃），拒绝 FullScreenUI/Sheet 死白死黑
        material = (
            AppKit.NSVisualEffectMaterialHUDWindow
            if dark
            else AppKit.NSVisualEffectMaterialMenu
        )
        appearance_name = (
            AppKit.NSAppearanceNameVibrantDark
            if dark
            else AppKit.NSAppearanceNameVibrantLight
        )
        appearance = AppKit.NSAppearance.appearanceNamed_(appearance_name)

        pct = max(5.0, min(100.0, float(self.cfg.get("windowIntensity", 40))))
        t = (pct - 5.0) / 95.0
        # 5%~100% 映射到 0.34~0.84（浅色）/ 0.30~0.78（深色）：全程通透可见轮廓，拉满也绝不死白死黑
        blur_alpha = (0.30 + t * 0.48) if dark else (0.34 + t * 0.50)

        top_rect = AppKit.NSMakeRect(x, top_mask_cocoa_y, col_w, top_mask_h)
        bot_rect = AppKit.NSMakeRect(x, bottom_mask_cocoa_y, col_w, bottom_mask_h)

        for view, rect, visible in [
            (self.top_blur, top_rect, top_mask_h > 1.0),
            (self.bottom_blur, bot_rect, bottom_mask_h > 1.0),
        ]:
            view.setMaterial_(material)
            if appearance:
                view.setAppearance_(appearance)
            view.setAlphaValue_(blur_alpha)
            view.setFrame_(rect)
            view.setHidden_(not visible)

    def is_point_in_overlay(self, screen_pt):
        """判断鼠标当前是否位于透卡实际覆盖的阅读区域内，防止在侧边栏滚动时误偏。"""
        sf = self.screen_frame
        px = screen_pt.x - sf.origin.x
        py_flipped = sf.size.height - (screen_pt.y - sf.origin.y)
        ox, oy, ow, oh = compute_overlay_rect(sf.size.width, sf.size.height, self.cfg)
        return (ox <= px <= ox + ow) and (oy <= py_flipped <= oy + oh)

    def reset_scroll_phase(self):
        self.scroll_phase_y = 0.0
        self.canvas.set_scroll_phase(0.0)

    def set_scroll_phase(self, phase_y):
        """由视觉追踪引擎写入 1:1 精确绝对相位（带极小防抖阈值）。"""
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
        self.canvas.set_scroll_phase(self.scroll_phase_y)

    def update_mouse_y(self):
        """60fps 追踪鼠标位置（专注视窗未锁定时实时跟随）。"""
        if not self.cfg.get("enabled", True):
            return
        if self.cfg.get("mode") != "window" or self.cfg.get("windowLocked", False):
            return
        pt = AppKit.NSEvent.mouseLocation()
        h = self.screen_frame.size.height
        origin_y = self.screen_frame.origin.y
        flipped_y = h - (pt.y - origin_y)
        if abs(flipped_y - float(self.cfg.get("windowY", 0))) >= 0.8:
            self.cfg["windowY"] = flipped_y
            self._update_blur_views()
            self.canvas.setNeedsDisplay_(True)
