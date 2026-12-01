# -*- coding: utf-8 -*-
"""ADHD-Tint macOS 原生全屏鼠标穿透透卡渲染引擎（彩色透卡滚轮同步 + 柔光毛玻璃专注视窗）。"""

import AppKit
import Quartz
import objc

from config import get_active_colors, hex_to_rgba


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
        w = bounds.size.width
        h = bounds.size.height
        top_m = max(0.0, float(self.cfg.get("topMargin", 56)))
        avail_h = max(10.0, h - top_m)

        if self.cfg.get("scope", "center") == "full":
            return (0.0, top_m, w, avail_h)

        col_w = min(w, max(320.0, float(self.cfg.get("width", 1000))))
        offset_x = float(self.cfg.get("offsetX", 0))
        x = (w - col_w) / 2.0 + offset_x
        return (x, top_m, col_w, avail_h)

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
        intensity = max(4.0, min(50.0, float(self.cfg.get("intensity", 16))))
        scale = 0.72 if not self.cfg.get("darkMode", False) else 0.62
        return min(0.45, (intensity / 100.0) * scale)

    @objc.python_method
    def _draw_stripes(self, ctx, x, y, col_w, avail_h):
        colors = get_active_colors(self.cfg)
        alpha = self._effective_alpha()
        stripe_h = max(24.0, float(self.cfg.get("stripeHeight", 110)))
        period = stripe_h * len(colors)

        manual_offset = float(self.cfg.get("stripeOffsetY", 0))
        scroll_offset = self.scroll_phase_y if self.cfg.get("stripeScrollSync", True) else 0.0
        total_offset = (manual_offset + scroll_offset) % period

        # 从 y - total_offset 开始铺满整个可视区域
        cur_y = y - total_offset
        idx = 0
        end_y = y + avail_h + stripe_h
        while cur_y < end_y:
            r, g, b, a = hex_to_rgba(colors[idx % len(colors)], alpha)
            Quartz.CGContextSetRGBFillColor(ctx, r, g, b, a)
            Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(x, cur_y, col_w, stripe_h))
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
        win_h = max(48.0, float(self.cfg.get("windowHeight", 150)))
        win_y = float(self.cfg.get("windowY", y + avail_h * 0.4))
        half_h = win_h / 2.0
        slot_top = max(y, min(y + avail_h - win_h, win_y - half_h))
        slot_bottom = slot_top + win_h

        frosted = bool(self.cfg.get("windowFrosted", True))
        clear_slot = bool(self.cfg.get("windowClearSlot", True))
        dark = bool(self.cfg.get("darkMode", False))
        intensity = max(4.0, min(50.0, float(self.cfg.get("intensity", 16))))

        top_h = max(0.0, slot_top - y)
        bot_h = max(0.0, (y + avail_h) - slot_bottom)

        if not frosted:
            # 经典暗色压暗模式
            dim_alpha = min(0.72, 0.22 + (intensity / 100.0) * 0.90)
            Quartz.CGContextSetRGBFillColor(ctx, 0.05, 0.06, 0.09, dim_alpha)
            if top_h > 0:
                Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(x, y, col_w, top_h))
            if bot_h > 0:
                Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(x, slot_bottom, col_w, bot_h))
        else:
            # 柔光毛玻璃质感增强：叠一层极轻的冷灰雾面色调中和发白感
            if dark:
                tint = (0.04, 0.05, 0.08, min(0.32, 0.10 + (intensity / 100.0) * 0.38))
            else:
                tint = (0.08, 0.11, 0.17, min(0.14, 0.03 + (intensity / 100.0) * 0.20))
            Quartz.CGContextSetRGBFillColor(ctx, *tint)
            if top_h > 0:
                Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(x, y, col_w, top_h))
            if bot_h > 0:
                Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(x, slot_bottom, col_w, bot_h))

        # 若关闭“视窗纯透明”，则给中间阅读槽加轻微柔和底色
        if not clear_slot:
            colors = get_active_colors(self.cfg)
            slot_alpha = min(0.22, (intensity / 100.0) * 0.42)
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

        self.window = AppKit.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            self.screen_frame,
            AppKit.NSWindowStyleMaskBorderless,
            AppKit.NSBackingStoreBuffered,
            False,
        )
        self.window.setOpaque_(False)
        self.window.setBackgroundColor_(AppKit.NSColor.clearColor())
        self.window.setHasShadow_(False)
        self.window.setIgnoresMouseEvents_(True)
        # 浮于普通应用之上，但远低于控制面板（NSPopUpMenuWindowLevel = 101）
        self.window.setLevel_(AppKit.NSFloatingWindowLevel)
        self.window.setCollectionBehavior_(
            AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
            | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
            | AppKit.NSWindowCollectionBehaviorStationary
            | AppKit.NSWindowCollectionBehaviorIgnoresCycle
        )

        bounds = AppKit.NSMakeRect(0, 0, self.screen_frame.size.width, self.screen_frame.size.height)
        self.root_view = AppKit.NSView.alloc().initWithFrame_(bounds)
        self.window.setContentView_(self.root_view)

        # 原生毛玻璃上下遮罩
        self.top_blur = self._make_blur_view()
        self.bottom_blur = self._make_blur_view()
        self.root_view.addSubview_(self.top_blur)
        self.root_view.addSubview_(self.bottom_blur)

        # 矢量透卡绘制层（位于毛玻璃上方，叠加柔雾色调与立体渐变边框）
        self.canvas = OverlayCanvasView.alloc().initWithFrame_(bounds)
        self.root_view.addSubview_(self.canvas)

        self.refresh()

    def _make_blur_view(self):
        v = AppKit.NSVisualEffectView.alloc().initWithFrame_(AppKit.NSZeroRect)
        v.setBlendingMode_(AppKit.NSVisualEffectBlendingModeBehindWindow)
        v.setState_(AppKit.NSVisualEffectStateActive)
        v.setMaterial_(AppKit.NSVisualEffectMaterialPopover)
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
        top_m = max(0.0, float(self.cfg.get("topMargin", 56)))
        avail_h = max(10.0, h - top_m)

        if self.cfg.get("scope", "center") == "full":
            x, col_w = 0.0, w
        else:
            col_w = min(w, max(320.0, float(self.cfg.get("width", 1000))))
            x = (w - col_w) / 2.0 + float(self.cfg.get("offsetX", 0))

        win_h = max(48.0, float(self.cfg.get("windowHeight", 150)))
        win_y = float(self.cfg.get("windowY", top_m + avail_h * 0.4))
        slot_top = max(top_m, min(top_m + avail_h - win_h, win_y - win_h / 2.0))
        slot_bottom = slot_top + win_h

        top_mask_h = max(0.0, slot_top - top_m)
        top_mask_cocoa_y = h - slot_top
        bottom_mask_h = max(0.0, h - slot_bottom)
        bottom_mask_cocoa_y = 0.0

        dark = bool(self.cfg.get("darkMode", False))
        material = (
            AppKit.NSVisualEffectMaterialHUDWindow
            if dark
            else AppKit.NSVisualEffectMaterialPopover
        )
        appearance_name = (
            AppKit.NSAppearanceNameVibrantDark
            if dark
            else AppKit.NSAppearanceNameVibrantLight
        )
        appearance = AppKit.NSAppearance.appearanceNamed_(appearance_name)

        intensity = max(4.0, min(50.0, float(self.cfg.get("intensity", 16))))
        # 克制的通透毛玻璃强度，不再死白发灰
        blur_alpha = min(0.88, 0.46 + (intensity / 100.0) * 0.85)

        for view, rect, visible in [
            (self.top_blur, AppKit.NSMakeRect(x, top_mask_cocoa_y, col_w, top_mask_h), top_mask_h > 1.0),
            (self.bottom_blur, AppKit.NSMakeRect(x, bottom_mask_cocoa_y, col_w, bottom_mask_h), bottom_mask_h > 1.0),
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

        top_m = max(0.0, float(self.cfg.get("topMargin", 56)))
        if py_flipped < top_m or py_flipped > sf.size.height:
            return False

        if self.cfg.get("scope", "center") == "full":
            return 0.0 <= px <= sf.size.width

        col_w = min(sf.size.width, max(320.0, float(self.cfg.get("width", 1000))))
        x = (sf.size.width - col_w) / 2.0 + float(self.cfg.get("offsetX", 0))
        return x <= px <= x + col_w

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
