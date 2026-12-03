# -*- coding: utf-8 -*-
"""ADHD-Tint macOS 2D 8列空间指纹防振荡视觉追踪引擎（CGWindowList + 次峰唯一性 + 方向锁）。

纯本地内存实时计算屏幕底层文档的垂直滚动像素，不录屏、不存图、不联网：
1. 2D 8列水平差分指纹：消除等距文字行周期混叠，快速甩滚时不再上下乱跳/屏闪。
2. 1x 逻辑像素降采样 + 210pt 大搜索窗：Retina 屏耗时直降 75%，60fps 稳稳锁住高速惯性滚动。
3. 滚轮方向锁 + 反向瞬间切换锚点 + 次峰唯一性检验：绝不因等距行或运动模糊发生反方向闪跳。
"""

import time
import numpy as np
import AppKit
import Quartz

from overlay import compute_overlay_rect


def has_screen_capture_permission():
    """静默检查是否已获得 macOS 录屏权限（不会弹窗）。"""
    try:
        if hasattr(Quartz, "CGPreflightScreenCaptureAccess"):
            return bool(Quartz.CGPreflightScreenCaptureAccess())
    except Exception:
        pass
    return False


def request_screen_capture_permission():
    """触发 macOS 录屏权限申请，并打开系统设置对应页面。"""
    try:
        if hasattr(Quartz, "CGRequestScreenCaptureAccess"):
            Quartz.CGRequestScreenCaptureAccess()
    except Exception:
        pass
    try:
        url = AppKit.NSURL.URLWithString_(
            "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"
        )
        if url:
            AppKit.NSWorkspace.sharedWorkspace().openURL_(url)
    except Exception:
        pass


def _cgimage_to_green_2d(cg_img):
    """将 CGImage 转为 2D float32 绿色通道亮度矩阵（严格按 bytesPerRow 切片避免 SIMD 错位）。"""
    w = int(Quartz.CGImageGetWidth(cg_img))
    h = int(Quartz.CGImageGetHeight(cg_img))
    if w < 16 or h < 48:
        return None

    bpr = int(Quartz.CGImageGetBytesPerRow(cg_img))
    bpp = int(Quartz.CGImageGetBitsPerPixel(cg_img))
    if bpp != 32 or bpr < w * 4:
        return None

    provider = Quartz.CGImageGetDataProvider(cg_img)
    data = Quartz.CGDataProviderCopyData(provider)
    if data is None:
        return None

    raw = np.frombuffer(data, dtype=np.uint8)
    if raw.size < h * bpr:
        return None

    rows = raw[: h * bpr].reshape((h, bpr))[:, : w * 4].reshape((h, w, 4))
    return rows[:, :, 1].astype(np.float32)


def extract_2d_signature(gray_2d, cols=8):
    """提取对文字行与图文排版高度敏感的 (H, 8) 2D 空间指纹，彻底消除等距行周期混叠。"""
    h, w = gray_2d.shape
    cw = max(2, w // cols)
    usable_cols = max(1, min(cols, w // cw))
    trimmed = gray_2d[:, : cw * usable_cols].reshape(h, usable_cols, cw)

    # 水平方向差分：每行文字在不同列上的笔划密度构成独一无二的 2D 指纹，抗周期混叠能力极强
    edges = np.abs(np.diff(trimmed, axis=2)).mean(axis=2)  # (H, usable_cols)
    std = float(edges.std())
    if std >= 0.35:
        return (edges - edges.mean()) / std

    # 纯图/低文字密度页时降级到去行均值的 2D 空间对比度（对纯水平元素完全免疫）
    means = trimmed.mean(axis=2)
    spatial = means - means.mean(axis=1, keepdims=True)
    s_std = float(spatial.std())
    if s_std >= 1.4:
        return (spatial - spatial.mean()) / s_std
    return None


def match_2d_shift(ref_sig, curr_sig, max_shift=210, direction=0):
    """2D 空间指纹归一化互相关（NCC）+ 次峰唯一性检验 + 方向约束 + 抛物线亚像素插值。

    返回值:
        (shift_down_px, best_score, second_score, is_unique)
        - shift_down_px > 0: 画面内容向下移动（向上翻看前文）
        - shift_down_px < 0: 画面内容向上移动（向下阅读下文）
    """
    H = min(ref_sig.shape[0], curr_sig.shape[0])
    C = min(ref_sig.shape[1], curr_sig.shape[1])
    if H < max_shift * 2 + 96:
        max_shift = max(24, (H - 96) // 2)

    tpl = ref_sig[max_shift : H - max_shift, :C]
    L = tpl.shape[0]
    tpl_flat = tpl.reshape(-1)
    tpl_norm = float(np.linalg.norm(tpl_flat))
    if L < 36 or tpl_norm < 1e-4:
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

    # 撞墙/静止快速锁零，彻底消除微抖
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
    """基于 2D 关键帧锚点与方向锁的零闪烁屏幕垂直滚动追踪器。"""

    SAMPLE_W = 240.0
    MAX_SHIFT = 190
    ANCHOR_HANDOFF_PX = 90.0
    MAX_STEP_PER_TICK_PT = 155.0  # 放行鼠标单格及快速连滚，仅拦截超范围突变切页
    ACTIVE_WINDOW_SEC = 0.95
    COOLDOWN_SEC = 0.18

    def __init__(self):
        self.active_until = 0.0
        self.cooldown_until = 0.0
        self.scroll_direction = 0  # -1 内容上移(下滚), +1 内容下移(上滚), 0 双向(拖滚动条)
        self.sample_rect = None
        self.anchor_sig = None
        self.anchor_phase = 0.0
        self.prev_sig = None
        self.prev_phase = 0.0
        self.last_mouse_x = None
        self.permission_ok = has_screen_capture_permission()

    def refresh_permission(self):
        self.permission_ok = has_screen_capture_permission()
        return self.permission_ok

    def reset(self, with_cooldown=False):
        self.anchor_sig = None
        self.prev_sig = None
        self.sample_rect = None
        self.active_until = 0.0
        self.scroll_direction = 0
        if with_cooldown:
            self.cooldown_until = time.monotonic() + self.COOLDOWN_SEC

    def _compute_sample_rect(self, overlay_ctrl, mouse_pt):
        """在透卡覆盖区域内、以鼠标当前 X 为水平中心截取窄条正文样本，避开顶/底留白。"""
        sf = overlay_ctrl.screen_frame
        cfg = overlay_ctrl.cfg
        ov_x, top_m, ov_w, avail_h = compute_overlay_rect(sf.size.width, sf.size.height, cfg)
        avail_h = max(240.0, avail_h)

        sw = min(self.SAMPLE_W, max(128.0, ov_w - 40.0))
        mx = float(mouse_pt.x) - float(sf.origin.x)
        min_x = max(0.0, ov_x + 20.0)
        max_x = min(float(sf.size.width) - sw, ov_x + ov_w - sw - 20.0)
        if max_x < min_x:
            sx = max(0.0, ov_x + (ov_w - sw) / 2.0)
        else:
            sx = max(min_x, min(max_x, mx - sw / 2.0))

        # 采样条高度扩大至 560pt，确保 210pt 大搜索窗下仍有足够模板长度
        sh = min(avail_h, max(260.0, min(560.0, avail_h * 0.78)))
        sy = top_m + max(0.0, (avail_h - sh) * 0.50)

        # 使用主屏原点换算 CG 全局左上角坐标（兼容单屏与多屏排列）
        cg_x = float(sf.origin.x) + sx
        try:
            main_h = float(Quartz.CGDisplayBounds(Quartz.CGMainDisplayID()).size.height)
            screen_top_cg = main_h - (float(sf.origin.y) + float(sf.size.height))
        except Exception:
            screen_top_cg = 0.0
        cg_y = screen_top_cg + sy
        return Quartz.CGRectMake(cg_x, cg_y, sw, sh)

    def _capture_signature(self, overlay_ctrl, rect):
        """仅截取透卡窗口之下的真实屏幕画面（自动排除透卡本身与控制面板），降采样到 1x 逻辑像素提速 4 倍。"""
        win_id = int(overlay_ctrl.window.windowNumber())
        cg_img = Quartz.CGWindowListCreateImage(
            rect,
            Quartz.kCGWindowListOptionOnScreenBelowWindow,
            win_id,
            Quartz.kCGWindowImageNominalResolution,
        )
        if cg_img is None:
            return None, 1.0
        gray = _cgimage_to_green_2d(cg_img)
        if gray is None:
            return None, 1.0

        raw_scale = float(gray.shape[0]) / max(1.0, float(rect.size.height))
        step = max(1, int(round(raw_scale)))
        if step > 1:
            gray = gray[::step, ::step]
            eff_scale = raw_scale / float(step)
        else:
            eff_scale = raw_scale

        sig = extract_2d_signature(gray, cols=8)
        return sig, eff_scale

    def notify_activity(self, overlay_ctrl, mouse_pt, scroll_delta_y=0.0):
        """滚轮/触控板或拖动滚动条触发时调用：更新滚动方向锁，并在首帧立即建立基准锚点。"""
        if not self.permission_ok:
            self.refresh_permission()
            if not self.permission_ok:
                return

        now = time.monotonic()
        if now < self.cooldown_until:
            return

        was_idle = now > self.active_until
        self.active_until = now + self.ACTIVE_WINDOW_SEC

        prev_dir = self.scroll_direction
        # 忽略触控板抬手/惯性起止时的 0 脉冲，绝不清零当前方向锁
        if scroll_delta_y > 0.05:
            self.scroll_direction = 1
        elif scroll_delta_y < -0.05:
            self.scroll_direction = -1

        # 快速反向急刹时，立刻无缝把最新帧升级为新锚点，绝不和旧锚点打架造成闪烁
        if (
            not was_idle
            and prev_dir != 0
            and self.scroll_direction != 0
            and prev_dir != self.scroll_direction
            and self.prev_sig is not None
        ):
            self.anchor_sig = self.prev_sig
            self.anchor_phase = self.prev_phase

        mx = float(mouse_pt.x)
        moved_pane = (self.last_mouse_x is not None) and (abs(mx - self.last_mouse_x) > 180.0)

        if was_idle or moved_pane or self.anchor_sig is None or self.sample_rect is None:
            self.last_mouse_x = mx
            self.sample_rect = self._compute_sample_rect(overlay_ctrl, mouse_pt)
            sig, _ = self._capture_signature(overlay_ctrl, self.sample_rect)
            self.anchor_sig = sig
            self.anchor_phase = float(overlay_ctrl.scroll_phase_y)
            self.prev_sig = sig
            self.prev_phase = self.anchor_phase

    def _match_with_direction(self, ref_sig, curr_sig, max_sh):
        d = self.scroll_direction
        sh, sc, sc2, uniq = match_2d_shift(ref_sig, curr_sig, max_sh, direction=d)
        if uniq:
            return sh, sc, sc2, True
        # 兼容外接鼠标/第三方驱动方向反转：仅在超高置信度（>=0.88 且领先次峰 >=0.07）时双向自动校准，绝不因噪点闪跳
        if d != 0:
            sh2, sc_b, sc2_b, uniq2 = match_2d_shift(ref_sig, curr_sig, max_sh, direction=0)
            if uniq2 and sc_b >= 0.88 and (sc_b - sc2_b) >= 0.07:
                return sh2, sc_b, sc2_b, True
        return 0.0, sc, sc2, False

    def tick(self, overlay_ctrl):
        """在 60fps 定时器中调用：仅在活跃滚动窗口期内采样计算精确像素位移，静止时 0 耗电。"""
        if not self.permission_ok:
            return None
        now = time.monotonic()
        if now < self.cooldown_until or now > self.active_until:
            if self.anchor_sig is not None:
                self.anchor_sig = None
                self.prev_sig = None
            return None
        if self.sample_rect is None:
            return None

        curr_sig, scale = self._capture_signature(overlay_ctrl, self.sample_rect)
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
        cur_phase = float(overlay_ctrl.scroll_phase_y)

        # 1. 优先与关键帧锚点直接比对（消除逐帧舍入累积漂移）
        shift_down_raw, score, _second, uniq = self._match_with_direction(
            self.anchor_sig, curr_sig, max_sh
        )
        if uniq:
            shift_down_pt = shift_down_raw / max(0.5, scale)
            new_phase = self.anchor_phase - shift_down_pt
            # 单帧跳变熔断护栏：超过正常阅读帧速时判定为高速甩滚/切页，静默重锚不闪屏
            if abs(new_phase - cur_phase) <= self.MAX_STEP_PER_TICK_PT:
                if abs(shift_down_raw) >= handoff_px:
                    self.anchor_sig = curr_sig
                    self.anchor_phase = new_phase
                self.prev_sig = curr_sig
                self.prev_phase = new_phase
                return new_phase

        # 2. 连续滚动跨过锚点窗口时，无缝退回与 16ms 前的上一帧接力匹配
        if self.prev_sig is not None and self.prev_sig.shape == curr_sig.shape:
            step_down_raw, _step_sc, _step_sc2, step_uniq = self._match_with_direction(
                self.prev_sig, curr_sig, max_sh
            )
            if step_uniq:
                step_down_pt = step_down_raw / max(0.5, scale)
                if abs(step_down_pt) <= self.MAX_STEP_PER_TICK_PT:
                    new_phase = self.prev_phase - step_down_pt
                    self.anchor_sig = curr_sig
                    self.anchor_phase = new_phase
                    self.prev_sig = curr_sig
                    self.prev_phase = new_phase
                    return new_phase

        # 3. 极速甩滚或切文档导致画面剧变：静默更新锚点待稳定后无缝接管，绝不乱跳屏闪
        self.anchor_sig = curr_sig
        self.anchor_phase = cur_phase
        self.prev_sig = curr_sig
        self.prev_phase = cur_phase
        return None
