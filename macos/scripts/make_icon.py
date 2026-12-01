# -*- coding: utf-8 -*-
"""使用 macOS 原生 Quartz/AppKit 直接生成标准多分辨率 AppIcon.icns。"""

import os
import struct
import sys
import AppKit
import Quartz
from Foundation import NSData


def render_icon_png_bytes(size):
    S = int(size)
    cs = Quartz.CGColorSpaceCreateDeviceRGB()
    ctx = Quartz.CGBitmapContextCreate(
        None, S, S, 8, S * 4, cs, Quartz.kCGImageAlphaPremultipliedLast
    )
    ns_ctx = AppKit.NSGraphicsContext.graphicsContextWithCGContext_flipped_(ctx, False)
    AppKit.NSGraphicsContext.saveGraphicsState()
    AppKit.NSGraphicsContext.setCurrentContext_(ns_ctx)

    # macOS 规范圆角底板（留约 10% 呼吸边距）
    pad = S * 0.098
    rect_s = S - pad * 2
    radius = rect_s * 0.225

    badge = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
        AppKit.NSMakeRect(pad, pad, rect_s, rect_s), radius, radius
    )
    AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(0.094, 0.094, 0.106, 1.0).setFill()
    badge.fill()

    if S >= 64:
        AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(1.0, 1.0, 1.0, 0.12).setStroke()
        badge.setLineWidth_(max(1.0, S * 0.006))
        badge.stroke()

    # 三道标志性柔和透卡横条（薄荷绿 / 晴空蓝 / 暖柠黄）
    bars = [
        (0.24, 0.635, 0.52, (0.43, 0.91, 0.72)),
        (0.19, 0.450, 0.62, (0.49, 0.83, 0.99)),
        (0.28, 0.265, 0.44, (0.99, 0.88, 0.28)),
    ]
    bar_h = rect_s * 0.105
    bar_r = bar_h / 2.0
    for fx, fy, fw, (r, g, b) in bars:
        bx = pad + rect_s * fx
        by = pad + rect_s * fy
        bw = rect_s * fw
        AppKit.NSColor.colorWithCalibratedRed_green_blue_alpha_(r, g, b, 1.0).setFill()
        p = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            AppKit.NSMakeRect(bx, by, bw, bar_h), bar_r, bar_r
        )
        p.fill()

    AppKit.NSGraphicsContext.restoreGraphicsState()
    cg_img = Quartz.CGBitmapContextCreateImage(ctx)

    data = Foundation_mutable_data()
    dest = Quartz.CGImageDestinationCreateWithData(data, "public.png", 1, None)
    Quartz.CGImageDestinationAddImage(dest, cg_img, None)
    if not Quartz.CGImageDestinationFinalize(dest):
        raise RuntimeError(f"Failed to encode PNG for size {S}")
    return bytes(data)


def Foundation_mutable_data():
    import Foundation
    return Foundation.NSMutableData.data()


def generate_icns(out_icns):
    # 标准 Apple ICNS PNG 块映射（覆盖 16px ~ 1024px @2x 全分辨率）
    entries = [
        (b"icp4", 16),
        (b"icp5", 32),
        (b"icp6", 64),
        (b"ic07", 128),
        (b"ic08", 256),
        (b"ic09", 512),
        (b"ic10", 1024),
    ]
    chunks = []
    for ostype, sz in entries:
        png = render_icon_png_bytes(sz)
        chunks.append(ostype + struct.pack(">I", 8 + len(png)) + png)

    body = b"".join(chunks)
    icns_bytes = b"icns" + struct.pack(">I", 8 + len(body)) + body

    os.makedirs(os.path.dirname(os.path.abspath(out_icns)), exist_ok=True)
    with open(out_icns, "wb") as f:
        f.write(icns_bytes)
    print(f"Generated ICNS: {out_icns} ({len(icns_bytes) / 1024:.1f} KB)")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "AppIcon.icns"
    generate_icns(out)
