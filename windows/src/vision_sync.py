# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 本地画面垂直位移 1:1 视觉追踪引擎（mss + NumPy 1D 亚像素 NCC）。

配合 Win32 WDA_EXCLUDEFROMCAPTURE 自动排除透卡层与控制面板，无需手动录屏授权，
仅在检测到滚动后的短暂窗口期内于本地内存实时计算，静止时 0 截屏、0 耗电。
"""

import time
import numpy as np

try:
    import mss
except ImportError:
    mss = None


def extract_vertical_signature(gray_2d):
    """提取对黑白文字行与图片都高度敏感的 1D 垂直特征信号。"""
    row_edge = np.abs(np.diff(gray_2d, axis=1)).mean(axis=1)
    row_mean = gray_2d.mean(axis=1)

    edge_std = float(row_edge.std())
    mean_std = float(row_mean.std())
    if edge_std < 0.6 and mean_std < 1.2:
        return None

    e_norm = (row_edge - row_edge.mean()) / (edge_std if edge_std > 1e-4 else 1.0)
    m_norm = (row_mean - row_mean.mean()) / (mean_std if mean_std > 1e-4 else 1.0)
    return e_norm + 0.35 * m_norm


def match_vertical_shift(ref_sig, curr_sig, max_shift=96):
    """使用归一化互相关（NCC）+ 抛物线亚像素插值计算垂直位移。

    返回值: (shift_down_px, ncc_score)
    - shift_down_px > 0: 画面向下移动（向上翻看前文）
    - shift_down_px < 0: 画面向上移动（向下阅读下文）
    """
    H = min(len(ref_sig), len(curr_sig))
    if H < max_shift * 2 + 40:
        max_shift = max(16, (H - 40) // 2)

    tpl = ref_sig[max_shift : H - max_shift]
    L = len(tpl)
    tpl_norm = float(np.linalg.norm(tpl))
    if L < 24 or tpl_norm < 1e-4:
        return 0.0, 0.0

    n_win = 2 * max_shift + 1
    idx = np.arange(n_win)[:, None] + np.arange(L)[None, :]
    windows = curr_sig[idx]

    dots = windows @ tpl
    norms = np.linalg.norm(windows, axis=1) * tpl_norm + 1e-6
    ncc = dots / norms

    best_i = int(np.argmax(ncc))
    best_score = float(ncc[best_i])

    # 撞墙/静止快速归零防抖
    zero_score = float(ncc[max_shift])
    if abs(best_i - max_shift) <= 1 and zero_score >= 0.996 and best_score - zero_score < 0.002:
        return 0.0, zero_score

    sub = 0.0
    if 0 < best_i < n_win - 1:
        y0, y1, y2 = float(ncc[best_i - 1]), float(ncc[best_i]), float(ncc[best_i + 1])
        denom = y0 - 2.0 * y1 + y2
        if abs(denom) > 1e-6:
            sub = max(-0.5, min(0.5, 0.5 * (y0 - y2) / denom))

    shift_down = float(best_i + sub - max_shift)
    return shift_down, best_score


class VisualScrollTracker:
    """基于关键帧锚点（Anchor-Based）的零漂移屏幕垂直滚动追踪器（自动适配高分屏 DPI）。"""

    SAMPLE_W = 240.0
    MAX_SHIFT = 96
    ANCHOR_HANDOFF_PX = 52.0
    MIN_NCC_SCORE = 0.72
    ACTIVE_WINDOW_SEC = 1.25
    IDLE_POLL_INTERVAL = 0.18  # 待机时约 5.5Hz 极轻探测；一旦动了立刻升频至 60fps

    def __init__(self):
        self.active_until = 0.0
        self.last_sample_time = 0.0
        self.sample_region = None  # {"left": int, "top": int, "width": int, "height": int} 物理像素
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

    def reset(self):
        self.anchor_sig = None
        self.prev_sig = None
        self.sample_region = None
        self.active_until = 0.0

    def _compute_sample_region(self, overlay_ctrl, mouse_x_logical):
        """在透卡覆盖区域内、以当前鼠标 X 为中心计算 mss 物理像素采样区域。"""
        rect = overlay_ctrl.screen_rect()  # QRect (逻辑坐标)
        dpr = max(1.0, float(overlay_ctrl.screen_dpr()))
        cfg = overlay_ctrl.cfg

        top_m = max(0.0, float(cfg.get("topMargin", 48)))
        avail_h = max(200.0, rect.height() - top_m)

        if cfg.get("scope", "center") == "full":
            ov_x, ov_w = 0.0, float(rect.width())
        else:
            ov_w = min(float(rect.width()), max(320.0, float(cfg.get("width", 1000))))
            ov_x = (float(rect.width()) - ov_w) / 2.0 + float(cfg.get("offsetX", 0))

        sw = min(self.SAMPLE_W, max(120.0, ov_w - 40.0))
        mx_rel = float(mouse_x_logical) - float(rect.x())
        min_x = max(0.0, ov_x + 20.0)
        max_x = min(float(rect.width()) - sw, ov_x + ov_w - sw - 20.0)
        if max_x < min_x:
            sx = max(0.0, ov_x + (ov_w - sw) / 2.0)
        else:
            sx = max(min_x, min(max_x, mx_rel - sw / 2.0))

        sh = max(260.0, min(420.0, avail_h * 0.56))
        sy = top_m + (avail_h - sh) * 0.50

        # 转换为物理像素给 mss 截屏
        phys_left = int(round((rect.x() + sx) * dpr))
        phys_top = int(round((rect.y() + sy) * dpr))
        phys_w = max(64, int(round(sw * dpr)))
        phys_h = max(160, int(round(sh * dpr)))

        self.sample_dpr = dpr
        return {"left": phys_left, "top": phys_top, "width": phys_w, "height": phys_h}

    def _capture_signature(self, region):
        if self._sct is None or region is None:
            return None
        try:
            shot = self._sct.grab(region)
            # mss 返回 BGRA 原始字节
            arr = np.frombuffer(shot.raw, dtype=np.uint8).reshape((shot.height, shot.width, 4))
            gray = arr[:, :, 1].astype(np.float32)
            # 若高分屏物理高度过大，按步长下采样到接近 1x，保持 ~0.4ms 极致速度
            step = max(1, int(round(self.sample_dpr)))
            if step > 1:
                gray = gray[::step, ::step]
                effective_scale = self.sample_dpr / float(step)
            else:
                effective_scale = self.sample_dpr
            sig = extract_vertical_signature(gray)
            return sig, effective_scale
        except Exception:
            return None

    def tick(self, overlay_ctrl, mouse_x_logical):
        """零鼠标钩子自适应视觉追踪：待机 5.5Hz 轻量探测，检测到滚动瞬间自动升频至 60fps。"""
        if self._sct is None:
            return None
        now = time.monotonic()
        is_active = now <= self.active_until
        if not is_active and (now - self.last_sample_time) < self.IDLE_POLL_INTERVAL:
            return None
        self.last_sample_time = now

        mx = float(mouse_x_logical)
        moved_pane = (self.last_mouse_x is not None) and (abs(mx - self.last_mouse_x) > 180.0)
        if self.sample_region is None or (not is_active and moved_pane):
            self.last_mouse_x = mx
            self.sample_region = self._compute_sample_region(overlay_ctrl, mx)
            res = self._capture_signature(self.sample_region)
            if res is not None:
                sig, _ = res
                self.anchor_sig = sig
                self.anchor_phase = float(overlay_ctrl.scroll_phase_y)
                self.prev_sig = sig
                self.prev_phase = self.anchor_phase
            return None

        res = self._capture_signature(self.sample_region)
        if res is None:
            return None
        curr_sig, scale = res
        if curr_sig is None:
            return None

        if self.anchor_sig is None or len(self.anchor_sig) != len(curr_sig):
            self.anchor_sig = curr_sig
            self.anchor_phase = float(overlay_ctrl.scroll_phase_y)
            self.prev_sig = curr_sig
            self.prev_phase = self.anchor_phase
            return None

        max_sh = int(round(self.MAX_SHIFT * max(1.0, scale)))
        handoff_px = self.ANCHOR_HANDOFF_PX * max(1.0, scale)

        shift_down_raw, score = match_vertical_shift(self.anchor_sig, curr_sig, max_sh)
        if score >= self.MIN_NCC_SCORE:
            shift_down_logical = shift_down_raw / max(0.5, scale)
            if abs(shift_down_logical) >= 0.6:
                self.active_until = now + self.ACTIVE_WINDOW_SEC
            new_phase = self.anchor_phase - shift_down_logical
            if abs(shift_down_raw) >= handoff_px:
                self.anchor_sig = curr_sig
                self.anchor_phase = new_phase
            self.prev_sig = curr_sig
            self.prev_phase = new_phase
            return new_phase

        if self.prev_sig is not None and len(self.prev_sig) == len(curr_sig):
            step_down_raw, step_score = match_vertical_shift(self.prev_sig, curr_sig, max_sh)
            if step_score >= self.MIN_NCC_SCORE:
                self.active_until = now + self.ACTIVE_WINDOW_SEC
                step_down_logical = step_down_raw / max(0.5, scale)
                new_phase = self.prev_phase - step_down_logical
                self.anchor_sig = curr_sig
                self.anchor_phase = new_phase
                self.prev_sig = curr_sig
                self.prev_phase = new_phase
                return new_phase

        self.anchor_sig = curr_sig
        self.anchor_phase = float(overlay_ctrl.scroll_phase_y)
        self.prev_sig = curr_sig
        self.prev_phase = self.anchor_phase
        return None
