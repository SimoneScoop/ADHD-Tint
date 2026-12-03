# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 2D 8列空间指纹防振荡视觉追踪引擎（Raw Input 异步唤醒 + 自动避让面板 + 详细日志）。

核心防抖与防屏闪机制：
1. 彻底摆脱 WDA_EXCLUDEFROMCAPTURE + GDI BitBlt 冲突（0 屏闪），改用 2D 8列水平差分指纹天然免疫水平彩色透卡。
2. 仅由异步只读 Raw Input（鼠标滚轮/拖拽滚动条）唤醒 0.72s 追踪窗口，绝不自我续期，松手 0 截屏、0 振荡。
3. 自动检测并水平避开悬浮控制面板矩形，避免启动初期采样框截到静止面板导致不跟滚轮。
4. 引入次峰唯一性检验 + 滚轮方向锁 + 反向瞬间切换锚点，全程输出节流诊断日志。
"""

import time
import numpy as np

from debug_log import log
from overlay import compute_overlay_rect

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
    if std >= 0.35:
        return (edges - edges.mean()) / std

    # 极低文字密度（纯图页）时降级到去行均值的 2D 空间对比度，对水平透卡色条与白色分割线 100% 免疫
    means = trimmed.mean(axis=2)
    spatial = means - means.mean(axis=1, keepdims=True)
    m_std = float(spatial.std())
    if m_std >= 1.4:
        return (spatial - spatial.mean()) / m_std
    return None


def match_2d_shift(ref_sig, curr_sig, max_shift=200, direction=0):
    """2D 空间指纹归一化互相关（NCC）+ 次峰唯一性检验 + 抛物线亚像素插值。

    返回:
        (shift_down_px, best_score, second_score, is_unique)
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
        return 0.0, 0.0, 0.0, False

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
    if 0 <= zero_k < len(ncc) and abs(best_k - zero_k) <= 1 and float(ncc[zero_k]) >= 0.990:
        return 0.0, float(ncc[zero_k]), 0.0, True

    # 次峰唯一性校验（放行真实带抗锯齿文字滚动，同时 100% 拦截跨文档/周期误锁）
    mask = np.abs(np.arange(len(ncc)) - best_k) > 14
    second_score = float(ncc[mask].max()) if np.any(mask) else 0.0
    gap = best_score - second_score
    is_unique = (best_score >= 0.86) or (best_score >= 0.74 and gap >= 0.055)

    sub = 0.0
    if 0 < best_k < len(ncc) - 1:
        y0, y1, y2 = float(ncc[best_k - 1]), float(ncc[best_k]), float(ncc[best_k + 1])
        denom = y0 - 2.0 * y1 + y2
        if abs(denom) > 1e-6:
            sub = max(-0.5, min(0.5, 0.5 * (y0 - y2) / denom))

    shift_down = float(lo + best_k + sub - max_shift)
    return shift_down, best_score, second_score, is_unique


class VisualScrollTracker:
    """Raw Input 事件驱动的 2D 锚点追踪器（平时 0 采样、滚动瞬间 60fps、松手自动休眠）。"""

    SAMPLE_W = 240.0
    MAX_SHIFT = 190
    ANCHOR_HANDOFF_PX = 90.0
    MAX_STEP_PER_TICK_PX = 165.0  # 放行鼠标单格及快速连滚，仅拦截超范围突变切页
    ACTIVE_WINDOW_SEC = 0.95
    COOLDOWN_SEC = 0.18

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
        self._diag_logged_in_burst = 0
        self._sct = mss.mss() if mss is not None else None
        log(f"VisualScrollTracker init: mss_available={self._sct is not None}")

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
        self._diag_logged_in_burst = 0
        if with_cooldown:
            self.cooldown_until = time.monotonic() + self.COOLDOWN_SEC

    def _compute_sample_region(self, overlay_ctrl, mouse_x_logical, panel_rect=None):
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

        ov_x, top_m, ov_w, avail_h = compute_overlay_rect(rect.width(), rect.height(), cfg)
        avail_h = max(240.0, avail_h)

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

        # 若控制面板可见且与采样框有重叠，自动水平避开控制面板（防止截到静态面板导致不跟滚轮）
        if panel_rect is not None:
            px0 = float(panel_rect.x() - rect.x())
            px1 = px0 + float(panel_rect.width())
            py0 = float(panel_rect.y() - rect.y())
            py1 = py0 + float(panel_rect.height())
            y_overlap = not (sy + sh <= py0 or sy >= py1)
            x_overlap = not (sx + sw <= px0 - 12.0 or sx >= px1 + 12.0)
            if y_overlap and x_overlap:
                left_cand = px0 - 16.0 - sw
                right_cand = px1 + 16.0
                if left_cand >= min_x:
                    sx = left_cand
                elif right_cand <= max_x:
                    sx = right_cand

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
            t0 = time.monotonic()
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
            ms = (time.monotonic() - t0) * 1000.0
            return sig, effective_scale, ms
        except Exception as e:
            log(f"capture_signature error: {e}", level="WARN")
            return None

    def notify_scroll(self, overlay_ctrl, mouse_x_logical, wheel_delta=0, panel_rect=None):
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
            self._diag_logged_in_burst = 0
            self.sample_region = self._compute_sample_region(overlay_ctrl, mx, panel_rect=panel_rect)
            res = self._capture_signature(self.sample_region)
            if res is not None:
                sig, scale, ms = res
                self.anchor_sig = sig
                self.anchor_phase = float(overlay_ctrl.scroll_phase_y)
                self.prev_sig = sig
                self.prev_phase = self.anchor_phase
                log(
                    f"scroll_burst_start: wheel={wheel_delta} dir={self.scroll_direction} "
                    f"mx={mx:.0f} region={self.sample_region} sig_ok={sig is not None} "
                    f"scale={scale:.2f} grab={ms:.1f}ms"
                )

    def _match_with_direction(self, ref_sig, curr_sig, max_sh):
        d = self.scroll_direction
        sh, sc, sc2, uniq = match_2d_shift(ref_sig, curr_sig, max_sh, direction=d)
        if uniq:
            return sh, sc, sc2, True
        # 兼容极少数鼠标反转驱动：仅在超高置信度（>=0.88 且领先次峰 >=0.07）时双向校准
        if d != 0:
            sh2, sc_b, sc2_b, uniq2 = match_2d_shift(ref_sig, curr_sig, max_sh, direction=0)
            if uniq2 and sc_b >= 0.88 and (sc_b - sc2_b) >= 0.07:
                return sh2, sc_b, sc2_b, True
        return 0.0, sc, sc2, False

    def tick(self, overlay_ctrl):
        """仅在 Raw Input 唤醒的 0.85s 窗口期内执行 60fps 追踪；松手后完全休眠，绝不自激振荡。"""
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
        curr_sig, scale, ms = res
        if curr_sig is None:
            return None

        cur_phase = float(overlay_ctrl.scroll_phase_y)
        if self.anchor_sig is None or self.anchor_sig.shape != curr_sig.shape:
            self.anchor_sig = curr_sig
            self.anchor_phase = cur_phase
            self.prev_sig = curr_sig
            self.prev_phase = cur_phase
            return None

        max_sh = int(round(self.MAX_SHIFT * max(1.0, scale)))
        handoff_px = self.ANCHOR_HANDOFF_PX * max(1.0, scale)

        # 1. 优先对关键帧锚点匹配（消除逐帧累积误差）
        shift_raw, score, second, uniq = self._match_with_direction(self.anchor_sig, curr_sig, max_sh)
        if uniq:
            shift_logical = shift_raw / max(0.5, scale)
            new_phase = self.anchor_phase - shift_logical
            if abs(new_phase - cur_phase) <= self.MAX_STEP_PER_TICK_PX:
                if abs(shift_raw) >= handoff_px:
                    self.anchor_sig = curr_sig
                    self.anchor_phase = new_phase
                self.prev_sig = curr_sig
                self.prev_phase = new_phase
                if abs(shift_logical) >= 0.8 and self._diag_logged_in_burst < 4:
                    self._diag_logged_in_burst += 1
                    log(
                        f"scroll_lock[anchor]: shift={shift_logical:.1f}px score={score:.3f} "
                        f"2nd={second:.3f} phase={new_phase:.1f} grab={ms:.1f}ms"
                    )
                return new_phase

        # 2. 连续滚动跨过锚点时，退回与 16ms 前的上一帧接力匹配
        if self.prev_sig is not None and self.prev_sig.shape == curr_sig.shape:
            step_raw, step_sc, step_sc2, step_uniq = self._match_with_direction(
                self.prev_sig, curr_sig, max_sh
            )
            if step_uniq:
                step_logical = step_raw / max(0.5, scale)
                if abs(step_logical) <= self.MAX_STEP_PER_TICK_PX:
                    new_phase = self.prev_phase - step_logical
                    self.anchor_sig = curr_sig
                    self.anchor_phase = new_phase
                    self.prev_sig = curr_sig
                    self.prev_phase = new_phase
                    if abs(step_logical) >= 0.8 and self._diag_logged_in_burst < 4:
                        self._diag_logged_in_burst += 1
                        log(
                            f"scroll_lock[step]: shift={step_logical:.1f}px score={step_sc:.3f} "
                            f"2nd={step_sc2:.3f} phase={new_phase:.1f} grab={ms:.1f}ms"
                        )
                    return new_phase

        # 3. 画面剧变/极速翻页/切文档：静默重置锚点继续无缝承接，绝不乱跳屏闪
        if self._diag_logged_in_burst < 3:
            self._diag_logged_in_burst += 1
            log(
                f"scroll_miss: score={score:.3f} 2nd={second:.3f} dir={self.scroll_direction} "
                f"grab={ms:.1f}ms -> re-anchor"
            )
        self.anchor_sig = curr_sig
        self.anchor_phase = cur_phase
        self.prev_sig = curr_sig
        self.prev_phase = cur_phase
        return None
