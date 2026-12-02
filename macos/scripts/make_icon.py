# -*- coding: utf-8 -*-
"""使用 macOS 原生 Quartz/AppKit 直接生成标准多分辨率白底三色条 AppIcon.icns。"""

import os
import struct
import sys
import AppKit
import Foundation
import Quartz


def render_icon_png_bytes(size):
    S = int(size)
    cs = Quartz.CGColorSpaceCreateDeviceRGB()
    ctx = Quartz.CGBitmapContextCreate(
        None, S, S, 8, S * 4, cs, Quartz.kCGImageAlphaPremultipliedLast
    )
    ns_ctx = AppKit.NSGraphicsContext.graphicsContextWithCGContext_flipped_(ctx, False)
    AppKit.NSGraphicsContext.saveGraphicsState()
    AppKit.NSGraphicsContext.setCurrentContext_(ns_ctx)

    # macOS 规范圆角纯白底板（留约 9.8% 呼吸边距）
    pad = S * 0.098
    rect_s = S - pad * 2
    radius = rect_s * 0.225

    badge = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
        AppKit.NSMakeRect(pad, pad, rect_s, rect_s), radius, radius
    )
    AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(1.0, 1.0, 1.0, 1.0).setFill()
    badge.fill()

    # 极克制的浅灰微描边，确保浅色桌面/窗口下依然清晰有边界
    AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(0.09, 0.11, 0.16, 0.09).setStroke()
    badge.setLineWidth_(max(1.0, S * 0.008))
    badge.stroke()

    # 精准复刻：左对齐三道饱满复古印刷圆角横条（陶土橙 / 芥末黄 / 鼠尾草绿）
    bars = [
        (0.125, 0.640, 0.560, (0.851, 0.420, 0.220)),  # 陶土橙 #D96B38
        (0.125, 0.422, 0.750, (0.898, 0.686, 0.216)),  # 芥末黄 #E5AF37
        (0.125, 0.205, 0.520, (0.494, 0.604, 0.478)),  # 鼠尾草绿 #7E9A7A
    ]
    bar_h = rect_s * 0.155
    bar_r = bar_h / 2.0
    for fx, fy, fw, (r, g, b) in bars:
        bx = pad + rect_s * fx
        by = pad + rect_s * fy
        bw = rect_s * fw
        AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, b, 1.0).setFill()
        p = AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            AppKit.NSMakeRect(bx, by, bw, bar_h), bar_r, bar_r
        )
        p.fill()

    AppKit.NSGraphicsContext.restoreGraphicsState()
    cg_img = Quartz.CGBitmapContextCreateImage(ctx)

    data = Foundation.NSMutableData.data()
    dest = Quartz.CGImageDestinationCreateWithData(data, "public.png", 1, None)
    Quartz.CGImageDestinationAddImage(dest, cg_img, None)
    if not Quartz.CGImageDestinationFinalize(dest):
        raise RuntimeError(f"Failed to encode PNG for size {S}")
    return bytes(data)


def generate_icns(out_icns):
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
