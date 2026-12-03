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
        self.panel_ctrl.on_pill_menu = self._popup_pill_menu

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
        wnc = AppKit.NSWorkspace.sharedWorkspace().notificationCenter()
        wnc.addObserver_selector_name_object_(
            self,
            "onAppActivated:",
            AppKit.NSWorkspaceDidActivateApplicationNotification,
            None,
        )

        self.panel_ctrl.show_panel()

    def applicationWillTerminate_(self, notification):
        for attr in ("global_activity_monitor", "global_key_monitor", "local_key_monitor"):
            mon = getattr(self, attr, None)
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
        # 使用最紧凑方形宽度 + autosaveName（记住 ⌘ 拖放位置，显著减少被刘海屏/多菜单应用挤掉的概率）
        self.status_item = AppKit.NSStatusBar.systemStatusBar().statusItemWithLength_(
            AppKit.NSSquareStatusItemLength
        )
        try:
            self.status_item.setAutosaveName_("io.simonescoop.adhdtint.statusitem")
            self.status_item.setVisible_(True)
        except Exception:
            pass
        self._rebuild_menu()

    @objc.python_method
    def _build_menu_object(self):
        enabled = bool(self.cfg.get("enabled", True))
        mode = self.cfg.get("mode", "stripes")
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

        pill_vis = self.panel_ctrl.is_pill_visible()
        pill_title = self._t("menu_hide_pill") if pill_vis else self._t("menu_show_pill")
        item_pill = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            pill_title, "menuTogglePill:", ""
        )
        item_pill.setTarget_(self)
        menu.addItem_(item_pill)

        menu.addItem_(AppKit.NSMenuItem.separatorItem())

        item_quit = AppKit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            self._t("menu_quit"), "terminate:", "q"
        )
        menu.addItem_(item_quit)
        return menu

    @objc.python_method
    def _rebuild_menu(self):
        enabled = bool(self.cfg.get("enabled", True))
        try:
            self.status_item.setVisible_(True)
        except Exception:
            pass
        btn = self.status_item.button()
        if btn:
            btn.setImage_(create_status_bar_icon(active=enabled))
            btn.setToolTip_(self._t("app_name"))
        self.status_item.setMenu_(self._build_menu_object())

    @objc.python_method
    def _popup_pill_menu(self, view, event):
        menu = self._build_menu_object()
        AppKit.NSMenu.popUpContextMenu_withEvent_forView_(menu, event, view)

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
            # 鼠标左键点击（切标签页 / 切文档 / 划词）：立刻静默冷却防切页闪跳
            if event.type() == AppKit.NSEventTypeLeftMouseDown:
                self.vision_tracker.reset(with_cooldown=True)
                return

            if event.type() != AppKit.NSEventTypeScrollWheel:
                return
            if not self.overlay.is_point_in_overlay(pt):
                return
            try:
                scroll_dy = float(event.scrollingDeltaY())
                if abs(scroll_dy) < 0.01:
                    scroll_dy = float(event.deltaY()) * 10.0
            except Exception:
                scroll_dy = 0.0
            if abs(scroll_dy) < 0.01:
                return

            self.vision_tracker.notify_activity(self.overlay, pt, scroll_delta_y=scroll_dy)
        except Exception:
            pass

    @objc.python_method
    def _handle_hotkey_event(self, event):
        try:
            mods = int(event.modifierFlags()) & AppKit.NSEventModifierFlagDeviceIndependentFlagsMask
            opt_only = AppKit.NSEventModifierFlagOption
            if mods != opt_only:
                return False
            kc = int(event.keyCode())
            if kc == 17:  # ⌥+T 一键开关透卡
                self.menuToggleOverlay_(None)
                return True
            if kc == 35:  # ⌥+P 一键显示/收起面板
                self.panel_ctrl.toggle_panel()
                self._rebuild_menu()
                return True
        except Exception:
            pass
        return False

    @objc.python_method
    def _start_activity_monitors(self):
        # 仅监听滚轮/触控板滚动 + 左键点击冷却（不再误把划词选字/切标签拖拽当成滚动）
        mask = AppKit.NSEventMaskScrollWheel | AppKit.NSEventMaskLeftMouseDown
        self.global_activity_monitor = AppKit.NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
            mask,
            self._handle_global_activity,
        )
        # 全局与本地快捷键监听（⌥+T 开关透卡、⌥+P 唤出/收起面板）
        self.global_key_monitor = AppKit.NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
            AppKit.NSEventMaskKeyDown,
            lambda ev: self._handle_hotkey_event(ev),
        )
        self.local_key_monitor = AppKit.NSEvent.addLocalMonitorForEventsMatchingMask_handler_(
            AppKit.NSEventMaskKeyDown,
            lambda ev: None if self._handle_hotkey_event(ev) else ev,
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
        self.vision_tracker.reset(with_cooldown=True)
        self.overlay.refresh()
        self.panel_ctrl.ensure_front()

    def onAppActivated_(self, notification):
        # 切换前台应用（含菜单项多的应用或全屏应用）时刷新菜单栏可见性并进入切文档冷却防闪
        try:
            self.status_item.setVisible_(True)
        except Exception:
            pass
        self.vision_tracker.reset(with_cooldown=True)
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
        self._rebuild_menu()

    def menuTogglePill_(self, sender):
        if self.panel_ctrl.is_pill_visible():
            self.panel_ctrl.hide_pill(manual=True)
        else:
            self.panel_ctrl.show_pill()
        self._rebuild_menu()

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
