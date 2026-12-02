# -*- coding: utf-8 -*-
"""使用 PySide6 矢量绘制并生成标准多分辨率白底三色条 Windows AppIcon.ico（16~256px）。"""

import os
import struct
import sys

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen


def render_png_bytes(size):
    S = int(size)
    img = QImage(S, S, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)

    painter = QPainter(img)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    pad = S * 0.08
    rect_s = S - pad * 2
    radius = rect_s * 0.225

    painter.setBrush(QColor(255, 255, 255, 255))
    painter.setPen(QPen(QColor(24, 28, 40, 26), max(1.0, S * 0.012)))
    painter.drawRoundedRect(
        int(round(pad)), int(round(pad)), int(round(rect_s)), int(round(rect_s)), radius, radius
    )

    # 左对齐三道饱满复古印刷圆角横条（陶土橙 / 芥末黄 / 鼠尾草绿）
    bars = [
        (0.125, 0.205, 0.560, QColor(217, 107, 56)),   # #D96B38
        (0.125, 0.423, 0.750, QColor(229, 175, 55)),   # #E5AF37
        (0.125, 0.640, 0.520, QColor(126, 154, 122)),  # #7E9A7A
    ]
    bar_h = max(2.0, rect_s * 0.155)
    bar_r = bar_h / 2.0
    painter.setPen(Qt.PenStyle.NoPen)
    for fx, fy, fw, col in bars:
        painter.setBrush(col)
        painter.drawRoundedRect(
            pad + rect_s * fx,
            pad + rect_s * fy,
            rect_s * fw,
            bar_h,
            bar_r,
            bar_r,
        )
    painter.end()

    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def generate_ico(out_ico):
    sizes = [16, 24, 32, 48, 64, 128, 256]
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
