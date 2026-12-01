# -*- coding: utf-8 -*-
"""ADHD-Tint macOS 悬浮调节面板（内联极简选色卡带 + 内联收藏条 + 零文字裁切）。"""

import AppKit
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


class FlippedView(AppKit.NSView):
    def isFlipped(self):
        return True


class ColorChipView(AppKit.NSView):
    """圆角扁平色块按钮：点击展开内联极简选色面板。"""

    def initWithFrame_(self, frame):
        self = objc.super(ColorChipView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.hex_color = "#2563eb"
        self.is_enabled = True
        self.is_selected = False
        self.chip_index = 0
        self.on_click = None
        return self

    def drawRect_(self, dirtyRect):
        bounds = self.bounds()
        inset = 2.0
        rect = AppKit.NSMakeRect(
            inset, inset, bounds.size.width - inset * 2, bounds.size.height - inset * 2
        )
        r, g, b, _ = hex_to_rgba(self.hex_color, 1.0)
        alpha = 1.0 if self.is_enabled else 0.30

        path = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(rect, 7.0, 7.0)
        AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, b, alpha).setFill()
        path.fill()

        if self.is_selected:
            AppKit.NSColor.labelColor().setStroke()
            path.setLineWidth_(2.2)
            path.stroke()
        else:
            AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(0.0, 0.0, 0.0, 0.14).setStroke()
            path.setLineWidth_(1.0)
            path.stroke()

    def mouseUp_(self, event):
        if self.on_click:
            self.on_click(self.chip_index)


class SwatchDotView(AppKit.NSView):
    """内联选色抽屉中的单枚护眼精选色豆。"""

    def initWithFrame_(self, frame):
        self = objc.super(SwatchDotView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.hex_color = "#2563eb"
        self.is_active = False
        self.on_pick = None
        return self

    def drawRect_(self, dirtyRect):
        bounds = self.bounds()
        pad = 2.0
        rect = AppKit.NSMakeRect(pad, pad, bounds.size.width - pad * 2, bounds.size.height - pad * 2)
        r, g, b, _ = hex_to_rgba(self.hex_color, 1.0)

        path = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(rect, 6.0, 6.0)
        AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, b, 1.0).setFill()
        path.fill()

        if self.is_active:
            AppKit.NSColor.whiteColor().setStroke()
            path.setLineWidth_(2.0)
            path.stroke()
            outer = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                AppKit.NSMakeRect(0.8, 0.8, bounds.size.width - 1.6, bounds.size.height - 1.6),
                7.2,
                7.2,
            )
            AppKit.NSColor.labelColor().setStroke()
            outer.setLineWidth_(1.4)
            outer.stroke()
        else:
            AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(0.0, 0.0, 0.0, 0.12).setStroke()
            path.setLineWidth_(0.8)
            path.stroke()

    def mouseUp_(self, event):
        if self.on_pick:
            self.on_pick(self.hex_color)


class RainbowHueBarView(AppKit.NSView):
    """丝滑水平彩虹色相滑条：点击或拖动实时换色。"""

    def initWithFrame_(self, frame):
        self = objc.super(RainbowHueBarView, self).initWithFrame_(frame)
        if self is None:
            return None
        self.on_hue_pick = None
        self.thumb_pos = None
        return self

    def drawRect_(self, dirtyRect):
        bounds = self.bounds()
        w = bounds.size.width
        h = bounds.size.height
        bar_h = 12.0
        bar_y = (h - bar_h) / 2.0

        ctx = AppKit.NSGraphicsContext.currentContext().CGContext()
        Quartz.CGContextSaveGState(ctx)

        clip_path = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            AppKit.NSMakeRect(0, bar_y, w, bar_h), bar_h / 2.0, bar_h / 2.0
        )
        clip_path.addClip()

        # 7 段彩虹色相渐变
        stops = [
            (1.00, 0.25, 0.25, 1.0),
            (0.98, 0.72, 0.12, 1.0),
            (0.22, 0.84, 0.36, 1.0),
            (0.06, 0.76, 0.86, 1.0),
            (0.24, 0.48, 0.96, 1.0),
            (0.68, 0.34, 0.95, 1.0),
            (0.96, 0.26, 0.56, 1.0),
        ]
        comps = []
        locs = []
        for idx, rgba in enumerate(stops):
            comps.extend(rgba)
            locs.append(float(idx) / float(len(stops) - 1))

        cs = Quartz.CGColorSpaceCreateDeviceRGB()
        grad = Quartz.CGGradientCreateWithColorComponents(cs, comps, locs, len(locs))
        Quartz.CGContextDrawLinearGradient(
            ctx, grad, Quartz.CGPointMake(0, 0), Quartz.CGPointMake(w, 0), 0
        )
        Quartz.CGContextRestoreGState(ctx)

        # 极淡圆角边框
        AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(0.0, 0.0, 0.0, 0.12).setStroke()
        clip_path.setLineWidth_(0.8)
        clip_path.stroke()

        # 拖动指示小白点
        if self.thumb_pos is not None:
            tx = max(6.0, min(w - 6.0, self.thumb_pos * w))
            thumb = AppKit.NSBezierPath.bezierPathWithOvalInRect_(
                AppKit.NSMakeRect(tx - 6.5, (h - 13.0) / 2.0, 13.0, 13.0)
            )
            AppKit.NSColor.whiteColor().setFill()
            thumb.fill()
            AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(0.0, 0.0, 0.0, 0.35).setStroke()
            thumb.setLineWidth_(1.2)
            thumb.stroke()

    @objc.python_method
    def _pick_at_event(self, event):
        pt = self.convertPoint_fromView_(event.locationInWindow(), None)
        w = max(1.0, self.bounds().size.width)
        ratio = max(0.0, min(1.0, pt.x / w))
        self.thumb_pos = ratio
        self.setNeedsDisplay_(True)
        if self.on_hue_pick:
            self.on_hue_pick(hue_to_hex(ratio * 0.94))

    def mouseDown_(self, event):
        self._pick_at_event(event)

    def mouseDragged_(self, event):
        self._pick_at_event(event)


class CardBoxView(FlippedView):
    """用于内联选色抽屉与内联收藏条的柔和圆角浅底容器。"""

    def drawRect_(self, dirtyRect):
        bounds = self.bounds()
        path = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(bounds, 9.0, 9.0)
        AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(0.50, 0.54, 0.60, 0.09).setFill()
        path.fill()
        AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(0.50, 0.54, 0.60, 0.22).setStroke()
        path.setLineWidth_(1.0)
        path.stroke()


class ControlPanelController(AppKit.NSObject):
    """控制面板生命周期与交互绑定。"""

    PANEL_W = 392

    def initWithConfig_onChange_onResetScroll_(self, cfg, on_change, on_reset_scroll=None):
        self = objc.super(ControlPanelController, self).init()
        if self is None:
            return None
        self.cfg = cfg
        self.on_change = on_change
        self.on_reset_scroll = on_reset_scroll
        self.panel = None
        self.editing_chip_idx = None   # None 或 0..4（展开内联选色抽屉）
        self.save_bar_open = False     # True 时展开内联收藏输入框
        self._build_panel()
        self.sync_ui()
        return self

    @objc.python_method
    def _t(self, key):
        lang = self.cfg.get("lang", "zh")
        return I18N.get(lang, I18N["zh"]).get(key, key)

    @objc.python_method
    def _build_panel(self):
        W, H = self.PANEL_W, 636
        screen = AppKit.NSScreen.mainScreen()
        sf = screen.visibleFrame() if screen else AppKit.NSMakeRect(0, 0, 1440, 900)
        px = sf.origin.x + sf.size.width - W - 26
        py = sf.origin.y + sf.size.height - H - 26

        style = AppKit.NSWindowStyleMaskTitled | AppKit.NSWindowStyleMaskClosable
        self.panel = AppKit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            AppKit.NSMakeRect(px, py, W, H),
            style,
            AppKit.NSBackingStoreBuffered,
            False,
        )
        self.panel.setTitle_(self._t("panel_title"))
        # 先设 floating 再设更高 level，保证永远浮于透卡之上
        self.panel.setFloatingPanel_(True)
        self.panel.setLevel_(AppKit.NSFloatingWindowLevel + 2)
        self.panel.setHidesOnDeactivate_(False)
        self.panel.setReleasedWhenClosed_(False)
        self.panel.setOpaque_(True)
        self.panel.setBackgroundColor_(AppKit.NSColor.windowBackgroundColor())
        self.panel.setCollectionBehavior_(
            AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
            | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
        )

        self.doc_view = FlippedView.alloc().initWithFrame_(AppKit.NSMakeRect(0, 0, W, H))
        self.panel.setContentView_(self.doc_view)
        self._build_controls()

    @objc.python_method
    def _make_label(self, text, rect, size=12.5, bold=False, color=None, align=AppKit.NSTextAlignmentLeft):
        lbl = AppKit.NSTextField.alloc().initWithFrame_(rect)
        lbl.setStringValue_(text)
        lbl.setBezeled_(False)
        lbl.setDrawsBackground_(False)
        lbl.setEditable_(False)
        lbl.setSelectable_(False)
        lbl.setAlignment_(align)
        font = AppKit.NSFont.boldSystemFontOfSize_(size) if bold else AppKit.NSFont.systemFontOfSize_(size)
        lbl.setFont_(font)
        if color:
            lbl.setTextColor_(color)
        return lbl

    @objc.python_method
    def _make_slider_row(self, parent, y, min_v, max_v, action_sel):
        x = 18
        w = self.PANEL_W - 36
        title_lbl = self._make_label("", AppKit.NSMakeRect(x, y, w - 82, 18), size=12.0)
        val_lbl = self._make_label(
            "",
            AppKit.NSMakeRect(x + w - 80, y, 80, 18),
            size=11.5,
            bold=True,
            color=AppKit.NSColor.secondaryLabelColor(),
            align=AppKit.NSTextAlignmentRight,
        )
        slider = AppKit.NSSlider.alloc().initWithFrame_(AppKit.NSMakeRect(x, y + 18, w, 20))
        slider.setMinValue_(min_v)
        slider.setMaxValue_(max_v)
        slider.setContinuous_(True)
        slider.setTarget_(self)
        slider.setAction_(action_sel)
        parent.addSubview_(title_lbl)
        parent.addSubview_(val_lbl)
        parent.addSubview_(slider)
        return title_lbl, val_lbl, slider

    @objc.python_method
    def _make_checkbox(self, parent, y, action_sel, width=None):
        w = width if width is not None else (self.PANEL_W - 36)
        cb = AppKit.NSButton.alloc().initWithFrame_(AppKit.NSMakeRect(18, y, w, 20))
        cb.setButtonType_(AppKit.NSButtonTypeSwitch)
        cb.setFont_(AppKit.NSFont.systemFontOfSize_(12.0))
        cb.setTarget_(self)
        cb.setAction_(action_sel)
        parent.addSubview_(cb)
        return cb

    @objc.python_method
    def _build_controls(self):
        v = self.doc_view
        x = 18
        w = self.PANEL_W - 36  # 332px
        y = 14

        # 1. 顶部：总开关 + 中英切换
        self.toggle_btn = AppKit.NSButton.alloc().initWithFrame_(AppKit.NSMakeRect(x, y, w - 68, 30))
        self.toggle_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.toggle_btn.setFont_(AppKit.NSFont.boldSystemFontOfSize_(12.5))
        self.toggle_btn.setTarget_(self)
        self.toggle_btn.setAction_("onToggleEnabled:")
        v.addSubview_(self.toggle_btn)

        self.lang_btn = AppKit.NSButton.alloc().initWithFrame_(AppKit.NSMakeRect(x + w - 62, y, 62, 30))
        self.lang_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.lang_btn.setFont_(AppKit.NSFont.boldSystemFontOfSize_(12.0))
        self.lang_btn.setTarget_(self)
        self.lang_btn.setAction_("onToggleLang:")
        v.addSubview_(self.lang_btn)
        y += 38

        # 2. 模式二选一
        self.mode_lbl = self._make_label("", AppKit.NSMakeRect(x, y, w, 18), size=12.0, bold=True)
        v.addSubview_(self.mode_lbl)
        y += 22

        self.mode_seg = AppKit.NSSegmentedControl.alloc().initWithFrame_(AppKit.NSMakeRect(x, y, w, 28))
        self.mode_seg.setSegmentCount_(2)
        self.mode_seg.setWidth_forSegment_(w / 2.0 - 2, 0)
        self.mode_seg.setWidth_forSegment_(w / 2.0 - 2, 1)
        self.mode_seg.setTarget_(self)
        self.mode_seg.setAction_("onModeChanged:")
        v.addSubview_(self.mode_seg)
        y += 36

        # 3. 配色栏（宽敞按钮，绝不裁字）
        self.pal_lbl = self._make_label("", AppKit.NSMakeRect(x, y, w, 18), size=12.0, bold=True)
        v.addSubview_(self.pal_lbl)
        y += 22

        # 124 + 4 + 74 + 4 + 74 + 4 + 72 = 356px（中英文均留足内边距，零裁字）
        self.pal_popup = AppKit.NSPopUpButton.alloc().initWithFrame_pullsDown_(
            AppKit.NSMakeRect(x, y, 124, 26), False
        )
        self.pal_popup.setTarget_(self)
        self.pal_popup.setAction_("onPaletteChanged:")
        v.addSubview_(self.pal_popup)

        self.shuffle_btn = AppKit.NSButton.alloc().initWithFrame_(AppKit.NSMakeRect(x + 128, y, 74, 26))
        self.shuffle_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.shuffle_btn.setFont_(AppKit.NSFont.systemFontOfSize_(11.5))
        self.shuffle_btn.setTarget_(self)
        self.shuffle_btn.setAction_("onShuffleColors:")
        v.addSubview_(self.shuffle_btn)

        self.save_pal_btn = AppKit.NSButton.alloc().initWithFrame_(AppKit.NSMakeRect(x + 206, y, 74, 26))
        self.save_pal_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.save_pal_btn.setFont_(AppKit.NSFont.systemFontOfSize_(11.5))
        self.save_pal_btn.setTarget_(self)
        self.save_pal_btn.setAction_("onOpenSaveBar:")
        v.addSubview_(self.save_pal_btn)

        self.del_or_reset_btn = AppKit.NSButton.alloc().initWithFrame_(AppKit.NSMakeRect(x + 284, y, 72, 26))
        self.del_or_reset_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.del_or_reset_btn.setFont_(AppKit.NSFont.systemFontOfSize_(11.5))
        self.del_or_reset_btn.setTarget_(self)
        self.del_or_reset_btn.setAction_("onDeleteOrResetPalette:")
        v.addSubview_(self.del_or_reset_btn)
        y += 32

        # 4. 5 个高颜值圆角色块 + 启用复选框
        self.color_chips = []
        self.color_checks = []
        slot_w = w / 5.0
        for i in range(5):
            sx = x + i * slot_w
            chip = ColorChipView.alloc().initWithFrame_(AppKit.NSMakeRect(sx + 4, y, slot_w - 8, 28))
            chip.chip_index = i
            chip.on_click = self._on_chip_clicked
            v.addSubview_(chip)
            self.color_chips.append(chip)

            cb = AppKit.NSButton.alloc().initWithFrame_(AppKit.NSMakeRect(sx + (slot_w - 18) / 2.0, y + 31, 20, 18))
            cb.setButtonType_(AppKit.NSButtonTypeSwitch)
            cb.setTitle_("")
            cb.setTag_(i)
            cb.setTarget_(self)
            cb.setAction_("onColorFlagChanged:")
            v.addSubview_(cb)
            self.color_checks.append(cb)
        y += 54

        # 记录动态抽屉插入点 Y
        self.drawer_anchor_y = y

        # —— 动态区块 A：内联「收藏配色」输入条（替代丑陋的 NSAlert 弹窗）——
        self.save_bar = CardBoxView.alloc().initWithFrame_(AppKit.NSMakeRect(x, y, w, 40))
        self.save_input = AppKit.NSTextField.alloc().initWithFrame_(AppKit.NSMakeRect(8, 8, 192, 24))
        self.save_input.setFont_(AppKit.NSFont.systemFontOfSize_(12.0))
        self.save_input.setTarget_(self)
        self.save_input.setAction_("onConfirmSavePalette:")
        self.save_bar.addSubview_(self.save_input)

        self.save_ok_btn = AppKit.NSButton.alloc().initWithFrame_(AppKit.NSMakeRect(204, 7, 68, 26))
        self.save_ok_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.save_ok_btn.setKeyEquivalent_("\r")
        self.save_ok_btn.setFont_(AppKit.NSFont.boldSystemFontOfSize_(11.5))
        self.save_ok_btn.setTarget_(self)
        self.save_ok_btn.setAction_("onConfirmSavePalette:")
        self.save_bar.addSubview_(self.save_ok_btn)

        self.save_cancel_btn = AppKit.NSButton.alloc().initWithFrame_(AppKit.NSMakeRect(274, 7, 74, 26))
        self.save_cancel_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.save_cancel_btn.setFont_(AppKit.NSFont.systemFontOfSize_(11.5))
        self.save_cancel_btn.setTarget_(self)
        self.save_cancel_btn.setAction_("onCancelSaveBar:")
        self.save_bar.addSubview_(self.save_cancel_btn)
        self.save_bar.setHidden_(True)
        v.addSubview_(self.save_bar)

        # —— 动态区块 B：内联极简选色抽屉（14 枚精选护眼色豆 + 彩虹滑条，替代系统 Colors 大圆盘）——
        self.picker_drawer = CardBoxView.alloc().initWithFrame_(AppKit.NSMakeRect(x, y, w, 122))
        self.picker_title_lbl = self._make_label(
            "", AppKit.NSMakeRect(10, 8, w - 88, 18), size=11.5, bold=True
        )
        self.picker_drawer.addSubview_(self.picker_title_lbl)

        self.picker_done_btn = AppKit.NSButton.alloc().initWithFrame_(
            AppKit.NSMakeRect(w - 76, 5, 68, 22)
        )
        self.picker_done_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.picker_done_btn.setFont_(AppKit.NSFont.systemFontOfSize_(11.0))
        self.picker_done_btn.setTarget_(self)
        self.picker_done_btn.setAction_("onClosePickerDrawer:")
        self.picker_drawer.addSubview_(self.picker_done_btn)

        # 2 行 x 7 列 = 14 个精选色豆
        self.swatch_dots = []
        dot_size = 26.0
        gap_x = (w - 20.0 - 7 * dot_size) / 6.0
        for idx, hex_c in enumerate(QUICK_SWATCHES):
            row = idx // 7
            col = idx % 7
            dx = 10.0 + col * (dot_size + gap_x)
            dy = 32.0 + row * (dot_size + 6.0)
            dot = SwatchDotView.alloc().initWithFrame_(AppKit.NSMakeRect(dx, dy, dot_size, dot_size))
            dot.hex_color = hex_c
            dot.on_pick = self._on_swatch_picked
            self.picker_drawer.addSubview_(dot)
            self.swatch_dots.append(dot)

        # 彩虹色相滑条
        self.rainbow_bar = RainbowHueBarView.alloc().initWithFrame_(
            AppKit.NSMakeRect(10, 96, w - 20, 18)
        )
        self.rainbow_bar.on_hue_pick = self._on_swatch_picked
        self.picker_drawer.addSubview_(self.rainbow_bar)
        self.picker_drawer.setHidden_(True)
        v.addSubview_(self.picker_drawer)

        # —— 下半部分容器（方便随抽屉展开/收起整体平滑下移）——
        self.lower_container = FlippedView.alloc().initWithFrame_(AppKit.NSMakeRect(0, y, self.PANEL_W, 430))
        v.addSubview_(self.lower_container)

        ly = 4
        # 透卡浓度 + 深色适配
        self.opacity_lbl, self.opacity_val, self.opacity_slider = self._make_slider_row(
            self.lower_container, ly, 4, 45, "onOpacityChanged:"
        )
        ly += 42

        self.dark_cb = self._make_checkbox(self.lower_container, ly, "onDarkModeChanged:")
        ly += 28

        # —— 模式专属参数 ——
        # 1) 彩色透卡专属
        self.stripe_h_lbl, self.stripe_h_val, self.stripe_h_slider = self._make_slider_row(
            self.lower_container, ly, 32, 360, "onStripeHeightChanged:"
        )
        self.stripe_off_lbl, self.stripe_off_val, self.stripe_off_slider = self._make_slider_row(
            self.lower_container, ly + 42, 0, 360, "onStripeOffsetChanged:"
        )
        self.stripe_sync_cb = self._make_checkbox(
            self.lower_container, ly + 86, "onStripeScrollSyncChanged:"
        )

        # 未授权录屏权限时才显示的引导行；授权成功后自动完全隐藏，不占界面干扰
        self.vision_status_lbl = self._make_label(
            "",
            AppKit.NSMakeRect(x, ly + 112, w - 92, 18),
            size=11.0,
            color=AppKit.NSColor.systemOrangeColor(),
        )
        self.lower_container.addSubview_(self.vision_status_lbl)

        self.vision_grant_btn = AppKit.NSButton.alloc().initWithFrame_(
            AppKit.NSMakeRect(x + w - 86, ly + 109, 86, 22)
        )
        self.vision_grant_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.vision_grant_btn.setFont_(AppKit.NSFont.systemFontOfSize_(11.0))
        self.vision_grant_btn.setTarget_(self)
        self.vision_grant_btn.setAction_("onGrantScreenPermission:")
        self.lower_container.addSubview_(self.vision_grant_btn)

        self.stripes_widgets = [
            self.stripe_h_lbl,
            self.stripe_h_val,
            self.stripe_h_slider,
            self.stripe_off_lbl,
            self.stripe_off_val,
            self.stripe_off_slider,
            self.stripe_sync_cb,
            self.vision_status_lbl,
            self.vision_grant_btn,
        ]

        # 2) 专注视窗专属（宽敞按钮，彻底修复“↑ 上移”裁字！）
        self.win_h_lbl, self.win_h_val, self.win_h_slider = self._make_slider_row(
            self.lower_container, ly, 50, 420, "onWindowHeightChanged:"
        )
        self.win_frost_cb = self._make_checkbox(self.lower_container, ly + 42, "onWindowFrostedChanged:")
        self.win_clear_cb = self._make_checkbox(self.lower_container, ly + 66, "onWindowClearChanged:")

        # 178 + 6 + 82 + 6 + 84 = 356px（彻底留足空间，零文字裁切）
        self.win_lock_btn = AppKit.NSButton.alloc().initWithFrame_(
            AppKit.NSMakeRect(x, ly + 92, 178, 26)
        )
        self.win_lock_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.win_lock_btn.setFont_(AppKit.NSFont.systemFontOfSize_(11.5))
        self.win_lock_btn.setTarget_(self)
        self.win_lock_btn.setAction_("onToggleLock:")
        self.lower_container.addSubview_(self.win_lock_btn)

        self.step_up_btn = AppKit.NSButton.alloc().initWithFrame_(
            AppKit.NSMakeRect(x + 184, ly + 92, 82, 26)
        )
        self.step_up_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.step_up_btn.setFont_(AppKit.NSFont.systemFontOfSize_(11.5))
        self.step_up_btn.setTarget_(self)
        self.step_up_btn.setAction_("onStepUp:")
        self.lower_container.addSubview_(self.step_up_btn)

        self.step_down_btn = AppKit.NSButton.alloc().initWithFrame_(
            AppKit.NSMakeRect(x + 272, ly + 92, 84, 26)
        )
        self.step_down_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.step_down_btn.setFont_(AppKit.NSFont.systemFontOfSize_(11.5))
        self.step_down_btn.setTarget_(self)
        self.step_down_btn.setAction_("onStepDown:")
        self.lower_container.addSubview_(self.step_down_btn)

        self.window_widgets = [
            self.win_h_lbl,
            self.win_h_val,
            self.win_h_slider,
            self.win_frost_cb,
            self.win_clear_cb,
            self.win_lock_btn,
            self.step_up_btn,
            self.step_down_btn,
        ]

        # —— 覆盖区域与版面微调 ——
        ly_common = ly + 138

        self.scope_lbl = self._make_label("", AppKit.NSMakeRect(x, ly_common, w, 18), size=12.0, bold=True)
        self.lower_container.addSubview_(self.scope_lbl)

        self.scope_seg = AppKit.NSSegmentedControl.alloc().initWithFrame_(
            AppKit.NSMakeRect(x, ly_common + 22, w, 26)
        )
        self.scope_seg.setSegmentCount_(2)
        self.scope_seg.setWidth_forSegment_(w / 2.0 - 2, 0)
        self.scope_seg.setWidth_forSegment_(w / 2.0 - 2, 1)
        self.scope_seg.setTarget_(self)
        self.scope_seg.setAction_("onScopeChanged:")
        self.lower_container.addSubview_(self.scope_seg)

        self.width_lbl, self.width_val, self.width_slider = self._make_slider_row(
            self.lower_container, ly_common + 54, 480, 2200, "onWidthChanged:"
        )
        self.offx_lbl, self.offx_val, self.offx_slider = self._make_slider_row(
            self.lower_container, ly_common + 96, -500, 500, "onOffsetXChanged:"
        )
        self.topm_lbl, self.topm_val, self.topm_slider = self._make_slider_row(
            self.lower_container, ly_common + 138, 0, 240, "onTopMarginChanged:"
        )

        # 底部按钮与提示
        self.hide_btn = AppKit.NSButton.alloc().initWithFrame_(
            AppKit.NSMakeRect(x, ly_common + 186, w, 30)
        )
        self.hide_btn.setBezelStyle_(AppKit.NSBezelStyleRounded)
        self.hide_btn.setFont_(AppKit.NSFont.boldSystemFontOfSize_(12.0))
        self.hide_btn.setTarget_(self)
        self.hide_btn.setAction_("onHidePanel:")
        self.lower_container.addSubview_(self.hide_btn)

        self.footer_lbl = self._make_label(
            "",
            AppKit.NSMakeRect(x, ly_common + 222, w, 18),
            size=11.0,
            color=AppKit.NSColor.secondaryLabelColor(),
            align=AppKit.NSTextAlignmentCenter,
        )
        self.lower_container.addSubview_(self.footer_lbl)

        self.lower_height = ly_common + 250

    @objc.python_method
    def _relayout_dynamic_sections(self):
        """根据内联收藏条/选色抽屉是否展开，动态平滑调整下半部分位置和面板总高度（保持顶部不动）。"""
        x = 18
        w = self.PANEL_W - 36
        cur_y = self.drawer_anchor_y

        if self.save_bar_open:
            self.save_bar.setFrame_(AppKit.NSMakeRect(x, cur_y, w, 40))
            self.save_bar.setHidden_(False)
            cur_y += 48
        else:
            self.save_bar.setHidden_(True)

        if self.editing_chip_idx is not None:
            self.picker_drawer.setFrame_(AppKit.NSMakeRect(x, cur_y, w, 122))
            self.picker_drawer.setHidden_(False)
            cur_y += 130
        else:
            self.picker_drawer.setHidden_(True)

        self.lower_container.setFrame_(AppKit.NSMakeRect(0, cur_y, self.PANEL_W, self.lower_height))
        total_h = cur_y + self.lower_height
        self.doc_view.setFrame_(AppKit.NSMakeRect(0, 0, self.PANEL_W, total_h))

        # 保持面板顶部 Y 坐标不变，向下平滑伸缩
        cur_frame = self.panel.frame()
        target_frame = self.panel.frameRectForContentRect_(
            AppKit.NSMakeRect(0, 0, self.PANEL_W, total_h)
        )
        new_h = target_frame.size.height
        new_y = cur_frame.origin.y + (cur_frame.size.height - new_h)
        self.panel.setFrame_display_animate_(
            AppKit.NSMakeRect(cur_frame.origin.x, new_y, self.PANEL_W, new_h), True, False
        )

    @objc.python_method
    def _rebuild_palette_popup(self):
        cfg = self.cfg
        self.pal_popup.removeAllItems()
        menu = self.pal_popup.menu()

        cur_key = cfg.get("paletteKey", "contrast")
        selected_item = None

        custom_list = cfg.get("customPalettes", [])
        if custom_list:
            for item in custom_list:
                key = f"custom:{item['id']}"
                mi = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                    f"★ {item['name']}", None, ""
                )
                mi.setRepresentedObject_(key)
                menu.addItem_(mi)
                if cur_key == key:
                    selected_item = mi
            menu.addItem_(AppKit.NSMenuItem.separatorItem())

        pal_names = self._t("palettes")
        for key in PALETTE_ORDER:
            mi = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                pal_names.get(key, key), None, ""
            )
            mi.setRepresentedObject_(key)
            menu.addItem_(mi)
            if cur_key == key:
                selected_item = mi

        if selected_item is not None:
            self.pal_popup.selectItem_(selected_item)
        elif menu.numberOfItems() > 0:
            self.pal_popup.selectItemAtIndex_(0)

    @objc.python_method
    def _sync_active_custom_palette(self):
        cur_key = self.cfg.get("paletteKey", "")
        if cur_key.startswith("custom:"):
            pal_id = cur_key.split(":", 1)[1]
            item = find_custom_palette(self.cfg, pal_id)
            if item is not None:
                item["colors"] = list(self.cfg["colors"])
                item["enabledFlags"] = list(self.cfg["enabledFlags"])

    @objc.python_method
    def _on_chip_clicked(self, idx):
        if self.editing_chip_idx == idx:
            self.editing_chip_idx = None
        else:
            self.editing_chip_idx = idx
            self.save_bar_open = False
        self.sync_ui()

    @objc.python_method
    def _on_swatch_picked(self, hex_color):
        idx = self.editing_chip_idx
        if idx is None or not (0 <= idx < len(self.cfg["colors"])):
            return
        self.cfg["colors"][idx] = hex_color
        self.cfg["enabledFlags"][idx] = True
        self._sync_active_custom_palette()
        self._emit_change(sync=True)

    @objc.python_method
    def sync_ui(self):
        cfg = self.cfg
        self.panel.setTitle_(self._t("panel_title"))
        self.lang_btn.setTitle_(self._t("lang_btn"))

        enabled = bool(cfg.get("enabled", True))
        self.toggle_btn.setTitle_(
            ("● " + self._t("toggle_off")) if enabled else ("○ " + self._t("toggle_on"))
        )

        self.mode_lbl.setStringValue_(self._t("mode_label"))
        self.mode_seg.setLabel_forSegment_(self._t("mode_stripes"), 0)
        self.mode_seg.setLabel_forSegment_(self._t("mode_window"), 1)
        mode = cfg.get("mode", "stripes")
        self.mode_seg.setSelectedSegment_(1 if mode == "window" else 0)

        self.pal_lbl.setStringValue_(self._t("palette_label"))
        self.shuffle_btn.setTitle_(self._t("shuffle"))
        self.save_pal_btn.setTitle_(self._t("save_pal"))
        is_custom = str(cfg.get("paletteKey", "")).startswith("custom:")
        self.del_or_reset_btn.setTitle_(self._t("del_pal") if is_custom else self._t("reset_pal"))

        self._rebuild_palette_popup()

        # 更新 5 个圆角色块 + 勾选状态
        for i in range(5):
            chip = self.color_chips[i]
            chip.hex_color = cfg["colors"][i]
            chip.is_enabled = bool(cfg["enabledFlags"][i])
            chip.is_selected = (self.editing_chip_idx == i)
            chip.setNeedsDisplay_(True)
            self.color_checks[i].setState_(
                AppKit.NSControlStateValueOn if cfg["enabledFlags"][i] else AppKit.NSControlStateValueOff
            )

        # 更新内联收藏条文案
        self.save_input.setPlaceholderString_(self._t("save_placeholder"))
        self.save_ok_btn.setTitle_(self._t("save_ok"))
        self.save_cancel_btn.setTitle_(self._t("save_cancel"))

        # 更新内联选色抽屉文案与激活色豆高亮
        self.picker_done_btn.setTitle_(self._t("picker_done"))
        if self.editing_chip_idx is not None:
            cur_hex = cfg["colors"][self.editing_chip_idx].lower()
            self.picker_title_lbl.setStringValue_(
                self._t("picker_title").format(self.editing_chip_idx + 1)
            )
            for dot in self.swatch_dots:
                dot.is_active = (dot.hex_color.lower() == cur_hex)
                dot.setNeedsDisplay_(True)

        # 通用参数
        self.opacity_lbl.setStringValue_(self._t("opacity"))
        self.opacity_val.setStringValue_(f"{int(cfg['intensity'])}%")
        self.opacity_slider.setDoubleValue_(float(cfg["intensity"]))

        self.dark_cb.setTitle_(self._t("dark_mode"))
        self.dark_cb.setState_(
            AppKit.NSControlStateValueOn if cfg.get("darkMode", False) else AppKit.NSControlStateValueOff
        )

        # 模式专属显隐
        for w in self.stripes_widgets:
            w.setHidden_(mode != "stripes")
        for w in self.window_widgets:
            w.setHidden_(mode != "window")

        # 彩色透卡
        self.stripe_h_lbl.setStringValue_(self._t("stripe_height"))
        self.stripe_h_val.setStringValue_(f"{int(cfg['stripeHeight'])}px")
        self.stripe_h_slider.setDoubleValue_(float(cfg["stripeHeight"]))

        self.stripe_off_lbl.setStringValue_(self._t("stripe_offset"))
        self.stripe_off_val.setStringValue_(f"{int(cfg['stripeOffsetY'])}px")
        self.stripe_off_slider.setDoubleValue_(float(cfg["stripeOffsetY"]))

        self.stripe_sync_cb.setTitle_(self._t("stripe_scroll_sync"))
        self.stripe_sync_cb.setState_(
            AppKit.NSControlStateValueOn if cfg.get("stripeScrollSync", True) else AppKit.NSControlStateValueOff
        )

        # 仅在「彩色透卡 + 开启同步 + 尚未获得录屏权限」时展示授权提示，授权后完全隐藏
        need_prompt = (
            mode == "stripes"
            and bool(cfg.get("stripeScrollSync", True))
            and not has_screen_capture_permission()
        )
        self.vision_status_lbl.setStringValue_(self._t("vision_need_perm"))
        self.vision_grant_btn.setTitle_(self._t("vision_grant_btn"))
        self.vision_status_lbl.setHidden_(not need_prompt)
        self.vision_grant_btn.setHidden_(not need_prompt)

        # 专注视窗
        self.win_h_lbl.setStringValue_(self._t("window_height"))
        self.win_h_val.setStringValue_(f"{int(cfg['windowHeight'])}px")
        self.win_h_slider.setDoubleValue_(float(cfg["windowHeight"]))

        self.win_frost_cb.setTitle_(self._t("window_frosted"))
        self.win_frost_cb.setState_(
            AppKit.NSControlStateValueOn if cfg.get("windowFrosted", True) else AppKit.NSControlStateValueOff
        )
        self.win_clear_cb.setTitle_(self._t("window_clear"))
        self.win_clear_cb.setState_(
            AppKit.NSControlStateValueOn if cfg.get("windowClearSlot", True) else AppKit.NSControlStateValueOff
        )
        locked = bool(cfg.get("windowLocked", False))
        self.win_lock_btn.setTitle_(
            ("🔒 " + self._t("window_unlock")) if locked else ("🔓 " + self._t("window_lock"))
        )
        self.step_up_btn.setTitle_(self._t("step_up"))
        self.step_down_btn.setTitle_(self._t("step_down"))

        # 覆盖区域
        self.scope_lbl.setStringValue_(self._t("scope_label"))
        self.scope_seg.setLabel_forSegment_(self._t("scope_center"), 0)
        self.scope_seg.setLabel_forSegment_(self._t("scope_full"), 1)
        is_full = cfg.get("scope", "center") == "full"
        self.scope_seg.setSelectedSegment_(1 if is_full else 0)

        self.width_lbl.setStringValue_(self._t("width"))
        self.width_val.setStringValue_(f"{int(cfg['width'])}px")
        self.width_slider.setDoubleValue_(float(cfg["width"]))
        self.width_slider.setEnabled_(not is_full)

        self.offx_lbl.setStringValue_(self._t("offset_x"))
        self.offx_val.setStringValue_(f"{int(cfg['offsetX'])}px")
        self.offx_slider.setDoubleValue_(float(cfg["offsetX"]))
        self.offx_slider.setEnabled_(not is_full)

        self.topm_lbl.setStringValue_(self._t("top_margin"))
        self.topm_val.setStringValue_(f"{int(cfg['topMargin'])}px")
        self.topm_slider.setDoubleValue_(float(cfg["topMargin"]))

        self.hide_btn.setTitle_(self._t("hide_panel"))
        self.footer_lbl.setStringValue_(self._t("footer_tip"))

        self._relayout_dynamic_sections()

    @objc.python_method
    def show_panel(self):
        self.sync_ui()
        AppKit.NSApp.activateIgnoringOtherApps_(True)
        self.panel.setLevel_(AppKit.NSFloatingWindowLevel + 2)
        self.panel.makeKeyAndOrderFront_(None)

    @objc.python_method
    def ensure_front(self):
        if self.panel and self.panel.isVisible():
            self.panel.setLevel_(AppKit.NSFloatingWindowLevel + 2)
            self.panel.orderFront_(None)

    @objc.python_method
    def contains_screen_point(self, screen_pt):
        if not self.panel or not self.panel.isVisible():
            return False
        f = self.panel.frame()
        return (
            f.origin.x <= screen_pt.x <= f.origin.x + f.size.width
            and f.origin.y <= screen_pt.y <= f.origin.y + f.size.height
        )

    @objc.python_method
    def _emit_change(self, sync=True):
        if sync:
            self.sync_ui()
        if self.on_change:
            self.on_change()

    # —— 交互回调 ——
    def onToggleEnabled_(self, sender):
        self.cfg["enabled"] = not bool(self.cfg.get("enabled", True))
        self._emit_change()

    def onToggleLang_(self, sender):
        self.cfg["lang"] = "en" if self.cfg.get("lang", "zh") == "zh" else "zh"
        self._emit_change()

    def onModeChanged_(self, sender):
        self.cfg["mode"] = "window" if sender.selectedSegment() == 1 else "stripes"
        self.cfg["enabled"] = True
        self._emit_change()

    def onPaletteChanged_(self, sender):
        item = sender.selectedItem()
        if item is None:
            return
        key = item.representedObject()
        if not key:
            return
        if str(key).startswith("custom:"):
            pal_id = str(key).split(":", 1)[1]
            custom = find_custom_palette(self.cfg, pal_id)
            if custom:
                self.cfg["paletteKey"] = str(key)
                self.cfg["colors"] = list(custom["colors"])
                self.cfg["enabledFlags"] = list(custom["enabledFlags"])
                self._emit_change()
        elif key in BUILTIN_PALETTES:
            pal = BUILTIN_PALETTES[key]
            self.cfg["paletteKey"] = key
            self.cfg["colors"] = list(pal["colors"])
            self.cfg["enabledFlags"] = list(pal["defaultEnabled"])
            self._emit_change()

    def onShuffleColors_(self, sender):
        shuffle_active_colors(self.cfg)
        self._sync_active_custom_palette()
        self._emit_change()

    def onOpenSaveBar_(self, sender):
        self.save_bar_open = not self.save_bar_open
        if self.save_bar_open:
            self.editing_chip_idx = None
            next_idx = len(self.cfg.get("customPalettes", [])) + 1
            self.save_input.setStringValue_(f"{self._t('default_pal_name')} {next_idx}")
        self.sync_ui()
        if self.save_bar_open:
            self.panel.makeFirstResponder_(self.save_input)
            self.save_input.selectText_(None)

    def onConfirmSavePalette_(self, sender):
        next_idx = len(self.cfg.get("customPalettes", [])) + 1
        name = self.save_input.stringValue().strip()
        if not name:
            name = f"{self._t('default_pal_name')} {next_idx}"
        add_custom_palette(self.cfg, name)
        self.save_bar_open = False
        self._emit_change()

    def onCancelSaveBar_(self, sender):
        self.save_bar_open = False
        self.sync_ui()

    def onClosePickerDrawer_(self, sender):
        self.editing_chip_idx = None
        self.sync_ui()

    def onDeleteOrResetPalette_(self, sender):
        cur_key = str(self.cfg.get("paletteKey", "contrast"))
        if cur_key.startswith("custom:"):
            pal_id = cur_key.split(":", 1)[1]
            delete_custom_palette(self.cfg, pal_id)
            self._emit_change()
        else:
            pal = BUILTIN_PALETTES.get(cur_key, BUILTIN_PALETTES["contrast"])
            self.cfg["colors"] = list(pal["colors"])
            self.cfg["enabledFlags"] = list(pal["defaultEnabled"])
            self._emit_change()

    def onColorFlagChanged_(self, sender):
        idx = sender.tag()
        checked = sender.state() == AppKit.NSControlStateValueOn
        if not checked and sum(1 for f in self.cfg["enabledFlags"] if f) <= 1:
            sender.setState_(AppKit.NSControlStateValueOn)
            return
        self.cfg["enabledFlags"][idx] = checked
        self._sync_active_custom_palette()
        self.color_chips[idx].is_enabled = checked
        self.color_chips[idx].setNeedsDisplay_(True)
        self._emit_change(sync=False)

    def onOpacityChanged_(self, sender):
        self.cfg["intensity"] = int(round(sender.doubleValue()))
        self.opacity_val.setStringValue_(f"{self.cfg['intensity']}%")
        self._emit_change(sync=False)

    def onDarkModeChanged_(self, sender):
        self.cfg["darkMode"] = sender.state() == AppKit.NSControlStateValueOn
        self._emit_change(sync=False)

    def onStripeHeightChanged_(self, sender):
        self.cfg["stripeHeight"] = int(round(sender.doubleValue()))
        self.stripe_h_val.setStringValue_(f"{self.cfg['stripeHeight']}px")
        self._emit_change(sync=False)

    def onStripeOffsetChanged_(self, sender):
        self.cfg["stripeOffsetY"] = int(round(sender.doubleValue()))
        self.stripe_off_val.setStringValue_(f"{self.cfg['stripeOffsetY']}px")
        self._emit_change(sync=False)

    def onStripeScrollSyncChanged_(self, sender):
        enabled = sender.state() == AppKit.NSControlStateValueOn
        self.cfg["stripeScrollSync"] = enabled
        if enabled and not has_screen_capture_permission():
            request_screen_capture_permission()
        self._emit_change(sync=True)

    def onGrantScreenPermission_(self, sender):
        request_screen_capture_permission()
        self.sync_ui()

    def onWindowHeightChanged_(self, sender):
        self.cfg["windowHeight"] = int(round(sender.doubleValue()))
        self.win_h_val.setStringValue_(f"{self.cfg['windowHeight']}px")
        self._emit_change(sync=False)

    def onWindowFrostedChanged_(self, sender):
        self.cfg["windowFrosted"] = sender.state() == AppKit.NSControlStateValueOn
        self._emit_change(sync=False)

    def onWindowClearChanged_(self, sender):
        self.cfg["windowClearSlot"] = sender.state() == AppKit.NSControlStateValueOn
        self._emit_change(sync=False)

    def onToggleLock_(self, sender):
        self.cfg["windowLocked"] = not bool(self.cfg.get("windowLocked", False))
        self._emit_change()

    def onStepUp_(self, sender):
        self.cfg["windowLocked"] = True
        self.cfg["windowY"] = max(40.0, float(self.cfg.get("windowY", 360)) - 36.0)
        self._emit_change()

    def onStepDown_(self, sender):
        self.cfg["windowLocked"] = True
        self.cfg["windowY"] = float(self.cfg.get("windowY", 360)) + 36.0
        self._emit_change()

    def onScopeChanged_(self, sender):
        self.cfg["scope"] = "full" if sender.selectedSegment() == 1 else "center"
        self._emit_change()

    def onWidthChanged_(self, sender):
        self.cfg["width"] = int(round(sender.doubleValue()))
        self.width_val.setStringValue_(f"{self.cfg['width']}px")
        self._emit_change(sync=False)

    def onOffsetXChanged_(self, sender):
        self.cfg["offsetX"] = int(round(sender.doubleValue()))
        self.offx_val.setStringValue_(f"{self.cfg['offsetX']}px")
        self._emit_change(sync=False)

    def onTopMarginChanged_(self, sender):
        self.cfg["topMargin"] = int(round(sender.doubleValue()))
        self.topm_val.setStringValue_(f"{self.cfg['topMargin']}px")
        self._emit_change(sync=False)

    def onHidePanel_(self, sender):
        self.panel.orderOut_(None)
