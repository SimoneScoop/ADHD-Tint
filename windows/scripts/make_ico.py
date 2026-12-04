# -*- coding: utf-8 -*-
"""使用 PySide6 矢量绘制并生成标准多分辨率白底三色条 Windows AppIcon.ico（16~256px）。

几何比例与 windows/src/app.py 中的 _render_icon_pixmap 保持 100% 像素级一致：
- 饱满占满任务栏标准尺寸（边距 3.5%，与系统其它任务栏图标等大）
- 三道圆角横条上下严格对称居中（上下留白均为 21.5%，间距完全相等，橘色绝不偏上）
"""

import os
import struct
import sys

from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen


def render_png_bytes(size):
    S = int(size)
    img = QImage(S, S, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(0)

    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    s = float(S)
    m = max(0.8, s * 0.035)
    box_s = s - 2.0 * m
    r = box_s * 0.22
    box = QRectF(m, m, box_s, box_s)

    p.setBrush(QColor("#FFFFFF"))
    p.setPen(QPen(QColor("#C2BCB3"), max(1.0, s * 0.035)))
    p.drawRoundedRect(box, r, r)

    # 三道横条严格垂直居中对称：上留白 0.215，下留白 0.215，间距 0.0675
    bars = [
        (0.16, 0.2150, 0.50, "#D96B38"),  # 陶土橙
        (0.16, 0.4275, 0.68, "#E5AF37"),  # 芥末黄（几何中心精确位于 0.500）
        (0.16, 0.6400, 0.47, "#7E9A7A"),  # 鼠尾草绿
    ]
    bh = max(2.0, box_s * 0.145)
    br = bh / 2.0
    p.setPen(Qt.PenStyle.NoPen)
    for fx, fy, fw, col in bars:
        p.setBrush(QColor(col))
        p.drawRoundedRect(
            QRectF(m + box_s * fx, m + box_s * fy, box_s * fw, bh),
            br,
            br,
        )
    p.end()

    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def generate_ico(out_ico):
    sizes = [16, 20, 24, 32, 36, 40, 48, 64, 128, 256]
    pngs = [(sz, render_png_bytes(sz)) for sz in sizes]

    header = struct.pack("<HHH", 0, 1, len(pngs))
    offset = 6 + 16 * len(pngs)
    entries = []
    payloads = []
    for sz, data in pngs:
        b_sz = 0 if sz >= 256 else sz
        entries.append(struct.pack("<BBBBHHII", b_sz, b_sz, 0, 0, 1, 32, len(data), offset))
        payloads.append(data)
        offset += len(data)

    os.makedirs(os.path.dirname(os.path.abspath(out_ico)), exist_ok=True)
    with open(out_ico, "wb") as f:
        f.write(header + b"".join(entries) + b"".join(payloads))
    print(f"Generated ICO: {out_ico} ({os.path.getsize(out_ico) / 1024:.1f} KB)")


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    _app = QGuiApplication(sys.argv)
    out = sys.argv[1] if len(sys.argv) > 1 else "AppIcon.ico"
    generate_ico(out)
