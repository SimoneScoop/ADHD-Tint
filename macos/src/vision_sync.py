# -*- coding: utf-8 -*-
"""ADHD-Tint 本地画面垂直位移视觉追踪引擎（CGWindowList + numpy 1D 亚像素 NCC）。

纯本地内存实时计算屏幕底层文档的垂直滚动像素，不录屏、不存图、不联网。
"""

import time
import numpy as np
import AppKit
import Quartz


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
    """将 CGImage 转为 2D uint8 亮度近似矩阵（直接取 BGRA 绿色通道，处理行对齐填充）。"""
    w = int(Quartz.CGImageGetWidth(cg_img))
    h = int(Quartz.CGImageGetHeight(cg_img))
    if w < 16 or h < 40:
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

    # 严格按 bytesPerRow 切片避免 SIMD 内存对齐错位
    rows = raw[: h * bpr].reshape((h, bpr))[:, : w * 4].reshape((h, w, 4))
    # 通道 1（G）在 BGRA / RGBA 下均为绿色亮度主通道
    return rows[:, :, 1].astype(np.float32)


def extract_vertical_signature(gray_2d):
    """提取对黑白文字行与图片都高度敏感的 1D 垂直特征信号。"""
    # 水平差分均值：每一行文字都会形成尖锐峰值，行间距形成谷底，信噪比极高
    row_edge = np.abs(np.diff(gray_2d, axis=1)).mean(axis=1)
    row_mean = gray_2d.mean(axis=1)

    edge_std = float(row_edge.std())
    mean_std = float(row_mean.std())
    # 若画面近乎纯色空白页，没有可供匹配的纹理
    if edge_std < 0.6 and mean_std < 1.2:
        return None

    e_norm = (row_edge - row_edge.mean()) / (edge_std if edge_std > 1e-4 else 1.0)
    m_norm = (row_mean - row_mean.mean()) / (mean_std if mean_std > 1e-4 else 1.0)
    return e_norm + 0.35 * m_norm


def match_vertical_shift(ref_sig, curr_sig, max_shift=96):
    """使用归一化互相关（NCC）+ 抛物线亚像素插值计算垂直位移。

    返回值:
        (shift_down_px, ncc_score)
        - shift_down_px > 0: 画面内容向下移动（向上翻看前文）
        - shift_down_px < 0: 画面内容向上移动（向下阅读下文）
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

    # 静止/撞墙快速锁定：若零位移处相关性已极高，直接归零防抖
    zero_score = float(ncc[max_shift])
    if abs(best_i - max_shift) <= 1 and zero_score >= 0.996 and best_score - zero_score < 0.002:
        return 0.0, zero_score

    # 抛物线亚像素峰值插值
    sub = 0.0
    if 0 < best_i < n_win - 1:
        y0, y1, y2 = float(ncc[best_i - 1]), float(ncc[best_i]), float(ncc[best_i + 1])
        denom = y0 - 2.0 * y1 + y2
        if abs(denom) > 1e-6:
            sub = max(-0.5, min(0.5, 0.5 * (y0 - y2) / denom))

    shift_down = float(best_i + sub - max_shift)
    return shift_down, best_score


class VisualScrollTracker:
    """基于关键帧锚点（Anchor-Based）的零漂移屏幕垂直滚动追踪器。"""

    SAMPLE_W = 240.0
    MAX_SHIFT = 96
    ANCHOR_HANDOFF_PX = 52.0
    MIN_NCC_SCORE = 0.72
    ACTIVE_WINDOW_SEC = 1.25

    def __init__(self):
        self.active_until = 0.0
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

    def reset(self):
        self.anchor_sig = None
        self.prev_sig = None
        self.sample_rect = None
        self.active_until = 0.0

    def _compute_sample_rect(self, overlay_ctrl, mouse_pt):
        """在透卡覆盖区域内、以鼠标当前 X 为水平中心截取窄条正文样本，避开顶/底导航栏。"""
        sf = overlay_ctrl.screen_frame
        cfg = overlay_ctrl.cfg
        top_m = max(0.0, float(cfg.get("topMargin", 56)))
        avail_h = max(200.0, sf.size.height - top_m)

        if cfg.get("scope", "center") == "full":
            ov_x, ov_w = 0.0, sf.size.width
        else:
            ov_w = min(sf.size.width, max(320.0, float(cfg.get("width", 1000))))
            ov_x = (sf.size.width - ov_w) / 2.0 + float(cfg.get("offsetX", 0))

        # 水平方向跟随当前滚动窗口（支持左右分屏阅读），限制在透卡覆盖区域内
        sw = min(self.SAMPLE_W, max(120.0, ov_w - 40.0))
        mx = mouse_pt.x - sf.origin.x
        min_x = max(0.0, ov_x + 20.0)
        max_x = min(sf.size.width - sw, ov_x + ov_w - sw - 20.0)
        if max_x < min_x:
            sx = max(0.0, ov_x + (ov_w - sw) / 2.0)
        else:
            sx = max(min_x, min(max_x, mx - sw / 2.0))

        # 垂直方向取正文中间 55% 区域（避开网页顶栏与底栏），高度 300~420pt
        sh = max(260.0, min(420.0, avail_h * 0.56))
        sy = top_m + (avail_h - sh) * 0.50

        # CGWindowListCreateImage 使用全局主屏左上角坐标系
        # 主屏 origin 通常为 (0,0)；多屏场景下用主屏高度换算
        cg_x = sf.origin.x + sx
        cg_y = sy
        return Quartz.CGRectMake(cg_x, cg_y, sw, sh)

    def _capture_signature(self, overlay_ctrl, rect):
        """仅截取透卡窗口之下的真实屏幕画面（自动排除透卡本身与控制面板）。

        返回 (signature_1d, pixel_per_point_scale) 以兼容 1x 与 2x Retina 返回分辨率。
        """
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
        scale = float(gray.shape[0]) / max(1.0, float(rect.size.height))
        sig = extract_vertical_signature(gray)
        return sig, scale

    def notify_activity(self, overlay_ctrl, mouse_pt):
        """滚轮或拖动滚动条触发时调用：唤醒/续期 60fps 视觉追踪，并在首帧立即建立基准锚点。"""
        if not self.permission_ok:
            self.refresh_permission()
            if not self.permission_ok:
                return

        now = time.monotonic()
        was_idle = now > self.active_until
        self.active_until = now + self.ACTIVE_WINDOW_SEC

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

    def tick(self, overlay_ctrl):
        """在 60fps 定时器中调用：仅在活跃滚动窗口期内采样计算精确像素位移，静止时 0 耗电。"""
        if not self.permission_ok:
            return None
        now = time.monotonic()
        if now > self.active_until:
            if self.anchor_sig is not None:
                self.anchor_sig = None
                self.prev_sig = None
            return None
        if self.sample_rect is None:
            return None

        curr_sig, scale = self._capture_signature(overlay_ctrl, self.sample_rect)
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

        # 优先与关键帧锚点直接比对（彻底消除逐帧舍入累积漂移）
        shift_down_raw, score = match_vertical_shift(self.anchor_sig, curr_sig, max_sh)

        if score >= self.MIN_NCC_SCORE:
            shift_down_pt = shift_down_raw / max(0.5, scale)
            new_phase = self.anchor_phase - shift_down_pt
            # 位移超过半个搜索窗口时，无缝切换为新关键帧锚点，支持无限长文连续滚
            if abs(shift_down_raw) >= handoff_px:
                self.anchor_sig = curr_sig
                self.anchor_phase = new_phase
            self.prev_sig = curr_sig
            self.prev_phase = new_phase
            return new_phase

        # 高速甩滚跨过锚点窗口时，回退与 16ms 前的上一帧接力匹配
        if self.prev_sig is not None and len(self.prev_sig) == len(curr_sig):
            step_down_raw, step_score = match_vertical_shift(self.prev_sig, curr_sig, max_sh)
            if step_score >= self.MIN_NCC_SCORE:
                step_down_pt = step_down_raw / max(0.5, scale)
                new_phase = self.prev_phase - step_down_pt
                self.anchor_sig = curr_sig
                self.anchor_phase = new_phase
                self.prev_sig = curr_sig
                self.prev_phase = new_phase
                return new_phase

        # 画面剧变（切窗口 / 切标签 / 跳章节）：静默重置锚点，绝不乱跳
        self.anchor_sig = curr_sig
        self.anchor_phase = float(overlay_ctrl.scroll_phase_y)
        self.prev_sig = curr_sig
        self.prev_phase = self.anchor_phase
        return None
