# -*- coding: utf-8 -*-
"""ADHD-Tint macOS 悬浮调节面板（C3 玻璃白轻盈感 + C4 紧凑顶栏，一体式滑块条，全程零 px）。"""

import AppKit
import Foundation
import Quartz
import objc

from config import (
    BUILTIN_PALETTES,
    I18N,
    PALETTE_ORDER,
    QUICK_SWATCHES,
    add_custom_palette,
    delete_custom_palette,
    find_custom_palette,
    hex_to_rgba,
    hue_to_hex,
    shuffle_active_colors,
)
from vision_sync import (
    has_screen_capture_permission,
    request_screen_capture_permission,
)


def _c(hex_str, alpha=1.0):
    r, g, b, _ = hex_to_rgba(hex_str, 1.0)
    return AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, b, alpha)


def _draw_text(text, rect, size=11.5, weight=None, color_hex="#24262D", alpha=1.0, align=AppKit.NSTextAlignmentLeft):
    if not text:
        return
    if weight is None:
        weight = AppKit.NSFontWeightRegular
    font = AppKit.NSFont.systemFontOfSize_weight_(size, weight)
    pstyle = AppKit.NSMutableParagraphStyle.alloc().init()
    pstyle.setAlignment_(align)
    pstyle.setLineBreakMode_(AppKit.NSLineBreakByTruncatingTail)
    attrs = {
        AppKit.NSFontAttributeName: font,
        AppKit.NSForegroundColorAttributeName: _c(color_hex, alpha),
        AppKit.NSParagraphStyleAttributeName: pstyle,
    }
    ns_str = Foundation.NSString.stringWithString_(str(text))
    text_sz = ns_str.sizeWithAttributes_(attrs)
    y = rect.origin.y + (rect.size.height - text_sz.height) / 2.0 - 0.5
    draw_r = AppKit.NSMakeRect(rect.origin.x, y, rect.size.width, text_sz.height + 2.0)
    ns_str.drawInRect_withAttributes_(draw_r, attrs)


class FlippedGlassView(AppKit.NSView):
    def isFlipped(self):
        return True

    def drawRect_(self, dirtyRect):
        _c("#FFFFFF").setFill()
        AppKit.NSRectFill(self.bounds())


class CardBoxView(AppKit.NSView):
    def initWithFrame_(self, frame):
        self = objc.super(CardBoxView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.bg_hex = "#F7F8FA"
        self.bd_hex = "#E5E7ED"
        self.radius = 8.0
        return self

    def isFlipped(self):
        return True

    def drawRect_(self, dirtyRect):
        b = self.bounds()
        r = AppKit.NSMakeRect(0.5, 0.5, b.size.width - 1.0, b.size.height - 1.0)
        p = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(r, self.radius, self.radius)
        _c(self.bg_hex).setFill()
        p.fill()
        _c(self.bd_hex).setStroke()
        p.setLineWidth_(1.0)
        p.stroke()


class HairlineView(AppKit.NSView):
    def isFlipped(self):
        return True

    def drawRect_(self, dirtyRect):
        _c("#F0F1F5").setFill()
        AppKit.NSRectFill(self.bounds())


class BrandMiniIconView(AppKit.NSView):
    """顶栏 22x22 品牌三色小图标。"""

    def isFlipped(self):
        return True

    def drawRect_(self, dirtyRect):
        r = AppKit.NSMakeRect(0.5, 0.5, 21.0, 21.0)
        p = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(r, 5.5, 5.5)
        _c("#FFFFFF").setFill()
        p.fill()
        _c("#E3E5EC").setStroke()
        p.setLineWidth_(1.0)
        p.stroke()

        for x, y, w, hx in [
            (4.5, 5.0, 9.2, "#D96B38"),
            (4.5, 9.6, 12.2, "#E5AF37"),
            (4.5, 14.2, 8.6, "#7E9A7A"),
        ]:
            bp = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                AppKit.NSMakeRect(x, y, w, 2.7), 1.35, 1.35
            )
            _c(hx).setFill()
            bp.fill()


class CompactModeSegmentView(AppKit.NSView):
    """C4 紧凑顶栏内嵌模式双切换（彩色透卡 / 专注视窗）。"""

    def initWithFrame_(self, frame):
        self = objc.super(CompactModeSegmentView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.labels = ["彩色透卡", "专注视窗"]
        self.selected_idx = 0
        self.on_select = None
        return self

    def isFlipped(self):
        return True

    def drawRect_(self, dirtyRect):
        b = self.bounds()
        w, h = b.size.width, b.size.height
        outer = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            AppKit.NSMakeRect(0.5, 0.5, w - 1.0, h - 1.0), 8.0, 8.0
        )
        _c("#F4F5F8").setFill()
        outer.fill()
        _c("#ECEEF2").setStroke()
        outer.setLineWidth_(1.0)
        outer.stroke()

        pad = 2.5
        seg_w = (w - pad * 2.0 - 2.0) / 2.0
        for i in (0, 1):
            sx = pad + i * (seg_w + 2.0)
            sr = AppKit.NSMakeRect(sx, pad, seg_w, h - pad * 2.0)
            is_sel = (self.selected_idx == i)
            if is_sel:
                sp = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(sr, 6.0, 6.0)
                _c("#FFFFFF").setFill()
                sp.fill()
                _c("#E3E5EC").setStroke()
                sp.setLineWidth_(1.0)
                sp.stroke()
            _draw_text(
                self.labels[i],
                sr,
                size=11.5,
                weight=AppKit.NSFontWeightSemibold if is_sel else AppKit.NSFontWeightMedium,
                color_hex="#1A1B1F" if is_sel else "#70737E",
                align=AppKit.NSTextAlignmentCenter,
            )

    def mouseUp_(self, event):
        pt = self.convertPoint_fromView_(event.locationInWindow(), None)
        idx = 1 if pt.x >= self.bounds().size.width / 2.0 else 0
        if idx != self.selected_idx:
            self.selected_idx = idx
            self.setNeedsDisplay_(True)
        if self.on_select:
            self.on_select(idx)


class GlassChipButton(AppKit.NSView):
    """C3 极简玻璃白圆角轻按钮（支持标准/激活/确认/链接/禁用态）。"""

    def initWithFrame_(self, frame):
        self = objc.super(GlassChipButton, self).initWithFrame_(frame)
        if self is None:
            return None
        self.title = ""
        self.right_text = ""
        self.variant = "normal"  # "normal" | "power_on" | "confirm" | "hide" | "action_tile"
        self.enabled = True
        self.on_click = None
        return self

    def isFlipped(self):
        return True

    def drawRect_(self, dirtyRect):
        b = self.bounds()
        r = AppKit.NSMakeRect(0.5, 0.5, b.size.width - 1.0, b.size.height - 1.0)
        rad = 7.5 if self.variant == "action_tile" else 7.0
        p = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(r, rad, rad)

        if not self.enabled:
            bg, bd, fg = "#FAFAFC", "#EFF0F4", "#B2B6C2"
            wt = AppKit.NSFontWeightRegular
        elif self.variant == "confirm":
            bg, bd, fg = "#2D3039", "#2D3039", "#FFFFFF"
            wt = AppKit.NSFontWeightSemibold
        elif self.variant == "power_on":
            bg, bd, fg = "#F0F2F7", "#CFD4DF", "#1A1B1F"
            wt = AppKit.NSFontWeightSemibold
        elif self.variant == "hide":
            bg, bd, fg = "#FFFFFF", "#D8DBE3", "#1A1B1F"
            wt = AppKit.NSFontWeightSemibold
        elif self.variant == "action_tile":
            bg, bd, fg = "#FFFFFF", "#E4E6EC", "#3A3E48"
            wt = AppKit.NSFontWeightRegular
        else:
            bg, bd, fg = "#FFFFFF", "#E4E6EC", "#565963"
            wt = AppKit.NSFontWeightMedium

        _c(bg).setFill()
        p.fill()
        _c(bd).setStroke()
        p.setLineWidth_(1.0)
        p.stroke()

        if self.variant == "action_tile":
            _draw_text(
                self.title,
                AppKit.NSMakeRect(10.0, 0.0, b.size.width - 20.0, b.size.height),
                size=11.5,
                weight=wt,
                color_hex=fg,
                align=AppKit.NSTextAlignmentLeft,
            )
            if self.right_text:
                _draw_text(
                    self.right_text,
                    AppKit.NSMakeRect(10.0, 0.0, b.size.width - 20.0, b.size.height),
                    size=10.5,
                    weight=AppKit.NSFontWeightRegular,
                    color_hex="#8E929E" if self.enabled else "#C0C4CE",
                    align=AppKit.NSTextAlignmentRight,
                )
        else:
            _draw_text(
                self.title,
                AppKit.NSMakeRect(4.0, 0.0, b.size.width - 8.0, b.size.height),
                size=11.0 if self.variant != "hide" else 11.5,
                weight=wt,
                color_hex=fg,
                align=AppKit.NSTextAlignmentCenter,
            )

    def mouseUp_(self, event):
        if self.enabled and self.on_click:
            self.on_click()


class SwatchChipView(AppKit.NSView):
    """C3 集成勾选色块：点右下角小圆标切换启用/禁用，点主体展开内联选色抽屉。"""

    def initWithFrame_(self, frame):
        self = objc.super(SwatchChipView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.hex_color = "#2563eb"
        self.is_enabled = True
        self.is_selected = False
        self.chip_index = 0
        self.on_pick = None
        self.on_toggle = None
        return self

    def isFlipped(self):
        return True

    def drawRect_(self, dirtyRect):
        b = self.bounds()
        w, h = b.size.width, b.size.height
        r, g, bl, _ = hex_to_rgba(self.hex_color, 1.0)
        alpha = 0.94 if self.is_enabled else 0.27

        if self.is_selected:
            outer = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                AppKit.NSMakeRect(1.0, 1.0, w - 2.0, h - 2.0), 7.5, 7.5
            )
            _c("#FFFFFF").setFill()
            outer.fill()
            _c("#484C58").setStroke()
            outer.setLineWidth_(1.5)
            outer.stroke()

            inner = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                AppKit.NSMakeRect(3.0, 3.0, w - 6.0, h - 6.0), 5.5, 5.5
            )
            AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, bl, alpha).setFill()
            inner.fill()
        else:
            p = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                AppKit.NSMakeRect(1.0, 1.0, w - 2.0, h - 2.0), 7.0, 7.0
            )
            AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, bl, alpha).setFill()
            p.fill()
            if self.is_enabled:
                AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(0.0, 0.0, 0.0, 0.08).setStroke()
                p.setLineWidth_(0.9)
            else:
                _c("#CFD3DC").setStroke()
                p.setLineWidth_(1.0)
                p.setLineDash_count_phase_([3.0, 2.0], 2, 0.0)
            p.stroke()

        # 右下角内置极简小圆标
        bx, by = w - 14.5, h - 14.5
        badge = AppKit.NSBezierPath.bezierPathWithOvalInRect_(AppKit.NSMakeRect(bx, by, 11.0, 11.0))
        if self.is_enabled:
            AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(1.0, 1.0, 1.0, 0.93).setFill()
            badge.fill()
            chk = AppKit.NSBezierPath.bezierPath()
            chk.moveToPoint_(AppKit.NSMakePoint(bx + 2.8, by + 5.7))
            chk.lineToPoint_(AppKit.NSMakePoint(bx + 4.8, by + 7.7))
            chk.lineToPoint_(AppKit.NSMakePoint(bx + 8.3, by + 3.6))
            chk.setLineCapStyle_(AppKit.NSLineCapStyleRound)
            chk.setLineJoinStyle_(AppKit.NSLineJoinStyleRound)
            chk.setLineWidth_(1.4)
            AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, bl, 1.0).setStroke()
            chk.stroke()
        else:
            AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(1.0, 1.0, 1.0, 0.78).setFill()
            badge.fill()
            _c("#B8BDC9").setStroke()
            badge.setLineWidth_(1.0)
            badge.stroke()

    def mouseUp_(self, event):
        pt = self.convertPoint_fromView_(event.locationInWindow(), None)
        b = self.bounds()
        if pt.x >= b.size.width - 20.0 and pt.y >= b.size.height - 18.0:
            if self.on_toggle:
                self.on_toggle(self.chip_index)
        else:
            if self.on_pick:
                self.on_pick(self.chip_index)


class FillSliderView(AppKit.NSView):
    """C3 控制中心一体式厚滑块条（点击/拖动/滚轮调参，全程零 px）。"""

    def initWithFrame_(self, frame):
        self = objc.super(FillSliderView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.min_val = 0
        self.max_val = 100
        self.val = 50
        self.label = ""
        self.right_text = ""
        self.enabled = True
        self.on_change = None
        return self

    def isFlipped(self):
        return True

    def drawRect_(self, dirtyRect):
        b = self.bounds()
        w, h = b.size.width, b.size.height
        rect = AppKit.NSMakeRect(0.5, 0.5, w - 1.0, h - 1.0)
        clip = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(rect, 7.5, 7.5)

        AppKit.NSGraphicsContext.saveGraphicsState()
        clip.addClip()
        _c("#F5F6F9" if self.enabled else "#FAFAFC").setFill()
        AppKit.NSRectFill(rect)

        span = max(1, self.max_val - self.min_val)
        ratio = max(0.0, min(1.0, float(self.val - self.min_val) / float(span)))
        fill_w = rect.size.width * ratio
        if fill_w > 0.5:
            _c("#E5E8F0" if self.enabled else "#EFF0F5").setFill()
            AppKit.NSRectFill(AppKit.NSMakeRect(rect.origin.x, rect.origin.y, fill_w, rect.size.height))
        AppKit.NSGraphicsContext.restoreGraphicsState()

        _c("#EAECEF" if self.enabled else "#F0F1F5").setStroke()
        clip.setLineWidth_(1.0)
        clip.stroke()

        left_w = w - (52.0 if self.right_text else 18.0)
        _draw_text(
            self.label,
            AppKit.NSMakeRect(10.0, 0.0, max(20.0, left_w), h),
            size=11.5,
            weight=AppKit.NSFontWeightMedium,
            color_hex="#24262D" if self.enabled else "#A6AAB6",
            align=AppKit.NSTextAlignmentLeft,
        )
        if self.right_text:
            _draw_text(
                self.right_text,
                AppKit.NSMakeRect(10.0, 0.0, w - 20.0, h),
                size=10.5,
                weight=AppKit.NSFontWeightRegular,
                color_hex="#757986" if self.enabled else "#B4B8C4",
                align=AppKit.NSTextAlignmentRight,
            )

    @objc.python_method
    def _update_from_event(self, event):
        if not self.enabled:
            return
        pt = self.convertPoint_fromView_(event.locationInWindow(), None)
        w = max(1.0, self.bounds().size.width - 4.0)
        ratio = max(0.0, min(1.0, (pt.x - 2.0) / w))
        nv = int(round(self.min_val + ratio * (self.max_val - self.min_val)))
        if nv != self.val:
            self.val = nv
            self.setNeedsDisplay_(True)
            if self.on_change:
                self.on_change(nv)

    def mouseDown_(self, event):
        self._update_from_event(event)

    def mouseDragged_(self, event):
        self._update_from_event(event)

    def scrollWheel_(self, event):
        if not self.enabled:
            return
        dy = float(event.scrollingDeltaY())
        if abs(dy) < 0.2:
            return
        step = max(1, (self.max_val - self.min_val) // 25)
        nv = max(self.min_val, min(self.max_val, self.val + (step if dy > 0 else -step)))
        if nv != self.val:
            self.val = nv
            self.setNeedsDisplay_(True)
            if self.on_change:
                self.on_change(nv)


class ToggleTileView(AppKit.NSView):
    """C3 玻璃白轻盈方格开关（无黑大块，淡雾激活 + 右侧小勾框）。"""

    def initWithFrame_(self, frame):
        self = objc.super(ToggleTileView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.label = ""
        self.checked = False
        self.on_toggle = None
        return self

    def isFlipped(self):
        return True

    def drawRect_(self, dirtyRect):
        b = self.bounds()
        w, h = b.size.width, b.size.height
        rect = AppKit.NSMakeRect(0.5, 0.5, w - 1.0, h - 1.0)
        p = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(rect, 7.5, 7.5)
        _c("#F2F4F8" if self.checked else "#FFFFFF").setFill()
        p.fill()
        _c("#CFD4DF" if self.checked else "#E4E6EC").setStroke()
        p.setLineWidth_(1.0)
        p.stroke()

        _draw_text(
            self.label,
            AppKit.NSMakeRect(10.0, 0.0, w - 34.0, h),
            size=11.5,
            weight=AppKit.NSFontWeightSemibold if self.checked else AppKit.NSFontWeightRegular,
            color_hex="#1A1B1F" if self.checked else "#5F636E",
            align=AppKit.NSTextAlignmentLeft,
        )

        bx, by = w - 23.0, (h - 14.0) / 2.0
        cbox = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            AppKit.NSMakeRect(bx, by, 14.0, 14.0), 4.0, 4.0
        )
        if self.checked:
            _c("#2D3039").setFill()
            cbox.fill()
            chk = AppKit.NSBezierPath.bezierPath()
            chk.moveToPoint_(AppKit.NSMakePoint(bx + 3.4, by + 7.2))
            chk.lineToPoint_(AppKit.NSMakePoint(bx + 6.0, by + 9.8))
            chk.lineToPoint_(AppKit.NSMakePoint(bx + 10.6, by + 4.4))
            chk.setLineCapStyle_(AppKit.NSLineCapStyleRound)
            chk.setLineJoinStyle_(AppKit.NSLineJoinStyleRound)
            chk.setLineWidth_(1.45)
            _c("#FFFFFF").setStroke()
            chk.stroke()
        else:
            _c("#FFFFFF").setFill()
            cbox.fill()
            _c("#CFD3DC").setStroke()
            cbox.setLineWidth_(1.2)
            cbox.stroke()

    def mouseUp_(self, event):
        self.checked = not self.checked
        self.setNeedsDisplay_(True)
        if self.on_toggle:
            self.on_toggle(self.checked)


class SwatchDotView(AppKit.NSView):
    def initWithFrame_(self, frame):
        self = objc.super(SwatchDotView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.hex_color = "#2563eb"
        self.is_active = False
        self.on_pick = None
        return self

    def isFlipped(self):
        return True

    def drawRect_(self, dirtyRect):
        b = self.bounds()
        rect = AppKit.NSMakeRect(2.5, 2.5, b.size.width - 5.0, b.size.height - 5.0)
        p = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(rect, 5.0, 5.0)
        _c(self.hex_color).setFill()
        p.fill()
        if self.is_active:
            _c("#FFFFFF").setStroke()
            p.setLineWidth_(1.8)
            p.stroke()
            outer = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                AppKit.NSMakeRect(1.0, 1.0, b.size.width - 2.0, b.size.height - 2.0), 6.0, 6.0
            )
            _c("#3E424D").setStroke()
            outer.setLineWidth_(1.3)
            outer.stroke()
        else:
            AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(0.0, 0.0, 0.0, 0.09).setStroke()
            p.setLineWidth_(0.8)
            p.stroke()

    def mouseUp_(self, event):
        if self.on_pick:
            self.on_pick(self.hex_color)


class RainbowHueBarView(AppKit.NSView):
    def initWithFrame_(self, frame):
        self = objc.super(RainbowHueBarView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.thumb_pos = None
        self.on_hue_pick = None
        return self

    def isFlipped(self):
        return True

    def drawRect_(self, dirtyRect):
        b = self.bounds()
        w, h = b.size.width, b.size.height
        bar_h = 9.0
        bar_y = (h - bar_h) / 2.0
        rect = AppKit.NSMakeRect(0.5, bar_y, w - 1.0, bar_h)
        p = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(rect, 4.5, 4.5)

        colors = [
            _c("#F05C5C"), _c("#F4BA42"), _c("#5AC874"), _c("#3CBED4"),
            _c("#5488EC"), _c("#AC6CEA"), _c("#EC5E9C"),
        ]
        grad = AppKit.NSGradient.alloc().initWithColors_(colors)
        grad.drawInBezierPath_angle_(p, 0.0)
        AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(0.0, 0.0, 0.0, 0.10).setStroke()
        p.setLineWidth_(0.8)
        p.stroke()

        if self.thumb_pos is not None:
            tx = max(6.5, min(w - 6.5, self.thumb_pos * w))
            knob = AppKit.NSBezierPath.bezierPathWithOvalInRect_(
                AppKit.NSMakeRect(tx - 5.5, (h - 11.0) / 2.0, 11.0, 11.0)
            )
            _c("#FFFFFF").setFill()
            knob.fill()
            _c("#3E424D").setStroke()
            knob.setLineWidth_(1.5)
            knob.stroke()

    @objc.python_method
    def _pick(self, event):
        pt = self.convertPoint_fromView_(event.locationInWindow(), None)
        ratio = max(0.0, min(1.0, pt.x / max(1.0, self.bounds().size.width)))
        self.thumb_pos = ratio
        self.setNeedsDisplay_(True)
        if self.on_hue_pick:
            self.on_hue_pick(hue_to_hex(ratio * 0.94))

    def mouseDown_(self, event):
        self._pick(event)

    def mouseDragged_(self, event):
        self._pick(event)


class FloatingMiniPillView(AppKit.NSView):
    """面板收起后的极简 C3 玻璃白悬浮微标（可任意拖动贴边，防刘海屏/菜单栏挤占找不到入口）。"""

    def initWithFrame_(self, frame):
        self = objc.super(FloatingMiniPillView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.is_active = True
        self.on_click = None
        self.on_right_click = None
        self._drag_origin_screen = None
        self._win_origin_start = None
        self._did_drag = False
        return self

    def isFlipped(self):
        return True

    def isOpaque(self):
        return False

    def drawRect_(self, dirtyRect):
        b = self.bounds()
        w, h = b.size.width, b.size.height
        rect = AppKit.NSMakeRect(2.0, 2.0, w - 4.0, h - 4.0)
        p = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(rect, 11.0, 11.0)
        _c("#FFFFFF", 0.95).setFill()
        p.fill()
        _c("#D8DCE6" if self.is_active else "#E4E6EC").setStroke()
        p.setLineWidth_(1.1)
        p.stroke()

        # 三色品牌条（暂停态转为轻暖灰）
        bars = [
            (9.5, 11.5, 13.5, "#D96B38" if self.is_active else "#AEB3BF"),
            (9.5, 17.0, 19.0, "#E5AF37" if self.is_active else "#C4C8D2"),
            (9.5, 22.5, 12.5, "#7E9A7A" if self.is_active else "#AEB3BF"),
        ]
        for bx, by, bw, col in bars:
            _c(col).setFill()
            AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                AppKit.NSMakeRect(bx, by, bw, 3.4), 1.7, 1.7
            ).fill()

        # 右下角极小状态点
        dot_col = "#10B981" if self.is_active else "#C2C6D1"
        _c("#FFFFFF").setFill()
        AppKit.NSBezierPath.bezierPathWithOvalInRect_(AppKit.NSMakeRect(w - 11.5, h - 11.5, 7.5, 7.5)).fill()
        _c(dot_col).setFill()
        AppKit.NSBezierPath.bezierPathWithOvalInRect_(AppKit.NSMakeRect(w - 10.2, h - 10.2, 5.0, 5.0)).fill()

    def mouseDown_(self, event):
        self._did_drag = False
        self._drag_origin_screen = AppKit.NSEvent.mouseLocation()
        win = self.window()
        if win is not None:
            self._win_origin_start = win.frame().origin

    def mouseDragged_(self, event):
        win = self.window()
        if win is None or self._drag_origin_screen is None or self._win_origin_start is None:
            return
        cur = AppKit.NSEvent.mouseLocation()
        dx = cur.x - self._drag_origin_screen.x
        dy = cur.y - self._drag_origin_screen.y
        if abs(dx) >= 3.0 or abs(dy) >= 3.0:
            self._did_drag = True
        if self._did_drag:
            win.setFrameOrigin_(
                AppKit.NSMakePoint(self._win_origin_start.x + dx, self._win_origin_start.y + dy)
            )

    def mouseUp_(self, event):
        if not self._did_drag and self.on_click:
            self.on_click()
        self._drag_origin_screen = None
        self._win_origin_start = None
        self._did_drag = False

    def rightMouseUp_(self, event):
        if self.on_right_click:
            self.on_right_click(self, event)


class ControlPanelController(AppKit.NSObject):
    """永远悬浮于全屏透卡之上的 C3 玻璃白 + C4 紧凑顶栏原生控制面板。"""

    PANEL_W = 352.0
    PAD = 13.0

    def initWithConfig_onChange_onResetScroll_(self, cfg, on_change, on_reset_scroll=None):
        self = objc.super(ControlPanelController, self).init()
        if self is None:
            return None
        self.cfg = cfg
        self.on_change = on_change
        self.on_reset_scroll = on_reset_scroll
        self.on_pill_menu = None
        self.editing_chip_idx = None
        self.save_bar_open = False
        self.pill_manually_hidden = False
        self.palette_keys = []
        self._build_panel()
        self._build_mini_pill()
        self.sync_ui()
        return self

    @objc.python_method
    def _t(self, key):
        lang = self.cfg.get("lang", "zh")
        return I18N.get(lang, I18N["zh"]).get(key, key)

    @objc.python_method
    def _make_label(self, size=11.0, color="#8B8F9B", align=AppKit.NSTextAlignmentRight):
        lbl = AppKit.NSTextField.labelWithString_("")
        lbl.setFont_(AppKit.NSFont.systemFontOfSize_(size))
        lbl.setTextColor_(_c(color))
        lbl.setAlignment_(align)
        lbl.setLineBreakMode_(AppKit.NSLineBreakByTruncatingTail)
        return lbl

    @objc.python_method
    def _build_panel(self):
        screen = AppKit.NSScreen.mainScreen()
        sf = screen.visibleFrame() if screen else AppKit.NSMakeRect(0, 0, 1440, 900)
        init_h = 370.0
        px = sf.origin.x + sf.size.width - self.PANEL_W - 24.0
        py = sf.origin.y + sf.size.height - init_h - 24.0

        # 标准高度标题栏（去除过窄的 UtilityWindow 风格），依然保持全空间置顶悬浮
        style = (
            AppKit.NSWindowStyleMaskTitled
            | AppKit.NSWindowStyleMaskClosable
        )
        self.panel = AppKit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            AppKit.NSMakeRect(px, py, self.PANEL_W, init_h),
            style,
            AppKit.NSBackingStoreBuffered,
            False,
        )
        self.panel.setFloatingPanel_(True)
        self.panel.setBecomesKeyOnlyIfNeeded_(False)
        self.panel.setHidesOnDeactivate_(False)
        self.panel.setReleasedWhenClosed_(False)
        self.panel.setLevel_(AppKit.NSPopUpMenuWindowLevel)
        self.panel.setCollectionBehavior_(
            AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
            | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
        )
        # 强制浅色玻璃白外观，防止系统深色主题下文字反白
        aqua = AppKit.NSAppearance.appearanceNamed_(AppKit.NSAppearanceNameAqua)
        if aqua:
            self.panel.setAppearance_(aqua)
        self.panel.setBackgroundColor_(_c("#FFFFFF"))
        self.panel.setDelegate_(self)

        self.root = FlippedGlassView.alloc().initWithFrame_(AppKit.NSMakeRect(0, 0, self.PANEL_W, init_h))
        self.panel.setContentView_(self.root)

        # 1. C4 紧凑顶栏
        self.brand_icon = BrandMiniIconView.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.mode_seg = CompactModeSegmentView.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.mode_seg.on_select = self._on_mode_selected

        self.lang_btn = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.lang_btn.on_click = self._on_toggle_lang

        self.power_btn = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.power_btn.on_click = self._on_toggle_enabled

        for v in (self.brand_icon, self.mode_seg, self.lang_btn, self.power_btn):
            self.root.addSubview_(v)

        # 2. 配色行
        self.pal_popup = AppKit.NSPopUpButton.alloc().initWithFrame_pullsDown_(AppKit.NSZeroRect, False)
        self.pal_popup.setTarget_(self)
        self.pal_popup.setAction_("onPaletteChanged:")
        self.pal_popup.setFont_(AppKit.NSFont.systemFontOfSize_(11.5))

        self.shuffle_btn = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.shuffle_btn.on_click = self._on_shuffle

        self.save_pal_btn = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.save_pal_btn.on_click = self._on_toggle_save_bar

        self.del_or_reset_btn = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.del_or_reset_btn.on_click = self._on_del_or_reset

        for v in (self.pal_popup, self.shuffle_btn, self.save_pal_btn, self.del_or_reset_btn):
            self.root.addSubview_(v)

        # 3. 5 枚集成勾选色块
        self.color_chips = []
        for i in range(5):
            chip = SwatchChipView.alloc().initWithFrame_(AppKit.NSZeroRect)
            chip.chip_index = i
            chip.on_pick = self._on_chip_clicked
            chip.on_toggle = self._on_chip_toggle_flag
            self.root.addSubview_(chip)
            self.color_chips.append(chip)

        # 动态区 A：内联收藏条
        self.save_bar = CardBoxView.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.save_input = AppKit.NSTextField.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.save_input.setFont_(AppKit.NSFont.systemFontOfSize_(11.5))
        self.save_input.setBezelStyle_(AppKit.NSTextFieldRoundedBezel)
        self.save_input.setTarget_(self)
        self.save_input.setAction_("onSaveInputReturn:")
        self.save_ok_btn = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.save_ok_btn.variant = "confirm"
        self.save_ok_btn.on_click = self._on_confirm_save
        self.save_cancel_btn = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.save_cancel_btn.on_click = self._on_cancel_save
        for v in (self.save_input, self.save_ok_btn, self.save_cancel_btn):
            self.save_bar.addSubview_(v)
        self.root.addSubview_(self.save_bar)

        # 动态区 B：内联极简选色抽屉
        self.picker_drawer = CardBoxView.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.picker_title_lbl = self._make_label(11.5, "#343740", AppKit.NSTextAlignmentLeft)
        self.picker_title_lbl.setFont_(AppKit.NSFont.systemFontOfSize_weight_(11.5, AppKit.NSFontWeightSemibold))
        self.picker_done_btn = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.picker_done_btn.variant = "confirm"
        self.picker_done_btn.on_click = self._on_close_picker
        self.picker_drawer.addSubview_(self.picker_title_lbl)
        self.picker_drawer.addSubview_(self.picker_done_btn)

        self.swatch_dots = []
        for hx in QUICK_SWATCHES:
            dot = SwatchDotView.alloc().initWithFrame_(AppKit.NSZeroRect)
            dot.hex_color = hx
            dot.on_pick = self._on_swatch_picked
            self.picker_drawer.addSubview_(dot)
            self.swatch_dots.append(dot)

        self.rainbow_bar = RainbowHueBarView.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.rainbow_bar.on_hue_pick = self._on_swatch_picked
        self.picker_drawer.addSubview_(self.rainbow_bar)
        self.root.addSubview_(self.picker_drawer)

        # 动态区 C：macOS 录屏权限友好提示条
        self.perm_bar = CardBoxView.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.perm_bar.bg_hex = "#FFFBEB"
        self.perm_bar.bd_hex = "#FDE68A"
        self.perm_lbl = self._make_label(10.5, "#92400E", AppKit.NSTextAlignmentLeft)
        self.perm_btn = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.perm_btn.on_click = self._on_grant_perm
        self.perm_bar.addSubview_(self.perm_lbl)
        self.perm_bar.addSubview_(self.perm_btn)
        self.root.addSubview_(self.perm_bar)

        # 4. 共享/专属一体式滑块条与方格开关（全部零 px）
        self.opacity_bar = self._make_bar(5, 100, self._on_opacity_changed)
        self.stripe_h_bar = self._make_bar(4, 68, self._on_stripe_h_changed)
        self.divider_bar = self._make_bar(0, 5, self._on_divider_changed)
        self.stripe_off_bar = self._make_bar(0, 100, self._on_stripe_off_changed)
        self.win_h_bar = self._make_bar(6, 45, self._on_win_h_changed)
        self.width_bar = self._make_bar(20, 100, self._on_width_pct_changed)
        self.posx_bar = self._make_bar(0, 100, self._on_posx_pct_changed)
        self.topm_bar = self._make_bar(0, 25, self._on_topm_changed)
        self.botm_bar = self._make_bar(0, 25, self._on_botm_changed)

        self.sync_tile = self._make_tile(self._on_scroll_sync_toggled)
        self.dark_tile = self._make_tile(self._on_dark_toggled)
        self.frost_tile = self._make_tile(self._on_frost_toggled)
        self.clear_tile = self._make_tile(self._on_clear_toggled)
        self.lock_tile = self._make_tile(self._on_lock_toggled)

        self.reset_full_tile = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.reset_full_tile.variant = "normal"
        self.reset_full_tile.on_click = self._on_reset_full
        self.root.addSubview_(self.reset_full_tile)

        self.step_up_btn = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.step_up_btn.on_click = self._on_step_up
        self.step_down_btn = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.step_down_btn.on_click = self._on_step_down
        self.w_reset_btn = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.w_reset_btn.on_click = self._on_reset_full
        for v in (self.step_up_btn, self.step_down_btn, self.w_reset_btn):
            self.root.addSubview_(v)

        # 5. 底部栏
        self.footer_line = HairlineView.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.hide_btn = GlassChipButton.alloc().initWithFrame_(AppKit.NSZeroRect)
        self.hide_btn.variant = "hide"
        self.hide_btn.on_click = self._on_hide_panel
        self.footer_lbl = self._make_label(11.0, "#8B8F9B", AppKit.NSTextAlignmentRight)
        for v in (self.footer_line, self.hide_btn, self.footer_lbl):
            self.root.addSubview_(v)

    @objc.python_method
    def _make_bar(self, mn, mx, cb):
        b = FillSliderView.alloc().initWithFrame_(AppKit.NSZeroRect)
        b.min_val = mn
        b.max_val = mx
        b.on_change = cb
        self.root.addSubview_(b)
        return b

    @objc.python_method
    def _make_tile(self, cb):
        t = ToggleTileView.alloc().initWithFrame_(AppKit.NSZeroRect)
        t.on_toggle = cb
        self.root.addSubview_(t)
        return t

    @objc.python_method
    def _rebuild_palette_popup(self):
        self.pal_popup.removeAllItems()
        self.palette_keys = []
        cur_key = self.cfg.get("paletteKey", "contrast")
        sel_idx = 0

        for item in self.cfg.get("customPalettes", []):
            key = f"custom:{item['id']}"
            self.pal_popup.addItemWithTitle_(f"★ {item['name']}")
            self.palette_keys.append(key)
            if cur_key == key:
                sel_idx = len(self.palette_keys) - 1

        pal_names = self._t("palettes")
        for key in PALETTE_ORDER:
            self.pal_popup.addItemWithTitle_(pal_names.get(key, key))
            self.palette_keys.append(key)
            if cur_key == key:
                sel_idx = len(self.palette_keys) - 1

        if self.palette_keys:
            self.pal_popup.selectItemAtIndex_(sel_idx)

    @objc.python_method
    def _relayout(self):
        W = self.PANEL_W
        P = self.PAD
        inner_w = W - P * 2.0
        col_gap = 7.0
        col_w = (inner_w - col_gap) / 2.0
        col0_x = P
        col1_x = P + col_w + col_gap

        y = 12.0
        # 1. C4 紧凑顶栏
        self.brand_icon.setFrame_(AppKit.NSMakeRect(P, y + 3.5, 22.0, 22.0))
        lang_w, pow_w = 34.0, 34.0
        seg_x = P + 28.0
        seg_w = inner_w - 28.0 - lang_w - pow_w - 12.0
        self.mode_seg.setFrame_(AppKit.NSMakeRect(seg_x, y, seg_w, 29.0))
        self.lang_btn.setFrame_(AppKit.NSMakeRect(seg_x + seg_w + 6.0, y + 0.5, lang_w, 28.0))
        self.power_btn.setFrame_(AppKit.NSMakeRect(W - P - pow_w, y + 0.5, pow_w, 28.0))
        y += 38.0

        # 2. 配色行（中英文按钮均完整展示不截断）
        shuf_w, save_w, reset_w = 50.0, 44.0, 46.0
        pop_w = inner_w - (shuf_w + save_w + reset_w) - 15.0
        self.pal_popup.setFrame_(AppKit.NSMakeRect(P, y + 1.0, pop_w, 26.0))
        x_shuf = P + pop_w + 5.0
        x_save = x_shuf + shuf_w + 5.0
        x_reset = x_save + save_w + 5.0
        self.shuffle_btn.setFrame_(AppKit.NSMakeRect(x_shuf, y, shuf_w, 27.0))
        self.save_pal_btn.setFrame_(AppKit.NSMakeRect(x_save, y, save_w, 27.0))
        self.del_or_reset_btn.setFrame_(AppKit.NSMakeRect(x_reset, y, reset_w, 27.0))
        y += 35.0

        # 3. 5 枚集成勾选色块
        chip_gap = 6.0
        chip_w = (inner_w - chip_gap * 4.0) / 5.0
        for i, chip in enumerate(self.color_chips):
            chip.setFrame_(AppKit.NSMakeRect(P + i * (chip_w + chip_gap), y, chip_w, 26.0))
        y += 35.0

        # 动态区 A：收藏输入条
        self.save_bar.setHidden_(not self.save_bar_open)
        if self.save_bar_open:
            sb_h = 36.0
            self.save_bar.setFrame_(AppKit.NSMakeRect(P, y, inner_w, sb_h))
            self.save_input.setFrame_(AppKit.NSMakeRect(7.0, 6.0, inner_w - 108.0, 24.0))
            self.save_ok_btn.setFrame_(AppKit.NSMakeRect(inner_w - 96.0, 6.0, 44.0, 24.0))
            self.save_cancel_btn.setFrame_(AppKit.NSMakeRect(inner_w - 48.0, 6.0, 41.0, 24.0))
            y += sb_h + 8.0

        # 动态区 B：内联选色抽屉
        picker_open = self.editing_chip_idx is not None
        self.picker_drawer.setHidden_(not picker_open)
        if picker_open:
            pd_h = 112.0
            self.picker_drawer.setFrame_(AppKit.NSMakeRect(P, y, inner_w, pd_h))
            self.picker_title_lbl.setFrame_(AppKit.NSMakeRect(10.0, 8.0, inner_w - 68.0, 18.0))
            self.picker_done_btn.setFrame_(AppKit.NSMakeRect(inner_w - 52.0, 6.0, 43.0, 22.0))
            dot_s = 22.0
            dot_gap = (inner_w - 18.0 - dot_s * 7.0) / 6.0
            for idx, dot in enumerate(self.swatch_dots):
                row_i, col_i = idx // 7, idx % 7
                dx = 9.0 + col_i * (dot_s + dot_gap)
                dy = 33.0 + row_i * (dot_s + 5.0)
                dot.setFrame_(AppKit.NSMakeRect(dx, dy, dot_s, dot_s))
            self.rainbow_bar.setFrame_(AppKit.NSMakeRect(9.0, 86.0, inner_w - 18.0, 18.0))
            y += pd_h + 8.0

        mode = self.cfg.get("mode", "stripes")
        is_window = (mode == "window")

        # 动态区 C：macOS 录屏权限提示条
        need_perm = (
            not is_window
            and bool(self.cfg.get("stripeScrollSync", True))
            and not has_screen_capture_permission()
        )
        self.perm_bar.setHidden_(not need_perm)
        if need_perm:
            pb_h = 30.0
            self.perm_bar.setFrame_(AppKit.NSMakeRect(P, y, inner_w, pb_h))
            self.perm_lbl.setFrame_(AppKit.NSMakeRect(8.0, 7.0, inner_w - 80.0, 16.0))
            self.perm_btn.setFrame_(AppKit.NSMakeRect(inner_w - 70.0, 4.0, 64.0, 22.0))
            y += pb_h + 8.0

        # 4. 2 列网格排布（严格复刻 Windows C3+C4 布局）
        row_h = 30.0
        row_step = row_h + 7.0

        self.stripe_h_bar.setHidden_(is_window)
        self.divider_bar.setHidden_(is_window)
        self.stripe_off_bar.setHidden_(is_window)
        self.sync_tile.setHidden_(is_window)
        self.reset_full_tile.setHidden_(is_window)

        self.win_h_bar.setHidden_(not is_window)
        self.frost_tile.setHidden_(not is_window)
        self.clear_tile.setHidden_(not is_window)
        self.lock_tile.setHidden_(not is_window)
        self.step_up_btn.setHidden_(not is_window)
        self.step_down_btn.setHidden_(not is_window)
        self.w_reset_btn.setHidden_(not is_window)

        if not is_window:
            # 彩色透卡 5 行 x 2 列 + 底部全宽重置全屏行（含透卡分割线粗细/有无）
            self.opacity_bar.setFrame_(AppKit.NSMakeRect(col0_x, y, col_w, row_h))
            self.stripe_h_bar.setFrame_(AppKit.NSMakeRect(col1_x, y, col_w, row_h))
            y += row_step
            self.divider_bar.setFrame_(AppKit.NSMakeRect(col0_x, y, col_w, row_h))
            self.stripe_off_bar.setFrame_(AppKit.NSMakeRect(col1_x, y, col_w, row_h))
            y += row_step
            self.width_bar.setFrame_(AppKit.NSMakeRect(col0_x, y, col_w, row_h))
            self.posx_bar.setFrame_(AppKit.NSMakeRect(col1_x, y, col_w, row_h))
            y += row_step
            self.topm_bar.setFrame_(AppKit.NSMakeRect(col0_x, y, col_w, row_h))
            self.botm_bar.setFrame_(AppKit.NSMakeRect(col1_x, y, col_w, row_h))
            y += row_step
            self.sync_tile.setFrame_(AppKit.NSMakeRect(col0_x, y, col_w, row_h))
            self.dark_tile.setFrame_(AppKit.NSMakeRect(col1_x, y, col_w, row_h))
            y += row_step
            self.reset_full_tile.setFrame_(AppKit.NSMakeRect(P, y, inner_w, 27.0))
            y += 35.0
        else:
            # 专注视窗 5 行 x 2 列 + 底部 3 等分步进/全屏行（完整保留顶/底留白）
            self.opacity_bar.setFrame_(AppKit.NSMakeRect(col0_x, y, col_w, row_h))
            self.win_h_bar.setFrame_(AppKit.NSMakeRect(col1_x, y, col_w, row_h))
            y += row_step
            self.width_bar.setFrame_(AppKit.NSMakeRect(col0_x, y, col_w, row_h))
            self.posx_bar.setFrame_(AppKit.NSMakeRect(col1_x, y, col_w, row_h))
            y += row_step
            self.topm_bar.setFrame_(AppKit.NSMakeRect(col0_x, y, col_w, row_h))
            self.botm_bar.setFrame_(AppKit.NSMakeRect(col1_x, y, col_w, row_h))
            y += row_step
            self.frost_tile.setFrame_(AppKit.NSMakeRect(col0_x, y, col_w, row_h))
            self.clear_tile.setFrame_(AppKit.NSMakeRect(col1_x, y, col_w, row_h))
            y += row_step
            self.lock_tile.setFrame_(AppKit.NSMakeRect(col0_x, y, col_w, row_h))
            self.dark_tile.setFrame_(AppKit.NSMakeRect(col1_x, y, col_w, row_h))
            y += row_step

            sub_w = (inner_w - 12.0) / 3.0
            self.step_up_btn.setFrame_(AppKit.NSMakeRect(P, y, sub_w, 27.0))
            self.step_down_btn.setFrame_(AppKit.NSMakeRect(P + sub_w + 6.0, y, sub_w, 27.0))
            self.w_reset_btn.setFrame_(AppKit.NSMakeRect(P + (sub_w + 6.0) * 2.0, y, sub_w, 27.0))
            y += 35.0

        # 5. 底部栏
        y += 2.0
        self.footer_line.setFrame_(AppKit.NSMakeRect(P, y, inner_w, 1.0))
        y += 9.0
        self.hide_btn.setFrame_(AppKit.NSMakeRect(P, y, 88.0, 28.0))
        self.footer_lbl.setFrame_(AppKit.NSMakeRect(P + 96.0, y + 6.0, inner_w - 96.0, 16.0))
        total_h = y + 39.0

        # 保持顶部固定平滑调整窗口高度
        old_frame = self.panel.frame()
        old_content_h = self.panel.contentRectForFrameRect_(old_frame).size.height
        dh = total_h - old_content_h
        if abs(dh) > 0.5:
            new_frame = AppKit.NSMakeRect(
                old_frame.origin.x,
                old_frame.origin.y - dh,
                old_frame.size.width,
                old_frame.size.height + dh,
            )
            self.panel.setFrame_display_animate_(new_frame, True, False)
            self.root.setFrame_(AppKit.NSMakeRect(0, 0, W, total_h))

    @objc.python_method
    def sync_ui(self):
        cfg = self.cfg
        self.panel.setTitle_(self._t("panel_title"))

        enabled = bool(cfg.get("enabled", True))
        self.lang_btn.title = self._t("lang_btn")
        # 动词直觉：当前已开启 -> 显示「关」（点它即关）；当前已关闭 -> 显示「开」（高亮提示点它即开）
        self.power_btn.title = self._t("power_off") if enabled else self._t("power_on")
        self.power_btn.variant = "normal" if enabled else "power_on"
        self.lang_btn.setNeedsDisplay_(True)
        self.power_btn.setNeedsDisplay_(True)

        mode = cfg.get("mode", "stripes")
        self.mode_seg.labels = [self._t("mode_stripes"), self._t("mode_window")]
        self.mode_seg.selected_idx = 1 if mode == "window" else 0
        self.mode_seg.setNeedsDisplay_(True)

        self.shuffle_btn.title = self._t("shuffle")
        self.save_pal_btn.title = self._t("save_pal")
        is_custom = str(cfg.get("paletteKey", "")).startswith("custom:")
        self.del_or_reset_btn.title = self._t("del_pal") if is_custom else self._t("reset_pal")
        for b in (self.shuffle_btn, self.save_pal_btn, self.del_or_reset_btn):
            b.setNeedsDisplay_(True)
        self._rebuild_palette_popup()

        for i, chip in enumerate(self.color_chips):
            chip.hex_color = cfg["colors"][i]
            chip.is_enabled = bool(cfg["enabledFlags"][i])
            chip.is_selected = (self.editing_chip_idx == i)
            chip.setNeedsDisplay_(True)

        self.save_input.setPlaceholderString_(self._t("save_placeholder"))
        self.save_ok_btn.title = self._t("save_ok")
        self.save_cancel_btn.title = self._t("save_cancel")
        self.save_ok_btn.setNeedsDisplay_(True)
        self.save_cancel_btn.setNeedsDisplay_(True)

        self.picker_done_btn.title = self._t("picker_done")
        self.picker_done_btn.setNeedsDisplay_(True)
        if self.editing_chip_idx is not None:
            cur_hex = cfg["colors"][self.editing_chip_idx].lower()
            self.picker_title_lbl.setStringValue_(self._t("picker_title").format(self.editing_chip_idx + 1))
            for dot in self.swatch_dots:
                dot.is_active = (dot.hex_color.lower() == cur_hex)
                dot.setNeedsDisplay_(True)

        self.perm_lbl.setStringValue_(self._t("vision_need_perm"))
        self.perm_btn.title = self._t("vision_grant_btn")
        self.perm_btn.setNeedsDisplay_(True)

        # 一体式滑块条同步（全程零 px，双模式各自独立默认 40% 浓度）
        op_key = "windowIntensity" if mode == "window" else "intensity"
        op_v = max(5, min(100, int(cfg.get(op_key, 40))))
        self.opacity_bar.label = self._t("opacity")
        self.opacity_bar.right_text = f"{op_v}%"
        self.opacity_bar.val = op_v

        self.stripe_h_bar.label = self._t("stripe_height")
        self.stripe_h_bar.right_text = ""
        self.stripe_h_bar.val = int(cfg.get("stripeHeightPct", 12))

        div_v = max(0, min(5, int(cfg.get("stripeDivider", 1))))
        div_labels = self._t("divider_labels")
        self.divider_bar.label = self._t("stripe_divider")
        self.divider_bar.right_text = div_labels[div_v] if isinstance(div_labels, list) and div_v < len(div_labels) else ""
        self.divider_bar.val = div_v

        self.stripe_off_bar.label = self._t("stripe_offset")
        self.stripe_off_bar.right_text = ""
        self.stripe_off_bar.val = int(cfg.get("stripeOffsetPct", 0))

        self.win_h_bar.label = self._t("window_height")
        self.win_h_bar.right_text = ""
        self.win_h_bar.val = int(cfg.get("windowHeightPct", 16))

        w_pct = max(20, min(100, int(cfg.get("widthPct", 100))))
        is_full = w_pct >= 100
        self.width_bar.label = self._t("width_pct")
        self.width_bar.right_text = self._t("width_full_tag") if is_full else f"{w_pct}%"
        self.width_bar.val = w_pct

        self.posx_bar.label = self._t("pos_x")
        self.posx_bar.right_text = ""
        self.posx_bar.val = int(cfg.get("posXPct", 50))
        self.posx_bar.enabled = not is_full

        self.topm_bar.label = self._t("top_margin")
        self.topm_bar.right_text = ""
        self.topm_bar.val = int(cfg.get("topMarginPct", 5))

        self.botm_bar.label = self._t("bottom_margin")
        self.botm_bar.right_text = ""
        self.botm_bar.val = int(cfg.get("bottomMarginPct", 5))

        for bar in (
            self.opacity_bar, self.stripe_h_bar, self.divider_bar, self.stripe_off_bar,
            self.win_h_bar, self.width_bar, self.posx_bar, self.topm_bar, self.botm_bar,
        ):
            bar.setNeedsDisplay_(True)

        self.sync_tile.label = self._t("stripe_scroll_sync")
        self.sync_tile.checked = bool(cfg.get("stripeScrollSync", True))
        self.dark_tile.label = self._t("dark_mode")
        self.dark_tile.checked = bool(cfg.get("darkMode", False))
        self.frost_tile.label = self._t("window_frosted")
        self.frost_tile.checked = bool(cfg.get("windowFrosted", True))
        self.clear_tile.label = self._t("window_clear")
        self.clear_tile.checked = bool(cfg.get("windowClearSlot", True))
        locked = bool(cfg.get("windowLocked", False))
        self.lock_tile.label = self._t("window_unlock") if locked else self._t("window_lock")
        self.lock_tile.checked = locked

        for tile in (self.sync_tile, self.dark_tile, self.frost_tile, self.clear_tile, self.lock_tile):
            tile.setNeedsDisplay_(True)

        self.reset_full_tile.title = self._t("reset_full")
        self.reset_full_tile.right_text = "100%" if not is_full else ""
        self.reset_full_tile.enabled = not is_full
        self.reset_full_tile.setNeedsDisplay_(True)

        self.step_up_btn.title = self._t("step_up")
        self.step_down_btn.title = self._t("step_down")
        self.w_reset_btn.title = self._t("reset_full")
        self.w_reset_btn.enabled = not is_full
        for b in (self.step_up_btn, self.step_down_btn, self.w_reset_btn):
            b.setNeedsDisplay_(True)

        self.hide_btn.title = self._t("hide_panel")
        self.hide_btn.setNeedsDisplay_(True)
        self.footer_lbl.setStringValue_(self._t("footer_tip"))

        self._relayout()

    @objc.python_method
    def _sync_active_custom_palette(self):
        cur_key = str(self.cfg.get("paletteKey", ""))
        if cur_key.startswith("custom:"):
            item = find_custom_palette(self.cfg, cur_key.split(":", 1)[1])
            if item is not None:
                item["colors"] = list(self.cfg["colors"])
                item["enabledFlags"] = list(self.cfg["enabledFlags"])

    @objc.python_method
    def _emit(self, sync=True):
        if sync:
            self.sync_ui()
        if self.on_change:
            self.on_change()

    @objc.python_method
    def _build_mini_pill(self):
        screen = AppKit.NSScreen.mainScreen()
        sf = screen.visibleFrame() if screen else AppKit.NSMakeRect(0, 0, 1440, 900)
        sz = 38.0
        px = sf.origin.x + sf.size.width - sz - 18.0
        py = sf.origin.y + sf.size.height - sz - 18.0

        self.pill_panel = AppKit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            AppKit.NSMakeRect(px, py, sz, sz),
            AppKit.NSWindowStyleMaskBorderless | AppKit.NSWindowStyleMaskNonactivatingPanel,
            AppKit.NSBackingStoreBuffered,
            False,
        )
        self.pill_panel.setFloatingPanel_(True)
        self.pill_panel.setHidesOnDeactivate_(False)
        self.pill_panel.setReleasedWhenClosed_(False)
        self.pill_panel.setOpaque_(False)
        self.pill_panel.setBackgroundColor_(AppKit.NSColor.clearColor())
        self.pill_panel.setHasShadow_(True)
        self.pill_panel.setLevel_(AppKit.NSPopUpMenuWindowLevel)
        self.pill_panel.setCollectionBehavior_(
            AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
            | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
        )

        self.pill_view = FloatingMiniPillView.alloc().initWithFrame_(AppKit.NSMakeRect(0, 0, sz, sz))
        self.pill_view.on_click = self.show_panel
        self.pill_view.on_right_click = self._on_pill_right_click
        self.pill_panel.setContentView_(self.pill_view)

    def windowWillClose_(self, notification):
        if not self.pill_manually_hidden:
            self.show_pill()

    @objc.python_method
    def _on_pill_right_click(self, view, event):
        if self.on_pill_menu:
            self.on_pill_menu(view, event)

    @objc.python_method
    def show_pill(self):
        self.pill_manually_hidden = False
        if hasattr(self, "pill_view"):
            self.pill_view.is_active = bool(self.cfg.get("enabled", True))
            self.pill_view.setNeedsDisplay_(True)
            self.pill_panel.orderFrontRegardless()

    @objc.python_method
    def hide_pill(self, manual=False):
        if manual:
            self.pill_manually_hidden = True
        if hasattr(self, "pill_panel"):
            self.pill_panel.orderOut_(None)

    @objc.python_method
    def is_pill_visible(self):
        return bool(hasattr(self, "pill_panel") and self.pill_panel.isVisible())

    # —— 外部调度接口 ——
    @objc.python_method
    def show_panel(self):
        self.hide_pill(manual=False)
        self.sync_ui()
        self.panel.makeKeyAndOrderFront_(None)
        AppKit.NSApp.activateIgnoringOtherApps_(True)

    @objc.python_method
    def toggle_panel(self):
        if self.panel.isVisible():
            self._on_hide_panel()
        else:
            self.show_panel()

    @objc.python_method
    def ensure_front(self):
        if self.panel.isVisible():
            self.panel.orderFront_(None)
        elif hasattr(self, "pill_panel") and self.pill_panel.isVisible():
            self.pill_view.is_active = bool(self.cfg.get("enabled", True))
            self.pill_view.setNeedsDisplay_(True)
            self.pill_panel.orderFrontRegardless()

    @objc.python_method
    def contains_screen_point(self, pt):
        if self.panel.isVisible() and AppKit.NSPointInRect(pt, self.panel.frame()):
            return True
        if hasattr(self, "pill_panel") and self.pill_panel.isVisible() and AppKit.NSPointInRect(pt, self.pill_panel.frame()):
            return True
        return False

    # —— 交互回调 ——
    @objc.python_method
    def _on_toggle_enabled(self):
        self.cfg["enabled"] = not bool(self.cfg.get("enabled", True))
        self._emit()

    @objc.python_method
    def _on_toggle_lang(self):
        self.cfg["lang"] = "en" if self.cfg.get("lang", "zh") == "zh" else "zh"
        self._emit()

    @objc.python_method
    def _on_mode_selected(self, idx):
        self.cfg["mode"] = "window" if idx == 1 else "stripes"
        self.cfg["enabled"] = True
        self._emit()

    def onPaletteChanged_(self, sender):
        idx = int(sender.indexOfSelectedItem())
        if idx < 0 or idx >= len(self.palette_keys):
            return
        key = self.palette_keys[idx]
        if key.startswith("custom:"):
            custom = find_custom_palette(self.cfg, key.split(":", 1)[1])
            if custom:
                self.cfg["paletteKey"] = key
                self.cfg["colors"] = list(custom["colors"])
                self.cfg["enabledFlags"] = list(custom["enabledFlags"])
                self._emit()
        elif key in BUILTIN_PALETTES:
            pal = BUILTIN_PALETTES[key]
            self.cfg["paletteKey"] = key
            self.cfg["colors"] = list(pal["colors"])
            self.cfg["enabledFlags"] = list(pal["defaultEnabled"])
            self._emit()

    @objc.python_method
    def _on_shuffle(self):
        shuffle_active_colors(self.cfg)
        self._sync_active_custom_palette()
        self._emit()

    @objc.python_method
    def _on_toggle_save_bar(self):
        self.save_bar_open = not self.save_bar_open
        if self.save_bar_open:
            self.editing_chip_idx = None
            n = len(self.cfg.get("customPalettes", [])) + 1
            self.save_input.setStringValue_(f"{self._t('default_pal_name')} {n}")
        self.sync_ui()
        if self.save_bar_open:
            self.panel.makeFirstResponder_(self.save_input)

    def onSaveInputReturn_(self, sender):
        self._on_confirm_save()

    @objc.python_method
    def _on_confirm_save(self):
        n = len(self.cfg.get("customPalettes", [])) + 1
        name = str(self.save_input.stringValue()).strip() or f"{self._t('default_pal_name')} {n}"
        add_custom_palette(self.cfg, name)
        self.save_bar_open = False
        self._emit()

    @objc.python_method
    def _on_cancel_save(self):
        self.save_bar_open = False
        self.sync_ui()

    @objc.python_method
    def _on_del_or_reset(self):
        cur_key = str(self.cfg.get("paletteKey", "contrast"))
        if cur_key.startswith("custom:"):
            delete_custom_palette(self.cfg, cur_key.split(":", 1)[1])
        else:
            pal = BUILTIN_PALETTES.get(cur_key, BUILTIN_PALETTES["contrast"])
            self.cfg["colors"] = list(pal["colors"])
            self.cfg["enabledFlags"] = list(pal["defaultEnabled"])
        self._emit()

    @objc.python_method
    def _on_chip_clicked(self, idx):
        if self.editing_chip_idx == idx:
            self.editing_chip_idx = None
        else:
            self.editing_chip_idx = idx
            self.save_bar_open = False
        self.sync_ui()

    @objc.python_method
    def _on_chip_toggle_flag(self, idx):
        cur = bool(self.cfg["enabledFlags"][idx])
        if cur and sum(1 for f in self.cfg["enabledFlags"] if f) <= 1:
            return
        self.cfg["enabledFlags"][idx] = not cur
        self._sync_active_custom_palette()
        self.color_chips[idx].is_enabled = not cur
        self.color_chips[idx].setNeedsDisplay_(True)
        self._emit(sync=False)

    @objc.python_method
    def _on_close_picker(self):
        self.editing_chip_idx = None
        self.sync_ui()

    @objc.python_method
    def _on_swatch_picked(self, hex_color):
        idx = self.editing_chip_idx
        if idx is None or not (0 <= idx < 5):
            return
        self.cfg["colors"][idx] = hex_color
        self.cfg["enabledFlags"][idx] = True
        self._sync_active_custom_palette()
        self._emit(sync=True)

    @objc.python_method
    def _on_grant_perm(self):
        request_screen_capture_permission()

    @objc.python_method
    def _on_opacity_changed(self, v):
        op_key = "windowIntensity" if self.cfg.get("mode") == "window" else "intensity"
        self.cfg[op_key] = max(5, min(100, int(v)))
        self.opacity_bar.right_text = f"{int(v)}%"
        self.opacity_bar.setNeedsDisplay_(True)
        self._emit(sync=False)

    @objc.python_method
    def _on_stripe_h_changed(self, v):
        self.cfg["stripeHeightPct"] = max(4, min(68, int(v)))
        self._emit(sync=False)

    @objc.python_method
    def _on_divider_changed(self, v):
        dv = max(0, min(5, int(v)))
        self.cfg["stripeDivider"] = dv
        div_labels = self._t("divider_labels")
        self.divider_bar.right_text = div_labels[dv] if isinstance(div_labels, list) and dv < len(div_labels) else ""
        self.divider_bar.setNeedsDisplay_(True)
        self._emit(sync=False)

    @objc.python_method
    def _on_stripe_off_changed(self, v):
        self.cfg["stripeOffsetPct"] = max(0, min(100, int(v)))
        self._emit(sync=False)

    @objc.python_method
    def _on_win_h_changed(self, v):
        self.cfg["windowHeightPct"] = max(6, min(45, int(v)))
        self._emit(sync=False)

    @objc.python_method
    def _on_width_pct_changed(self, v):
        pct = max(20, min(100, int(v)))
        self.cfg["widthPct"] = pct
        is_full = pct >= 100
        self.width_bar.right_text = self._t("width_full_tag") if is_full else f"{pct}%"
        self.width_bar.setNeedsDisplay_(True)
        self.posx_bar.enabled = not is_full
        self.posx_bar.setNeedsDisplay_(True)
        self.reset_full_tile.enabled = not is_full
        self.reset_full_tile.right_text = "100%" if not is_full else ""
        self.reset_full_tile.setNeedsDisplay_(True)
        self.w_reset_btn.enabled = not is_full
        self.w_reset_btn.setNeedsDisplay_(True)
        self._emit(sync=False)

    @objc.python_method
    def _on_posx_pct_changed(self, v):
        self.cfg["posXPct"] = max(0, min(100, int(v)))
        self._emit(sync=False)

    @objc.python_method
    def _on_topm_changed(self, v):
        self.cfg["topMarginPct"] = max(0, min(25, int(v)))
        self._emit(sync=False)

    @objc.python_method
    def _on_botm_changed(self, v):
        self.cfg["bottomMarginPct"] = max(0, min(25, int(v)))
        self._emit(sync=False)

    @objc.python_method
    def _on_scroll_sync_toggled(self, checked):
        self.cfg["stripeScrollSync"] = bool(checked)
        if not checked and self.on_reset_scroll:
            self.on_reset_scroll()
        self._emit(sync=True)

    @objc.python_method
    def _on_dark_toggled(self, checked):
        self.cfg["darkMode"] = bool(checked)
        self._emit(sync=False)

    @objc.python_method
    def _on_frost_toggled(self, checked):
        self.cfg["windowFrosted"] = bool(checked)
        self._emit(sync=False)

    @objc.python_method
    def _on_clear_toggled(self, checked):
        self.cfg["windowClearSlot"] = bool(checked)
        self._emit(sync=False)

    @objc.python_method
    def _on_lock_toggled(self, checked):
        self.cfg["windowLocked"] = bool(checked)
        self.lock_tile.label = self._t("window_unlock") if checked else self._t("window_lock")
        self.lock_tile.setNeedsDisplay_(True)
        self._emit(sync=False)

    @objc.python_method
    def _on_step_up(self):
        self.cfg["windowLocked"] = True
        self.cfg["windowY"] = max(40.0, float(self.cfg.get("windowY", 360)) - 36.0)
        self._emit()

    @objc.python_method
    def _on_step_down(self):
        self.cfg["windowLocked"] = True
        self.cfg["windowY"] = float(self.cfg.get("windowY", 360)) + 36.0
        self._emit()

    @objc.python_method
    def _on_reset_full(self):
        self.cfg["widthPct"] = 100
        self.cfg["posXPct"] = 50
        self._emit()

    @objc.python_method
    def _on_hide_panel(self):
        self.panel.orderOut_(None)
        if not self.pill_manually_hidden:
            self.show_pill()
