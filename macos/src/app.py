# -*- coding: utf-8 -*-
"""ADHD-Tint macOS 桌面应用主入口（菜单栏常驻 + 本地视觉 1:1 滚动同步 + 60fps 专注视窗）。"""

import os
import sys

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import AppKit
import Foundation
import objc

from config import I18N, load_config, save_config
from overlay import OverlayController
from panel import ControlPanelController
from vision_sync import VisualScrollTracker


def create_status_bar_icon(active=True):
    """绘制 18x18pt 菜单栏图标：开启为白底三色条，暂停为 macOS 原生镂空模板图标。"""
    size = AppKit.NSMakeSize(18, 18)
    img = AppKit.NSImage.alloc().initWithSize_(size)
    img.lockFocus()

    if active:
        AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(1.0, 1.0, 1.0, 0.96).setFill()
        badge = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            AppKit.NSMakeRect(1.0, 1.0, 16.0, 16.0), 4.0, 4.0
        )
        badge.fill()
        AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(0.09, 0.11, 0.16, 0.20).setStroke()
        badge.setLineWidth_(0.8)
        badge.stroke()

        bars = [
            (3.0, 11.4, 9.0, (0.851, 0.420, 0.220)),
            (3.0, 7.8, 12.0, (0.898, 0.686, 0.216)),
            (3.0, 4.2, 8.3, (0.494, 0.604, 0.478)),
        ]
        for x, y, w, (r, g, b) in bars:
            AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, b, 1.0).setFill()
            p = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                AppKit.NSMakeRect(x, y, w, 2.4), 1.2, 1.2
            )
            p.fill()
        img.unlockFocus()
        img.setTemplate_(False)
    else:
        # 暂停态：实心圆角块内部镂空三道圆角条，配合 setTemplate_(True) 自动适配深/浅色菜单栏
        cutout = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            AppKit.NSMakeRect(1.0, 1.0, 16.0, 16.0), 4.0, 4.0
        )
        for x, y, w in [(3.0, 11.4, 9.0), (3.0, 7.8, 12.0), (3.0, 4.2, 8.3)]:
            bar = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                AppKit.NSMakeRect(x, y, w, 2.4), 1.2, 1.2
            )
            cutout.appendBezierPath_(bar)
        cutout.setWindingRule_(AppKit.NSEvenOddWindingRule)
        AppKit.NSColor.blackColor().setFill()
        cutout.fill()
        img.unlockFocus()
        img.setTemplate_(True)

    return img


class ADHDTintAppDelegate(AppKit.NSObject):
    def applicationDidFinishLaunching_(self, notification):
        self.cfg = load_config()
        self.overlay = OverlayController(self.cfg)
        self.vision_tracker = VisualScrollTracker()
        self.panel_ctrl = ControlPanelController.alloc().initWithConfig_onChange_onResetScroll_(
            self.cfg, self.on_config_changed, self._reset_scroll_tracking
        )

        self._setup_status_bar()
        self._start_frame_timer()
        self._start_activity_monitors()

        nc = Foundation.NSNotificationCenter.defaultCenter()
        nc.addObserver_selector_name_object_(
            self,
            "onScreenChanged:",
            AppKit.NSApplicationDidChangeScreenParametersNotification,
            None,
        )

        self.panel_ctrl.show_panel()

    def applicationWillTerminate_(self, notification):
        mon = getattr(self, "global_activity_monitor", None)
        if mon is not None:
            AppKit.NSEvent.removeMonitor_(mon)

    @objc.python_method
    def _reset_scroll_tracking(self):
        self.vision_tracker.reset()
        self.overlay.reset_scroll_phase()

    @objc.python_method
    def _t(self, key):
        lang = self.cfg.get("lang", "zh")
        return I18N.get(lang, I18N["zh"]).get(key, key)

    @objc.python_method
    def _setup_status_bar(self):
        self.status_item = AppKit.NSStatusBar.systemStatusBar().statusItemWithLength_(
            AppKit.NSVariableStatusItemLength
        )
        self._rebuild_menu()

    @objc.python_method
    def _rebuild_menu(self):
        enabled = bool(self.cfg.get("enabled", True))
        mode = self.cfg.get("mode", "stripes")

        btn = self.status_item.button()
        if btn:
            btn.setImage_(create_status_bar_icon(active=enabled))
            btn.setToolTip_(self._t("app_name"))

        menu = AppKit.NSMenu.alloc().init()

        toggle_title = self._t("toggle_off") if enabled else self._t("toggle_on")
        item_toggle = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            toggle_title, "menuToggleOverlay:", ""
        )
        item_toggle.setTarget_(self)
        menu.addItem_(item_toggle)

        menu.addItem_(AppKit.NSMenuItem.separatorItem())

        for key, label_key, sel in [
            ("stripes", "mode_stripes", "menuModeStripes:"),
            ("window", "mode_window", "menuModeWindow:"),
        ]:
            it = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                self._t(label_key), sel, ""
            )
            it.setTarget_(self)
            it.setState_(
                AppKit.NSControlStateValueOn if (enabled and mode == key) else AppKit.NSControlStateValueOff
            )
            menu.addItem_(it)

        menu.addItem_(AppKit.NSMenuItem.separatorItem())

        item_lock = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            self._t("menu_lock_window"), "menuToggleLock:", ""
        )
        item_lock.setTarget_(self)
        menu.addItem_(item_lock)

        item_panel = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            self._t("menu_show_panel"), "menuShowPanel:", ""
        )
        item_panel.setTarget_(self)
        menu.addItem_(item_panel)

        menu.addItem_(AppKit.NSMenuItem.separatorItem())

        item_quit = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            self._t("menu_quit"), "terminate:", "q"
        )
        menu.addItem_(item_quit)

        self.status_item.setMenu_(menu)

    @objc.python_method
    def _start_frame_timer(self):
        self.timer = Foundation.NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            1.0 / 60.0, self, "onTick:", None, True
        )
        Foundation.NSRunLoop.currentRunLoop().addTimer_forMode_(
            self.timer, Foundation.NSRunLoopCommonModes
        )

    @objc.python_method
    def _handle_global_activity(self, event):
        try:
            if not self.cfg.get("enabled", True):
                return
            if self.cfg.get("mode", "stripes") != "stripes":
                return
            if not self.cfg.get("stripeScrollSync", True):
                return

            pt = AppKit.NSEvent.mouseLocation()
            if self.panel_ctrl.contains_screen_point(pt):
                return
            # 拖动右侧滚动条时鼠标可能在正文最右边缘外侧，因此拖动事件放宽 X 判定
            if event.type() == AppKit.NSEventTypeScrollWheel:
                if not self.overlay.is_point_in_overlay(pt):
                    return

            self.vision_tracker.notify_activity(self.overlay, pt)
        except Exception:
            pass

    @objc.python_method
    def _start_activity_monitors(self):
        # 监听滚轮/触控板滚动 + 左键拖动滚动条，仅在滚动窗口期内唤醒视觉追踪（静止 0 耗电）
        mask = AppKit.NSEventMaskScrollWheel | AppKit.NSEventMaskLeftMouseDragged
        self.global_activity_monitor = AppKit.NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
            mask,
            self._handle_global_activity,
        )

    def onTick_(self, timer):
        if not self.cfg.get("enabled", True):
            return
        mode = self.cfg.get("mode", "stripes")
        if mode == "window":
            self.overlay.update_mouse_y()
        elif mode == "stripes" and self.cfg.get("stripeScrollSync", True):
            new_phase = self.vision_tracker.tick(self.overlay)
            if new_phase is not None:
                self.overlay.set_scroll_phase(new_phase)

    def onScreenChanged_(self, notification):
        self.vision_tracker.reset()
        self.overlay.refresh()
        self.panel_ctrl.ensure_front()

    @objc.python_method
    def on_config_changed(self):
        save_config(self.cfg)
        self.vision_tracker.refresh_permission()
        if not self.cfg.get("enabled", True) or self.cfg.get("mode") != "stripes":
            self.vision_tracker.reset()
        self.overlay.refresh()
        self.panel_ctrl.ensure_front()
        self._rebuild_menu()

    # —— 菜单栏动作 ——
    def menuToggleOverlay_(self, sender):
        self.cfg["enabled"] = not bool(self.cfg.get("enabled", True))
        self.panel_ctrl.sync_ui()
        self.on_config_changed()

    def menuModeStripes_(self, sender):
        self.cfg["mode"] = "stripes"
        self.cfg["enabled"] = True
        self.panel_ctrl.sync_ui()
        self.on_config_changed()

    def menuModeWindow_(self, sender):
        self.cfg["mode"] = "window"
        self.cfg["enabled"] = True
        self.panel_ctrl.sync_ui()
        self.on_config_changed()

    def menuToggleLock_(self, sender):
        self.cfg["mode"] = "window"
        self.cfg["enabled"] = True
        self.cfg["windowLocked"] = not bool(self.cfg.get("windowLocked", False))
        self.panel_ctrl.sync_ui()
        self.on_config_changed()

    def menuShowPanel_(self, sender):
        self.vision_tracker.refresh_permission()
        self.panel_ctrl.show_panel()

    def applicationShouldHandleReopen_hasVisibleWindows_(self, app, has_visible):
        self.vision_tracker.refresh_permission()
        self.panel_ctrl.show_panel()
        return True


def main():
    app = AppKit.NSApplication.sharedApplication()
    app.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)
    delegate = ADHDTintAppDelegate.alloc().init()
    app.setDelegate_(delegate)
    app.run()


if __name__ == "__main__":
    main()
