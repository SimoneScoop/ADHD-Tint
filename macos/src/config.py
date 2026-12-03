# -*- coding: utf-8 -*-
"""ADHD-Tint macOS 桌面版配置（全屏比例自适应、零 px 单位、收藏配色及双语字典）。"""

import colorsys
import json
import os
import random
import time

APP_SUPPORT_DIR = os.path.expanduser("~/Library/Application Support/ADHD-Tint")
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
        "colors": ["#059669", "#c98a5b", "#0284c7", "#dc2626", "#4f46e5"],
        "defaultEnabled": [True, True, True, False, False],
    },
}

QUICK_SWATCHES = [
    "#ef4444", "#f97316", "#f59e0b", "#eab308", "#84cc16", "#22c55e", "#10b981",
    "#14b8a6", "#06b6d4", "#0ea5e9", "#3b82f6", "#6366f1", "#a855f7", "#ec4899",
]

PALETTE_ORDER = ["calm", "contrast", "duo", "fresh", "pastel"]
STRIPE_DIVIDER_WIDTHS = (0.0, 1.0, 2.0, 3.0, 5.0, 7.0)

I18N = {
    "zh": {
        "app_name": "ADHD透卡 · ADHD-Tint",
        "panel_title": "ADHD透卡 · ADHD-Tint",
        "lang_btn": "EN",
        "toggle_on": "开启屏幕透卡",
        "toggle_off": "关闭屏幕透卡",
        "power_on": "开",
        "power_off": "关",
        "mode_stripes": "彩色透卡",
        "mode_window": "专注视窗",
        "shuffle": "换序",
        "save_pal": "收藏",
        "del_pal": "删除",
        "reset_pal": "重置",
        "save_placeholder": "输入配色名",
        "save_ok": "保存",
        "save_cancel": "取消",
        "default_pal_name": "我的配色",
        "picker_title": "色块 #{} 选色",
        "picker_done": "完成",
        "opacity": "浓度",
        "stripe_height": "透卡行高",
        "stripe_divider": "分割线",
        "divider_labels": ["无", "极细", "细", "中", "粗", "加粗"],
        "stripe_offset": "上下微调",
        "stripe_scroll_sync": "滚轮同步",
        "vision_need_perm": "请在录屏列表开启 python3 后重启",
        "vision_grant_btn": "去授权",
        "window_height": "视窗高度",
        "window_frosted": "毛玻璃虚化",
        "window_clear": "视窗纯透明",
        "window_lock": "定格视窗",
        "window_unlock": "已定格",
        "step_up": "上移",
        "step_down": "下移",
        "dark_mode": "深色屏幕",
        "width_pct": "宽度",
        "width_full_tag": "全屏",
        "reset_full": "重置全屏",
        "pos_x": "左右位置",
        "top_margin": "顶部留白",
        "bottom_margin": "底部留白",
        "hide_panel": "收起面板",
        "footer_tip": "⌥+T 开关 · 收起变悬浮微标",
        "menu_show_panel": "打开调节面板 (⌥+P)",
        "menu_lock_window": "定格 / 解锁专注视窗",
        "menu_hide_pill": "隐藏桌面悬浮微标",
        "menu_show_pill": "显示桌面悬浮微标",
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
        "power_on": "On",
        "power_off": "Off",
        "mode_stripes": "Stripes",
        "mode_window": "Focus",
        "shuffle": "Shuffle",
        "save_pal": "Save",
        "del_pal": "Del",
        "reset_pal": "Reset",
        "save_placeholder": "Palette name",
        "save_ok": "Save",
        "save_cancel": "Cancel",
        "default_pal_name": "My Palette",
        "picker_title": "Swatch #{}",
        "picker_done": "Done",
        "opacity": "Opacity",
        "stripe_height": "Stripe Size",
        "stripe_divider": "Divider",
        "divider_labels": ["Off", "Hair", "Thin", "Med", "Thick", "Bold"],
        "stripe_offset": "V-Align",
        "stripe_scroll_sync": "Scroll Sync",
        "vision_need_perm": "Enable python3 in Screen Recording",
        "vision_grant_btn": "Authorize",
        "window_height": "Slot Height",
        "window_frosted": "Frosted Blur",
        "window_clear": "Clear Slot",
        "window_lock": "Lock Slot",
        "window_unlock": "Locked",
        "step_up": "Up",
        "step_down": "Down",
        "dark_mode": "Dark Screen",
        "width_pct": "Width",
        "width_full_tag": "Full",
        "reset_full": "Full Screen",
        "pos_x": "H-Position",
        "top_margin": "Top Margin",
        "bottom_margin": "Bottom Margin",
        "hide_panel": "Hide Panel",
        "footer_tip": "⌥+T Toggle · Mini Pill",
        "menu_show_panel": "Open Control Panel (⌥+P)",
        "menu_lock_window": "Lock / Unlock Focus Window",
        "menu_hide_pill": "Hide Floating Pill",
        "menu_show_pill": "Show Floating Pill",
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
    p = BUILTIN_PALETTES["calm"]
    return {
        "lang": "zh",
        "enabled": True,
        "mode": "stripes",          # "stripes" | "window"
        "paletteKey": "calm",
        "colors": list(p["colors"]),
        "enabledFlags": list(p["defaultEnabled"]),
        "customPalettes": [],
        "intensity": 40,            # 彩色透卡浓度 5 ~ 100 (%)，默认 40%
        "windowIntensity": 40,      # 专注视窗浓度 5 ~ 100 (%)，默认 40%
        "darkMode": False,
        "widthPct": 100,            # 20 ~ 100，默认 100% 即全屏
        "posXPct": 50,              # 0 ~ 100，0 贴最左，100 贴最右
        "topMarginPct": 5,          # 0 ~ 25 (%)
        "bottomMarginPct": 5,       # 0 ~ 25 (%)
        "stripeHeightPct": 12,      # 4 ~ 68 (%)，最大 68% 保证任何屏幕显 1~2 块
        "stripeDivider": 1,         # 0=无, 1=极细, 2=细, 3=中, 4=粗, 5=加粗
        "stripeOffsetPct": 0,       # 0 ~ 100 (%)
        "stripeScrollSync": True,
        "windowHeightPct": 16,      # 6 ~ 45 (%)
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
    cfg["intensity"] = max(5, min(100, int(cfg.get("intensity", 40))))
    cfg["windowIntensity"] = max(5, min(100, int(cfg.get("windowIntensity", 40))))
    cfg["widthPct"] = max(20, min(100, int(cfg.get("widthPct", 100))))
    cfg["posXPct"] = max(0, min(100, int(cfg.get("posXPct", 50))))
    cfg["topMarginPct"] = max(0, min(25, int(cfg.get("topMarginPct", 5))))
    cfg["bottomMarginPct"] = max(0, min(25, int(cfg.get("bottomMarginPct", 5))))
    cfg["stripeHeightPct"] = max(4, min(68, int(cfg.get("stripeHeightPct", 12))))
    cfg["stripeDivider"] = max(0, min(5, int(cfg.get("stripeDivider", 1))))
    cfg["stripeOffsetPct"] = max(0, min(100, int(cfg.get("stripeOffsetPct", 0))))
    cfg["windowHeightPct"] = max(6, min(45, int(cfg.get("windowHeightPct", 16))))

    if not isinstance(cfg.get("colors"), list) or len(cfg["colors"]) != 5:
        cfg["colors"] = list(BUILTIN_PALETTES["calm"]["colors"])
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


def hex_to_rgba(hex_str, alpha=1.0):
    s = (hex_str or "#2563eb").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    try:
        r = int(s[0:2], 16) / 255.0
        g = int(s[2:4], 16) / 255.0
        b = int(s[4:6], 16) / 255.0
    except Exception:
        r, g, b = 0.145, 0.388, 0.922
    return (r, g, b, alpha)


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
    cfg["paletteKey"] = "calm"
    pal = BUILTIN_PALETTES["calm"]
    cfg["colors"] = list(pal["colors"])
    cfg["enabledFlags"] = list(pal["defaultEnabled"])


def find_custom_palette(cfg, pal_id):
    for it in cfg.get("customPalettes", []):
        if it.get("id") == pal_id:
            return it
    return None
