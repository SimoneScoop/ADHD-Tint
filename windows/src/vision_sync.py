# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 2D 8列空间指纹防振荡视觉追踪引擎（Raw Input 异步唤醒 + 方向锁）。

核心防抖与防屏闪机制：
1. 仅由异步只读 Raw Input（鼠标滚轮/拖拽滚动条）唤醒 0.72s 追踪窗口，绝不靠视觉输出自我续期；
   手离开鼠标后立刻完全休眠（0 截屏、0 CPU、数学上彻底杜绝自激振荡与屏闪）。
2. 使用 2D 8列水平边缘指纹 (H, 8) 替代 1D 投影，彻底消灭中文/英文等距段落的周期性行混叠。
3. 引入次峰唯一性校验（Uniqueness Test）+ 滚轮方向约束锁，快慢滚轮均不反向乱跳。
4. 切换模式或开关透卡时自动设置 260ms 冷却期，避开 Windows DWM 窗口淡出动画干扰。
"""

import time
import numpy as np

try:
    import mss
except ImportError:
    mss = None


def extract_2d_signature(gray_2d, cols=8):
    """提取对黑白文字极其敏感且天然免疫水平彩色透卡的 (H, 8) 2D 空间指纹。"""
    h, w = gray_2d.shape
    cw = max(2, w // cols)
    usable_cols = max(1, min(cols, w // cw))
    trimmed = gray_2d[:, : cw * usable_cols].reshape(h, usable_cols, cw)
    # 水平方向差分：均匀彩色透卡横条在水平差分下恒为 0，仅文字与排版轮廓形成唯一 2D 指纹
    edges = np.abs(np.diff(trimmed, axis=2)).mean(axis=2)  # (H, usable_cols)
    std = float(edges.std())
    if std >= 0.40:
        return (edges - edges.mean()) / std

    # 极低文字密度（纯图页）时降级到 8 列亮度均值
    means = trimmed.mean(axis=2)
    m_std = float(means.std())
    if m_std >= 1.8:
        return (means - means.mean()) / m_std
    return None


def match_2d_shift(ref_sig, curr_sig, max_shift=200, direction=0):
    """2D 空间指纹归一化互相关（NCC）+ 次峰唯一性检验 + 抛物线亚像素插值。

    参数:
        direction:
            -1: 滚轮向下（页面内容向上移，优先搜索 shift_down in [-max_shift, +4]）
            +1: 滚轮向上（页面内容向下移，优先搜索 shift_down in [-4, +max_shift]）
             0: 双向搜索
    返回:
        (shift_down_px, best_score, is_unique)
    """
    H = min(ref_sig.shape[0], curr_sig.shape[0])
    C = min(ref_sig.shape[1], curr_sig.shape[1])
    if H < max_shift * 2 + 100:
        max_shift = max(24, (H - 100) // 2)

    tpl = ref_sig[max_shift : H - max_shift, :C]
    L = tpl.shape[0]
    tpl_flat = tpl.reshape(-1)
    tpl_norm = float(np.linalg.norm(tpl_flat))
    if L < 40 or tpl_norm < 1e-4:
        return 0.0, 0.0, False

    if direction < 0:
        lo, hi = 0, min(2 * max_shift, max_shift + 4)
    elif direction > 0:
        lo, hi = max(0, max_shift - 4), 2 * max_shift
    else:
        lo, hi = 0, 2 * max_shift

    starts = np.arange(lo, hi + 1)
    idx = starts[:, None] + np.arange(L)[None, :]
    windows = curr_sig[:, :C][idx].reshape(len(starts), L * C)

    dots = windows @ tpl_flat
    norms = np.linalg.norm(windows, axis=1) * tpl_norm + 1e-6
    ncc = dots / norms

    best_k = int(np.argmax(ncc))
    best_score = float(ncc[best_k])

    # 撞墙/静止快速归零
    zero_k = max_shift - lo
    if 0 <= zero_k < len(ncc) and abs(best_k - zero_k) <= 1 and float(ncc[zero_k]) >= 0.992:
        return 0.0, float(ncc[zero_k]), True

    # 次峰唯一性校验（排除最高峰 ±14px 邻域，消灭等距行周期混叠）
    mask = np.abs(np.arange(len(ncc)) - best_k) > 14
    second_score = float(ncc[mask].max()) if np.any(mask) else 0.0
    is_unique = (best_score >= 0.92) or (best_score >= 0.78 and (best_score - second_score) >= 0.08)

    sub = 0.0
    if 0 < best_k < len(ncc) - 1:
        y0, y1, y2 = float(ncc[best_k - 1]), float(ncc[best_k]), float(ncc[best_k + 1])
        denom = y0 - 2.0 * y1 + y2
        if abs(denom) > 1e-6:
            sub = max(-0.5, min(0.5, 0.5 * (y0 - y2) / denom))

    shift_down = float(lo + best_k + sub - max_shift)
    return shift_down, best_score, is_unique


class VisualScrollTracker:
    """Raw Input 事件驱动的 2D 锚点追踪器（平时 0 采样、滚动瞬间 60fps、松手自动停表）。"""

    SAMPLE_W = 240.0
    MAX_SHIFT = 210
    ANCHOR_HANDOFF_PX = 95.0
    ACTIVE_WINDOW_SEC = 0.72
    COOLDOWN_SEC = 0.26

    def __init__(self):
        self.active_until = 0.0
        self.cooldown_until = 0.0
        self.scroll_direction = 0  # -1 向下滚, +1 向上滚, 0 双向(拖拽滚动条)
        self.sample_region = None
        self.sample_dpr = 1.0
        self.anchor_sig = None
        self.anchor_phase = 0.0
        self.prev_sig = None
        self.prev_phase = 0.0
        self.last_mouse_x = None
        self._sct = mss.mss() if mss is not None else None

    def close(self):
        if self._sct is not None:
            try:
                self._sct.close()
            except Exception:
                pass
            self._sct = None

    def reset(self, with_cooldown=False):
        self.anchor_sig = None
        self.prev_sig = None
        self.sample_region = None
        self.active_until = 0.0
        self.scroll_direction = 0
        if with_cooldown:
            self.cooldown_until = time.monotonic() + self.COOLDOWN_SEC

    def _compute_sample_region(self, overlay_ctrl, mouse_x_logical):
        rect = overlay_ctrl.screen_rect()
        cfg = overlay_ctrl.cfg

        if self._sct is not None and len(self._sct.monitors) > 1:
            mon = self._sct.monitors[1]
            mon_left, mon_top = int(mon["left"]), int(mon["top"])
            mon_w, mon_h = int(mon["width"]), int(mon["height"])
            dpr_x = float(mon_w) / max(1.0, float(rect.width()))
            dpr_y = float(mon_h) / max(1.0, float(rect.height()))
        else:
            dpr_x = dpr_y = max(1.0, float(overlay_ctrl.screen_dpr()))
            mon_left = int(round(rect.x() * dpr_x))
            mon_top = int(round(rect.y() * dpr_y))
            mon_w = int(round(rect.width() * dpr_x))
            mon_h = int(round(rect.height() * dpr_y))

        top_m = max(0.0, float(cfg.get("topMargin", 48)))
        bot_m = max(0.0, float(cfg.get("bottomMargin", 48)))
        avail_h = max(240.0, float(rect.height()) - top_m - bot_m)

        if cfg.get("scope", "center") == "full":
            ov_x, ov_w = 0.0, float(rect.width())
        else:
            ov_w = min(float(rect.width()), max(320.0, float(cfg.get("width", 1000))))
            ov_x = (float(rect.width()) - ov_w) / 2.0 + float(cfg.get("offsetX", 0))

        sw = min(self.SAMPLE_W, max(128.0, ov_w - 40.0))
        mx_rel = float(mouse_x_logical) - float(rect.x())
        min_x = max(0.0, ov_x + 20.0)
        max_x = min(float(rect.width()) - sw, ov_x + ov_w - sw - 20.0)
        if max_x < min_x:
            sx = max(0.0, ov_x + (ov_w - sw) / 2.0)
        else:
            sx = max(min_x, min(max_x, mx_rel - sw / 2.0))

        sh = min(avail_h, max(240.0, min(580.0, avail_h * 0.78)))
        sy = top_m + max(0.0, (avail_h - sh) * 0.50)

        phys_left = max(mon_left, min(mon_left + mon_w - 64, mon_left + int(round(sx * dpr_x))))
        phys_top = max(mon_top, min(mon_top + mon_h - 160, mon_top + int(round(sy * dpr_y))))
        phys_w = max(64, min(mon_left + mon_w - phys_left, int(round(sw * dpr_x))))
        phys_h = max(160, min(mon_top + mon_h - phys_top, int(round(sh * dpr_y))))

        self.sample_dpr = dpr_y
        return {"left": phys_left, "top": phys_top, "width": phys_w, "height": phys_h}

    def _capture_signature(self, region):
        if self._sct is None or region is None:
            return None
        try:
            shot = self._sct.grab(region)
            arr = np.frombuffer(shot.raw, dtype=np.uint8).reshape((shot.height, shot.width, 4))
            gray = arr[:, :, 1].astype(np.float32)
            step = max(1, int(round(self.sample_dpr)))
            if step > 1:
                gray = gray[::step, ::step]
                effective_scale = self.sample_dpr / float(step)
            else:
                effective_scale = self.sample_dpr
            sig = extract_2d_signature(gray, cols=8)
            return sig, effective_scale
        except Exception:
            return None

    def notify_scroll(self, overlay_ctrl, mouse_x_logical, wheel_delta=0):
        """由异步 Raw Input 滚轮/拖动事件调用：0ms 立即建立锚点并续期 0.72s 追踪窗口。"""
        if self._sct is None:
            return
        now = time.monotonic()
        if now < self.cooldown_until:
            return

        was_idle = now > self.active_until
        self.active_until = now + self.ACTIVE_WINDOW_SEC

        prev_dir = self.scroll_direction
        if wheel_delta > 0:
            self.scroll_direction = 1
        elif wheel_delta < 0:
            self.scroll_direction = -1
        else:
            self.scroll_direction = 0

        # 快速反向滚轮时，立即将锚点无缝切换到最新帧，避免旧锚点与新方向冲突
        if (
            not was_idle
            and prev_dir != 0
            and self.scroll_direction != 0
            and prev_dir != self.scroll_direction
            and self.prev_sig is not None
        ):
            self.anchor_sig = self.prev_sig
            self.anchor_phase = self.prev_phase

        mx = float(mouse_x_logical)
        moved_pane = (self.last_mouse_x is not None) and (abs(mx - self.last_mouse_x) > 180.0)

        if was_idle or moved_pane or self.anchor_sig is None or self.sample_region is None:
            self.last_mouse_x = mx
            self.sample_region = self._compute_sample_region(overlay_ctrl, mx)
            res = self._capture_signature(self.sample_region)
            if res is not None:
                sig, _ = res
                self.anchor_sig = sig
                self.anchor_phase = float(overlay_ctrl.scroll_phase_y)
                self.prev_sig = sig
                self.prev_phase = self.anchor_phase

    def _match_with_direction(self, ref_sig, curr_sig, max_sh):
        """优先按滚轮方向匹配；若用户开启了反向自然滚动导致同向失配，仅在高置信度唯一峰下双向兜底。"""
        d = self.scroll_direction
        sh, sc, uniq = match_2d_shift(ref_sig, curr_sig, max_sh, direction=d)
        if uniq:
            return sh, sc, True
        if d != 0:
            sh2, sc2, uniq2 = match_2d_shift(ref_sig, curr_sig, max_sh, direction=0)
            if uniq2 and sc2 >= 0.88:
                return sh2, sc2, True
        return 0.0, sc, False

    def tick(self, overlay_ctrl):
        """仅在 Raw Input 唤醒的 0.72s 窗口期内执行 60fps 追踪；松手后完全休眠，绝不自激振荡。"""
        if self._sct is None:
            return None
        now = time.monotonic()
        if now < self.cooldown_until or now > self.active_until:
            if self.anchor_sig is not None:
                self.anchor_sig = None
                self.prev_sig = None
            return None
        if self.sample_region is None:
            return None

        res = self._capture_signature(self.sample_region)
        if res is None:
            return None
        curr_sig, scale = res
        if curr_sig is None:
            return None

        if self.anchor_sig is None or self.anchor_sig.shape != curr_sig.shape:
            self.anchor_sig = curr_sig
            self.anchor_phase = float(overlay_ctrl.scroll_phase_y)
            self.prev_sig = curr_sig
            self.prev_phase = self.anchor_phase
            return None

        max_sh = int(round(self.MAX_SHIFT * max(1.0, scale)))
        handoff_px = self.ANCHOR_HANDOFF_PX * max(1.0, scale)

        # 1. 优先对关键帧锚点匹配（消除逐帧累积误差）
        shift_raw, score, uniq = self._match_with_direction(self.anchor_sig, curr_sig, max_sh)
        if uniq:
            shift_logical = shift_raw / max(0.5, scale)
            new_phase = self.anchor_phase - shift_logical
            if abs(shift_raw) >= handoff_px:
                self.anchor_sig = curr_sig
                self.anchor_phase = new_phase
            self.prev_sig = curr_sig
            self.prev_phase = new_phase
            return new_phase

        # 2. 快速连续甩滚跨过锚点时，退回与 16ms 前的上一帧接力匹配
        if self.prev_sig is not None and self.prev_sig.shape == curr_sig.shape:
            step_raw, step_sc, step_uniq = self._match_with_direction(self.prev_sig, curr_sig, max_sh)
            if step_uniq:
                step_logical = step_raw / max(0.5, scale)
                new_phase = self.prev_phase - step_logical
                self.anchor_sig = curr_sig
                self.anchor_phase = new_phase
                self.prev_sig = curr_sig
                self.prev_phase = new_phase
                return new_phase

        # 3. 画面剧变/极速翻页/纯重复歧义：静默重置锚点继续无缝承接，绝不乱跳
        self.anchor_sig = curr_sig
        self.anchor_phase = float(overlay_ctrl.scroll_phase_y)
        self.prev_sig = curr_sig
        self.prev_phase = self.anchor_phase
        return None
