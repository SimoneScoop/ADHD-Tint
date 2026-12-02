# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 桌面版配置、内置与自定义收藏配色及双语字典管理。"""

import colorsys
import json
import os
import random
import time

APPDATA_ROOT = os.environ.get("APPDATA") or os.path.expanduser("~")
APP_SUPPORT_DIR = os.path.join(APPDATA_ROOT, "ADHD-Tint")
CONFIG_PATH = os.path.join(APP_SUPPORT_DIR, "config.json")

BUILTIN_PALETTES = {
    "contrast": {
        "colors": ["#2563eb", "#f59e0b", "#10b981", "#ec4899", "#8b5cf6"],
        "defaultEnabled": [True, True, True, False, False],
    },
    "duo": {
        "colors": ["#3b82f6", "#f59e0b", "#10b981", "#f43f5e", "#64748b"],
        "defaultEnabled": [True, True, False, False, False],
    },
    "fresh": {
        "colors": ["#16a34a", "#0284c7", "#eab308", "#f43f5e", "#7c3aed"],
        "defaultEnabled": [True, True, True, True, False],
    },
    "pastel": {
        "colors": ["#ec4899", "#06b6d4", "#facc15", "#8b5cf6", "#fb923c"],
        "defaultEnabled": [True, True, True, True, False],
    },
    "calm": {
        "colors": ["#059669", "#d97706", "#0284c7", "#dc2626", "#4f46e5"],
        "defaultEnabled": [True, True, True, False, False],
    },
}

QUICK_SWATCHES = [
    "#ef4444", "#f97316", "#f59e0b", "#eab308", "#84cc16", "#22c55e", "#10b981",
    "#14b8a6", "#06b6d4", "#0ea5e9", "#3b82f6", "#6366f1", "#a855f7", "#ec4899",
]

PALETTE_ORDER = ["contrast", "duo", "fresh", "pastel", "calm"]

I18N = {
    "zh": {
        "app_name": "ADHD透卡 · ADHD-Tint",
        "panel_title": "ADHD透卡 · ADHD-Tint",
        "lang_btn": "EN",
        "toggle_on": "开启屏幕透卡",
        "toggle_off": "暂停屏幕透卡",
        "toggle_on_title": "透卡已暂停 · 点击开启",
        "toggle_off_title": "透卡已开启 · 点击暂停",
        "mode_label": "透卡模式",
        "mode_stripes": "彩色透卡",
        "mode_window": "专注视窗",
        "palette_label": "配色方案",
        "palette_hint": "点色块换色 · 勾下方启用",
        "shuffle": "换序",
        "save_pal": "+ 收藏",
        "del_pal": "删除",
        "reset_pal": "重置",
        "save_placeholder": "输入方案名（如：蓝黄护眼）",
        "save_ok": "保存",
        "save_cancel": "取消",
        "default_pal_name": "我的配色",
        "picker_title": "色块 #{} 选色",
        "picker_done": "完成",
        "opacity": "透卡浓度",
        "stripe_height": "透卡行高",
        "stripe_offset": "上下微调",
        "stripe_scroll_sync": "画面视觉同步（1:1 粘住文字）",
        "window_height": "专注视窗高度",
        "window_frosted": "毛玻璃虚化周边",
        "window_clear": "视窗纯透明（无底色）",
        "window_lock": "定格视窗",
        "window_unlock": "解锁随行",
        "step_up": "↑ 上移",
        "step_down": "↓ 下移",
        "dark_mode": "深色屏幕适配",
        "scope_label": "覆盖区域",
        "scope_center": "正文宽度",
        "scope_full": "铺满全屏",
        "width": "透卡宽度",
        "offset_x": "左右微调",
        "top_margin": "顶部留白",
        "bottom_margin": "底部留白",
        "hide_panel": "仅留透卡（收起面板）",
        "footer_tip": "全屏鼠标穿透 · 右下角系统托盘随时唤醒",
        "footer_tip_hotkey": "快捷键 {} 一键开/关 · 托盘随时唤醒",
        "hotkey_badge": "快捷键 {}",
        "menu_show_panel": "打开调节面板",
        "menu_lock_window": "定格 / 解锁专注视窗",
        "menu_quit": "退出 ADHD透卡",
        "palettes": {
            "contrast": "冷暖交替",
            "duo": "蓝黄双色",
            "fresh": "晴空撞色",
            "pastel": "糖果多巴胺",
            "calm": "森系护眼",
        },
    },
    "en": {
        "app_name": "ADHD-Tint",
        "panel_title": "ADHD-Tint · Reading Veil",
        "lang_btn": "中",
        "toggle_on": "Enable Screen Overlay",
        "toggle_off": "Pause Screen Overlay",
        "toggle_on_title": "Overlay Paused · Click to Enable",
        "toggle_off_title": "Overlay Active · Click to Pause",
        "mode_label": "Overlay Mode",
        "mode_stripes": "Color Stripes",
        "mode_window": "Focus Window",
        "palette_label": "Palette",
        "palette_hint": "Click swatch · Check below",
        "shuffle": "Shuffle",
        "save_pal": "+ Save",
        "del_pal": "Delete",
        "reset_pal": "Reset",
        "save_placeholder": "Palette name (e.g. Soft Blue)",
        "save_ok": "Save",
        "save_cancel": "Cancel",
        "default_pal_name": "My Palette",
        "picker_title": "Swatch #{} Color",
        "picker_done": "Done",
        "opacity": "Tint Opacity",
        "stripe_height": "Stripe Height",
        "stripe_offset": "Vertical Shift",
        "stripe_scroll_sync": "Visual Scroll Sync (1:1 Lock)",
        "window_height": "Window Height",
        "window_frosted": "Frosted Glass Blur",
        "window_clear": "Clear Reading Slot",
        "window_lock": "Lock Window",
        "window_unlock": "Unlock",
        "step_up": "↑ Up",
        "step_down": "↓ Down",
        "dark_mode": "Dark Screen Mode",
        "scope_label": "Coverage",
        "scope_center": "Center Column",
        "scope_full": "Full Screen",
        "width": "Overlay Width",
        "offset_x": "Horizontal Shift",
        "top_margin": "Top Margin",
        "bottom_margin": "Bottom Margin",
        "hide_panel": "Hide Panel (Keep Overlay)",
        "footer_tip": "100% Click-Through · Reopen from System Tray",
        "footer_tip_hotkey": "Press {} to Toggle · Reopen from Tray",
        "hotkey_badge": "Hotkey {}",
        "menu_show_panel": "Open Control Panel",
        "menu_lock_window": "Lock / Unlock Focus Window",
        "menu_quit": "Quit ADHD-Tint",
        "palettes": {
            "contrast": "Warm & Cool",
            "duo": "Blue & Amber",
            "fresh": "Clear Sky",
            "pastel": "Soft Dopamine",
            "calm": "Forest Calm",
        },
    },
}


def default_config():
    p = BUILTIN_PALETTES["contrast"]
    return {
        "lang": "zh",
        "enabled": True,
        "mode": "stripes",          # "stripes" | "window"
        "paletteKey": "contrast",
        "colors": list(p["colors"]),
        "enabledFlags": list(p["defaultEnabled"]),
        "customPalettes": [],
        "intensity": 16,
        "darkMode": False,
        "scope": "center",
        "width": 1000,
        "offsetX": 0,
        "topMargin": 48,
        "bottomMargin": 48,
        "stripeHeight": 110,
        "stripeOffsetY": 0,
        "stripeScrollSync": True,
        "windowHeight": 150,
        "windowFrosted": True,
        "windowClearSlot": True,
        "windowLocked": False,
        "windowY": 380,
    }


def load_config():
    cfg = default_config()
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                for k, v in saved.items():
                    if k in cfg:
                        cfg[k] = v
    except Exception:
        pass

    if cfg.get("mode") not in ("stripes", "window"):
        cfg["mode"] = "stripes"
    if not isinstance(cfg.get("colors"), list) or len(cfg["colors"]) != 5:
        cfg["colors"] = list(BUILTIN_PALETTES["contrast"]["colors"])
    if not isinstance(cfg.get("enabledFlags"), list) or len(cfg["enabledFlags"]) != 5:
        cfg["enabledFlags"] = [True, True, True, False, False]
    if not any(cfg["enabledFlags"]):
        cfg["enabledFlags"][0] = True

    valid_custom = []
    if isinstance(cfg.get("customPalettes"), list):
        for item in cfg["customPalettes"]:
            if (
                isinstance(item, dict)
                and item.get("id")
                and item.get("name")
                and isinstance(item.get("colors"), list)
                and len(item["colors"]) == 5
                and isinstance(item.get("enabledFlags"), list)
                and len(item["enabledFlags"]) == 5
            ):
                valid_custom.append(item)
    cfg["customPalettes"] = valid_custom
    return cfg


def save_config(cfg):
    try:
        os.makedirs(APP_SUPPORT_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def get_active_colors(cfg):
    colors = cfg.get("colors", [])
    flags = cfg.get("enabledFlags", [])
    active = [c for c, on in zip(colors, flags) if on]
    if not active and colors:
        return [colors[0]]
    return active or ["#2563eb", "#f59e0b"]


def hex_to_rgb255(hex_str):
    s = (hex_str or "#2563eb").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except Exception:
        return (37, 99, 235)


def hue_to_hex(hue_0_to_1):
    h = max(0.0, min(1.0, float(hue_0_to_1)))
    r, g, b = colorsys.hsv_to_rgb(h, 0.78, 0.92)
    return "#{:02x}{:02x}{:02x}".format(
        int(round(r * 255)), int(round(g * 255)), int(round(b * 255))
    )


def shuffle_active_colors(cfg):
    indices = [i for i, on in enumerate(cfg["enabledFlags"]) if on]
    if len(indices) < 2:
        return
    vals = [cfg["colors"][i] for i in indices]
    orig = list(vals)
    for _ in range(5):
        random.shuffle(vals)
        if vals != orig:
            break
    for idx, val in zip(indices, vals):
        cfg["colors"][idx] = val


def add_custom_palette(cfg, name):
    pal_id = f"cp_{int(time.time() * 1000)}"
    item = {
        "id": pal_id,
        "name": name.strip() or "我的配色",
        "colors": list(cfg["colors"]),
        "enabledFlags": list(cfg["enabledFlags"]),
    }
    cfg.setdefault("customPalettes", []).insert(0, item)
    cfg["paletteKey"] = f"custom:{pal_id}"
    return item


def delete_custom_palette(cfg, pal_id):
    items = cfg.get("customPalettes", [])
    cfg["customPalettes"] = [it for it in items if it.get("id") != pal_id]
    cfg["paletteKey"] = "contrast"
    pal = BUILTIN_PALETTES["contrast"]
    cfg["colors"] = list(pal["colors"])
    cfg["enabledFlags"] = list(pal["defaultEnabled"])


def find_custom_palette(cfg, pal_id):
    for it in cfg.get("customPalettes", []):
        if it.get("id") == pal_id:
            return it
    return None
