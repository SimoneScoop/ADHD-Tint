# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 悬浮控制面板（极简暖白卡片风格 + 全自绘抗锯齿矢量控件，零生硬纯黑）。"""

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from config import (
    BUILTIN_PALETTES,
    I18N,
    PALETTE_ORDER,
    QUICK_SWATCHES,
    add_custom_palette,
    delete_custom_palette,
    find_custom_palette,
    get_active_colors,
    hex_to_rgb255,
    hue_to_hex,
    shuffle_active_colors,
)
from win32_api import exclude_window_from_capture

# 极简暖白 + 鼠尾草灰绿（#5E8372）设计体系：彻底摒弃死黑与原生硬边框
PANEL_QSS = """
QWidget#PanelRoot {
    background-color: #F6F5F1;
    color: #2E2C29;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 12px;
}
QLabel#BrandTitle {
    font-size: 14px;
    font-weight: 700;
    color: #2E2C29;
}
QLabel#BrandSub {
    font-size: 11px;
    color: #8E887F;
}
QLabel.SectionTitle {
    font-weight: 700;
    font-size: 12px;
    color: #3A3733;
}
QLabel.SectionHint {
    font-size: 11px;
    color: #969087;
}
QLabel.FieldLabel {
    font-size: 12px;
    color: #46423D;
}
QLabel.ValueBadge {
    font-weight: 600;
    font-size: 11px;
    color: #5E5952;
    background-color: #F2F0EB;
    border-radius: 5px;
    padding: 1px 6px;
}
QLabel.FooterTip {
    font-size: 11px;
    color: #938D84;
}
QFrame#SectionCard {
    background-color: #FFFFFF;
    border: 1px solid #EAE6DF;
    border-radius: 12px;
}
QFrame#InlineCard {
    background-color: #F7F6F2;
    border: 1px solid #E5E1D9;
    border-radius: 10px;
}
QFrame#SegmentTrack {
    background-color: #EFECE6;
    border: none;
    border-radius: 9px;
}
QPushButton {
    background-color: #FFFFFF;
    border: 1px solid #E3DFD7;
    border-radius: 8px;
    padding: 5px 10px;
    color: #3E3B36;
    font-size: 12px;
}
QPushButton:hover {
    background-color: #FAF9F6;
    border-color: #CBC5BA;
}
QPushButton:pressed {
    background-color: #EFECE6;
}
QPushButton#LangBtn {
    background-color: #FFFFFF;
    border: 1px solid #E4E0D8;
    border-radius: 13px;
    padding: 3px 10px;
    color: #5C5750;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#LangBtn:hover {
    background-color: #FAF9F6;
    border-color: #C4D6CC;
    color: #3E5C4F;
}
QPushButton#SoftBtn {
    background-color: #FAF9F6;
    border: 1px solid #E6E2DA;
    border-radius: 7px;
    padding: 4px 8px;
    color: #4F4B45;
    font-size: 11px;
}
QPushButton#SoftBtn:hover {
    background-color: #F1EFEA;
    border-color: #CFC9BE;
    color: #2E2C29;
}
QPushButton#AccentBtn {
    background-color: #5E8372;
    border: 1px solid #5E8372;
    border-radius: 7px;
    padding: 4px 10px;
    color: #FFFFFF;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#AccentBtn:hover {
    background-color: #507363;
    border-color: #507363;
}
QPushButton#SegmentBtn {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 5px 10px;
    color: #777168;
    font-size: 12px;
    font-weight: 500;
}
QPushButton#SegmentBtn:hover {
    color: #3E3B36;
}
QPushButton#SegmentBtn:checked {
    background-color: #FFFFFF;
    border: 1px solid #E2DDD4;
    color: #2E2C29;
    font-weight: 600;
}
QPushButton#PrimaryHideBtn {
    background-color: #4A6B5D;
    border: 1px solid #4A6B5D;
    border-radius: 10px;
    padding: 8px 14px;
    color: #FFFFFF;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#PrimaryHideBtn:hover {
    background-color: #3F5E51;
    border-color: #3F5E51;
}
QPushButton#PrimaryHideBtn:pressed {
    background-color: #365146;
}
QComboBox#CleanCombo {
    background-color: #FAF9F6;
    border: 1px solid #E4E0D8;
    border-radius: 8px;
    padding: 4px 26px 4px 10px;
    color: #3A3733;
    font-size: 12px;
    min-height: 20px;
}
QComboBox#CleanCombo:hover {
    background-color: #FFFFFF;
    border-color: #C7D8CE;
}
QComboBox#CleanCombo:focus {
    border-color: #7CA08F;
}
QComboBox#CleanCombo::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border: none;
    background: transparent;
}
QComboBox#CleanCombo::down-arrow {
    image: none;
    border: none;
    width: 0px;
    height: 0px;
}
QComboBox#CleanCombo QAbstractItemView {
    background-color: #FFFFFF;
    border: 1px solid #E2DDD4;
    border-radius: 9px;
    padding: 4px;
    outline: 0;
    color: #3A3733;
    selection-background-color: #EEF5F1;
    selection-color: #2F4F41;
}
QComboBox#CleanCombo QAbstractItemView::item {
    min-height: 24px;
    padding: 3px 8px;
    border-radius: 5px;
}
QLineEdit {
    background-color: #FFFFFF;
    border: 1px solid #DFDAD0;
    border-radius: 7px;
    padding: 4px 8px;
    color: #2E2C29;
}
QLineEdit:focus {
    border-color: #6B9180;
}
QSlider::groove:horizontal {
    height: 4px;
    background: #E7E3DB;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: #6B9180;
    border-radius: 2px;
}
QSlider::sub-page:horizontal:disabled {
    background: #D6D1C8;
}
QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 1.8px solid #5E8372;
    width: 13px;
    height: 13px;
    margin: -5.5px 0;
    border-radius: 7px;
}
QSlider::handle:horizontal:hover {
    border-color: #466959;
    background: #F6FBF8;
}
QSlider::handle:horizontal:disabled {
    border-color: #C9C3B9;
    background: #F4F2ED;
}
"""


class BrandMiniIcon(QWidget):
    """顶部 26x26 品牌白底三色条迷你图标。"""

    def __init__(self):
        super().__init__()
        self.setFixedSize(26, 26)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setBrush(QColor("#FFFFFF"))
        p.setPen(QPen(QColor("#E3DFD7"), 1.0))
        p.drawRoundedRect(QRectF(1.0, 1.0, 24.0, 24.0), 6.5, 6.5)

        p.setPen(Qt.PenStyle.NoPen)
        bars = [
            (5.5, 6.2, 11.5, QColor("#D96B38")),
            (5.5, 11.4, 15.2, QColor("#E5AF37")),
            (5.5, 16.6, 10.6, QColor("#7E9A7A")),
        ]
        for x, y, w, col in bars:
            p.setBrush(col)
            p.drawRoundedRect(QRectF(x, y, w, 3.3), 1.65, 1.65)


class CleanComboBox(QComboBox):
    """自绘纤细圆润 ∨ 折线箭头的极简下拉框（彻底取代 Qt 难看的实心黑倒三角）。"""

    def __init__(self):
        super().__init__()
        self.setObjectName("CleanCombo")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._hovered = False

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx = self.width() - 13.0
        cy = self.height() / 2.0 + 0.5
        col = QColor("#5E8372") if self._hovered else QColor("#8D877E")
        pen = QPen(col, 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)

        path = QPainterPath()
        path.moveTo(cx - 3.8, cy - 2.0)
        path.lineTo(cx, cy + 2.0)
        path.lineTo(cx + 3.8, cy - 2.0)
        p.drawPath(path)


class SoftCheckBox(QWidget):
    """色块下方的极简圆角矢量勾选框（柔和鼠尾草绿填充 + 抗锯齿细白对勾）。"""

    toggled = Signal(bool)

    def __init__(self):
        super().__init__()
        self._checked = False
        self._hovered = False
        self.setFixedSize(20, 20)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def isChecked(self):
        return self._checked

    def setChecked(self, val):
        new_v = bool(val)
        if new_v != self._checked:
            self._checked = new_v
            self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._checked = not self._checked
            self.update()
            self.toggled.emit(self._checked)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(2.0, 2.0, 16.0, 16.0)
        if self._checked:
            p.setBrush(QColor("#5E8372") if not self._hovered else QColor("#507363"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(rect, 5.2, 5.2)

            pen = QPen(QColor("#FFFFFF"), 1.8)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            path = QPainterPath()
            path.moveTo(6.0, 10.2)
            path.lineTo(8.8, 13.0)
            path.lineTo(14.0, 7.2)
            p.drawPath(path)
        else:
            p.setBrush(QColor("#FFFFFF"))
            border = QColor("#9BB5A8") if self._hovered else QColor("#D5CFC4")
            p.setPen(QPen(border, 1.3))
            p.drawRoundedRect(rect, 5.2, 5.2)


class ToggleSwitch(QWidget):
    """极简柔和胶囊开关（取代生硬的 Windows 原生文字复选框）。"""

    toggled = Signal(bool)

    def __init__(self):
        super().__init__()
        self._checked = False
        self._hovered = False
        self.setFixedSize(36, 20)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def isChecked(self):
        return self._checked

    def setChecked(self, val):
        new_v = bool(val)
        if new_v != self._checked:
            self._checked = new_v
            self.update()

    def toggle_by_click(self):
        self._checked = not self._checked
        self.update()
        self.toggled.emit(self._checked)

    def enterEvent(self, event):
        self._hovered = True
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_by_click()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if self._checked:
            track_col = QColor("#527666") if self._hovered else QColor("#5E8372")
        else:
            track_col = QColor("#D2CCC1") if self._hovered else QColor("#DFDAD1")
        p.setBrush(track_col)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(0.5, 1.0, 35.0, 18.0), 9.0, 9.0)

        kx = 19.5 if self._checked else 2.5
        p.setBrush(QColor("#FFFFFF"))
        p.setPen(QPen(QColor(0, 0, 0, 22), 0.7))
        p.drawEllipse(QRectF(kx, 3.0, 14.0, 14.0))


class SwitchRowWidget(QWidget):
    """整行可点击的极简开关条目：左侧清晰标签 + 右侧柔和胶囊开关。"""

    toggled = Signal(bool)

    def __init__(self):
        super().__init__()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(8)
        self.label = QLabel()
        self.label.setProperty("class", "FieldLabel")
        self.switch = ToggleSwitch()
        self.switch.toggled.connect(self.toggled.emit)
        lay.addWidget(self.label, 1)
        lay.addWidget(self.switch)

    def setText(self, text):
        self.label.setText(text)

    def setChecked(self, val):
        self.switch.setChecked(val)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if not self.switch.geometry().contains(event.position().toPoint()):
                self.switch.toggle_by_click()


class StatusToggleBar(QWidget):
    """顶部柔和主开关条：开启为清透鼠尾草柔绿，暂停为温润暖雾灰，自带快捷键徽章。"""

    clicked = Signal()

    def __init__(self):
        super().__init__()
        self._active = True
        self._hovered = False
        self._text = ""
        self._badge = ""
        self.setFixedHeight(36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_state(self, active, text, badge=""):
        self._active = bool(active)
        self._text = text
        self._badge = badge or ""
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)

        if self._active:
            bg = QColor("#E4F0EA") if self._hovered else QColor("#EEF5F1")
            bd = QColor("#BBD6C7") if self._hovered else QColor("#CFE2D7")
            dot = QColor("#4C8269")
            fg = QColor("#29483B")
            kbd_bg = QColor("#FFFFFF")
            kbd_bd = QColor("#C4DCD0")
            kbd_fg = QColor("#416B58")
        else:
            bg = QColor("#EAE7E0") if self._hovered else QColor("#F1EFEA")
            bd = QColor("#D5CFC4") if self._hovered else QColor("#E2DDD4")
            dot = QColor("#ACA69C")
            fg = QColor("#5C5750")
            kbd_bg = QColor("#FAF9F6")
            kbd_bd = QColor("#DCD7CE")
            kbd_fg = QColor("#7C766D")

        p.setBrush(bg)
        p.setPen(QPen(bd, 1.0))
        p.drawRoundedRect(rect, 10.0, 10.0)

        # 状态圆点
        p.setBrush(dot)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QRectF(12.0, (self.height() - 8.0) / 2.0, 8.0, 8.0))

        # 文本
        f = QFont("Microsoft YaHei UI", 9)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(fg)
        right_pad = 68.0 if self._badge else 12.0
        text_rect = QRectF(27.0, 0.0, self.width() - 27.0 - right_pad, self.height())
        p.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self._text)

        # 右侧快捷键小键帽
        if self._badge:
            bf = QFont("Segoe UI", 8)
            bf.setWeight(QFont.Weight.DemiBold)
            p.setFont(bf)
            fm = p.fontMetrics()
            bw = max(44.0, fm.horizontalAdvance(self._badge) + 14.0)
            bh = 20.0
            bx = self.width() - bw - 9.0
            by = (self.height() - bh) / 2.0
            p.setBrush(kbd_bg)
            p.setPen(QPen(kbd_bd, 1.0))
            p.drawRoundedRect(QRectF(bx, by, bw, bh), 5.5, 5.5)
            p.setPen(kbd_fg)
            p.drawText(QRectF(bx, by, bw, bh), Qt.AlignmentFlag.AlignCenter, self._badge)


class ModeCardButton(QWidget):
    """极简可视化模式卡片（温润鼠尾草绿选中态，彻底摒弃生硬黑色边框/填充）。"""

    clicked = Signal()

    def __init__(self, kind):
        super().__init__()
        self.kind = kind  # "stripes" | "window"
        self._checked = False
        self._hovered = False
        self._label = ""
        self.setFixedHeight(64)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def setText(self, text):
        self._label = text
        self.update()

    def setChecked(self, val):
        new_v = bool(val)
        if new_v != self._checked:
            self._checked = new_v
            self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)

        if self._checked:
            p.setBrush(QColor("#F7FBF9"))
            p.setPen(QPen(QColor("#5E8372"), 1.6))
        else:
            p.setBrush(QColor("#F9F8F5") if self._hovered else QColor("#F5F3EE"))
            p.setPen(QPen(QColor("#D8D3C9") if self._hovered else QColor("#EAE6DF"), 1.0))
        p.drawRoundedRect(rect, 10.0, 10.0)

        # 选中态右上角精致小绿点
        if self._checked:
            p.setBrush(QColor("#5E8372"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QRectF(self.width() - 13.0, 8.0, 5.5, 5.5))

        # 居中迷你模式示意图 (46 x 24)
        pw, ph = 46.0, 24.0
        px = (self.width() - pw) / 2.0
        py = 9.0
        clip_path = QPainterPath()
        clip_path.addRoundedRect(QRectF(px, py, pw, ph), 5.5, 5.5)

        p.save()
        p.setClipPath(clip_path)
        p.setPen(Qt.PenStyle.NoPen)
        if self.kind == "stripes":
            p.setBrush(QColor("#9AC5F4"))
            p.drawRect(QRectF(px, py, pw, ph / 3.0))
            p.setBrush(QColor("#F6DF92"))
            p.drawRect(QRectF(px, py + ph / 3.0, pw, ph / 3.0))
            p.setBrush(QColor("#98DBB3"))
            p.drawRect(QRectF(px, py + 2.0 * ph / 3.0, pw, ph / 3.0 + 1.0))
        else:
            p.setBrush(QColor("#C8C4BC"))
            p.drawRect(QRectF(px, py, pw, 7.5))
            p.setBrush(QColor("#FFFFFF"))
            p.drawRect(QRectF(px, py + 7.5, pw, 9.0))
            p.setBrush(QColor("#C8C4BC"))
            p.drawRect(QRectF(px, py + 16.5, pw, 8.0))
        p.restore()

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 22), 0.9))
        p.drawRoundedRect(QRectF(px, py, pw, ph), 5.5, 5.5)

        # 模式文字
        f = QFont("Microsoft YaHei UI", 9)
        f.setWeight(QFont.Weight.DemiBold if self._checked else QFont.Weight.Normal)
        p.setFont(f)
        p.setPen(QColor("#2E483C") if self._checked else QColor("#6E6A63"))
        p.drawText(QRectF(4.0, 38.0, self.width() - 8.0, 20.0), Qt.AlignmentFlag.AlignCenter, self._label)


class ActivePaletteStrip(QWidget):
    """当前启用配色方案的 5px 圆角实时预览色带。"""

    def __init__(self):
        super().__init__()
        self._colors = ["#2563eb", "#f59e0b", "#10b981"]
        self.setFixedHeight(5)

    def set_colors(self, colors):
        self._colors = list(colors) if colors else ["#5E8372"]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        h = float(self.height())
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.0, 0.0, w, h), h / 2.0, h / 2.0)
        p.setClipPath(path)
        p.setPen(Qt.PenStyle.NoPen)

        n = max(1, len(self._colors))
        seg_w = w / float(n)
        for i, hex_c in enumerate(self._colors):
            r, g, b = hex_to_rgb255(hex_c)
            p.setBrush(QColor(r, g, b, 215))
            p.drawRect(QRectF(i * seg_w, 0.0, seg_w + 1.0, h))


class ColorChipButton(QWidget):
    """圆角扁平色块按钮：选中态用柔和双环光晕框，彻底替代生硬黑框。"""

    clicked = Signal(int)

    def __init__(self, index):
        super().__init__()
        self.index = index
        self.hex_color = "#2563eb"
        self.is_enabled = True
        self.is_selected = False
        self._hovered = False
        self.setFixedHeight(28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, event):
        self._hovered = True
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r, g, b = hex_to_rgb255(self.hex_color)
        alpha = 235 if self.is_enabled else 72
        outer = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        inner = QRectF(3.0, 3.0, self.width() - 6.0, self.height() - 6.0)

        if self.is_selected:
            p.setBrush(QColor("#FFFFFF"))
            p.setPen(QPen(QColor("#5E8372"), 1.8))
            p.drawRoundedRect(outer, 8.5, 8.5)
            p.setBrush(QColor(r, g, b, alpha))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(inner, 6.5, 6.5)
        else:
            p.setBrush(QColor(r, g, b, alpha))
            if self.is_enabled:
                border = QColor(0, 0, 0, 48) if self._hovered else QColor(0, 0, 0, 24)
                p.setPen(QPen(border, 1.0))
            else:
                pen = QPen(QColor("#CFC9BE"), 1.0)
                pen.setStyle(Qt.PenStyle.DashLine)
                p.setPen(pen)
            p.drawRoundedRect(QRectF(2.0, 2.0, self.width() - 4.0, self.height() - 4.0), 7.5, 7.5)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.index)


class SwatchDotWidget(QWidget):
    """内联选色抽屉里的单枚护眼色豆。"""

    picked = Signal(str)

    def __init__(self, hex_color):
        super().__init__()
        self.hex_color = hex_color
        self.is_active = False
        self.setFixedSize(25, 25)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r, g, b = hex_to_rgb255(self.hex_color)
        rect = QRectF(2.5, 2.5, self.width() - 5.0, self.height() - 5.0)
        p.setBrush(QColor(r, g, b))
        if self.is_active:
            p.setPen(QPen(QColor("#FFFFFF"), 2.0))
            p.drawRoundedRect(rect, 6.5, 6.5)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor("#5E8372"), 1.6))
            p.drawRoundedRect(QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0), 7.5, 7.5)
        else:
            p.setPen(QPen(QColor(0, 0, 0, 24), 0.9))
            p.drawRoundedRect(rect, 6.5, 6.5)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.picked.emit(self.hex_color)


class RainbowHueBar(QWidget):
    """丝滑水平彩虹色相滑条：点击或拖动实时换色。"""

    huePicked = Signal(str)

    def __init__(self):
        super().__init__()
        self.thumb_pos = None
        self.setFixedHeight(20)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        h = float(self.height())
        bar_h = 11.0
        bar_y = (h - bar_h) / 2.0

        grad = QLinearGradient(0, 0, w, 0)
        stops = [
            (0.00, QColor(242, 92, 92)),
            (0.17, QColor(245, 186, 66)),
            (0.33, QColor(92, 204, 118)),
            (0.50, QColor(62, 192, 214)),
            (0.67, QColor(86, 138, 238)),
            (0.83, QColor(174, 110, 236)),
            (1.00, QColor(238, 96, 158)),
        ]
        for pos, col in stops:
            grad.setColorAt(pos, col)

        p.setBrush(grad)
        p.setPen(QPen(QColor(0, 0, 0, 24), 0.9))
        p.drawRoundedRect(QRectF(0.5, bar_y, w - 1.0, bar_h), bar_h / 2.0, bar_h / 2.0)

        if self.thumb_pos is not None:
            tx = max(7.0, min(w - 7.0, self.thumb_pos * w))
            p.setBrush(QColor("#FFFFFF"))
            p.setPen(QPen(QColor("#5E8372"), 1.6))
            p.drawEllipse(QPointF(tx, h / 2.0), 6.0, 6.0)

    def _emit_at(self, x):
        w = max(1, self.width())
        ratio = max(0.0, min(1.0, float(x) / float(w)))
        self.thumb_pos = ratio
        self.update()
        self.huePicked.emit(hue_to_hex(ratio * 0.94))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._emit_at(event.position().x())

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._emit_at(event.position().x())


class ControlPanel(QWidget):
    """永远置顶、极简暖白卡片风的悬浮控制面板。"""

    def __init__(self, cfg, on_change):
        super().__init__()
        self.cfg = cfg
        self.on_change = on_change
        self.editing_chip_idx = None
        self.save_bar_open = False
        self.hotkey_label = None
        self._syncing = False

        self.setObjectName("PanelRoot")
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowCloseButtonHint
            | Qt.WindowType.WindowTitleHint
        )
        self.setFixedWidth(404)
        self.setStyleSheet(PANEL_QSS)
        self._build_ui()
        self.sync_ui()

    def showEvent(self, event):
        super().showEvent(event)
        exclude_window_from_capture(int(self.winId()))

    def closeEvent(self, event):
        event.ignore()
        self.hide()

    def _t(self, key):
        lang = self.cfg.get("lang", "zh")
        return I18N.get(lang, I18N["zh"]).get(key, key)

    def _make_card(self):
        card = QFrame()
        card.setObjectName("SectionCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)
        return card, lay

    def _make_slider_block(self, min_v, max_v, on_val):
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(4)
        lbl = QLabel()
        lbl.setProperty("class", "FieldLabel")
        val = QLabel()
        val.setProperty("class", "ValueBadge")
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(lbl)
        top.addStretch(1)
        top.addWidget(val)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(min_v, max_v)
        slider.setCursor(Qt.CursorShape.PointingHandCursor)
        slider.valueChanged.connect(on_val)

        lay.addLayout(top)
        lay.addWidget(slider)
        return box, lbl, val, slider

    def set_hotkey_label(self, label):
        self.hotkey_label = label
        self.sync_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(9)

        # 1. 顶部品牌栏：迷你 Logo + 标题 + 轻盈中英切换
        header_row = QHBoxLayout()
        header_row.setSpacing(8)
        self.brand_icon = BrandMiniIcon()
        self.brand_title = QLabel("ADHD透卡")
        self.brand_title.setObjectName("BrandTitle")
        self.brand_sub = QLabel("ADHD-Tint")
        self.brand_sub.setObjectName("BrandSub")
        self.lang_btn = QPushButton()
        self.lang_btn.setObjectName("LangBtn")
        self.lang_btn.setFixedWidth(44)
        self.lang_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lang_btn.clicked.connect(self._on_toggle_lang)

        header_row.addWidget(self.brand_icon)
        header_row.addWidget(self.brand_title)
        header_row.addWidget(self.brand_sub)
        header_row.addStretch(1)
        header_row.addWidget(self.lang_btn)
        root.addLayout(header_row)

        # 2. 顶部主开关柔和状态条（含快捷键键帽）
        self.status_bar = StatusToggleBar()
        self.status_bar.clicked.connect(self._on_toggle_enabled)
        root.addWidget(self.status_bar)

        # 3. 卡片一：透卡模式（可视化双卡片）
        mode_card, mode_lay = self._make_card()
        self.mode_lbl = QLabel()
        self.mode_lbl.setProperty("class", "SectionTitle")
        mode_lay.addWidget(self.mode_lbl)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)
        self.mode_stripes_btn = ModeCardButton("stripes")
        self.mode_stripes_btn.clicked.connect(lambda: self._on_mode_changed(0))
        self.mode_window_btn = ModeCardButton("window")
        self.mode_window_btn.clicked.connect(lambda: self._on_mode_changed(1))
        mode_row.addWidget(self.mode_stripes_btn, 1)
        mode_row.addWidget(self.mode_window_btn, 1)
        mode_lay.addLayout(mode_row)
        root.addWidget(mode_card)

        # 4. 卡片二：配色方案 + 预览色带 + 5 色卡与自绘小勾 + 内联抽屉
        pal_card, pal_lay = self._make_card()
        pal_head = QHBoxLayout()
        pal_head.setSpacing(6)
        self.pal_lbl = QLabel()
        self.pal_lbl.setProperty("class", "SectionTitle")
        self.pal_hint_lbl = QLabel()
        self.pal_hint_lbl.setProperty("class", "SectionHint")
        pal_head.addWidget(self.pal_lbl)
        pal_head.addStretch(1)
        pal_head.addWidget(self.pal_hint_lbl)
        pal_lay.addLayout(pal_head)

        pal_row = QHBoxLayout()
        pal_row.setSpacing(5)
        self.pal_combo = CleanComboBox()
        self.pal_combo.currentIndexChanged.connect(self._on_palette_changed)
        self.shuffle_btn = QPushButton()
        self.shuffle_btn.setObjectName("SoftBtn")
        self.shuffle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.shuffle_btn.clicked.connect(self._on_shuffle)
        self.save_pal_btn = QPushButton()
        self.save_pal_btn.setObjectName("SoftBtn")
        self.save_pal_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_pal_btn.clicked.connect(self._on_toggle_save_bar)
        self.del_or_reset_btn = QPushButton()
        self.del_or_reset_btn.setObjectName("SoftBtn")
        self.del_or_reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.del_or_reset_btn.clicked.connect(self._on_del_or_reset)
        pal_row.addWidget(self.pal_combo, 1)
        pal_row.addWidget(self.shuffle_btn)
        pal_row.addWidget(self.save_pal_btn)
        pal_row.addWidget(self.del_or_reset_btn)
        pal_lay.addLayout(pal_row)

        self.pal_strip = ActivePaletteStrip()
        pal_lay.addWidget(self.pal_strip)

        chips_grid = QGridLayout()
        chips_grid.setContentsMargins(0, 1, 0, 0)
        chips_grid.setHorizontalSpacing(8)
        chips_grid.setVerticalSpacing(4)
        self.color_chips = []
        self.color_checks = []
        for i in range(5):
            chip = ColorChipButton(i)
            chip.clicked.connect(self._on_chip_clicked)
            cb = SoftCheckBox()
            cb.toggled.connect(lambda checked, idx=i: self._on_flag_toggled(idx, checked))
            chips_grid.addWidget(chip, 0, i)
            chips_grid.addWidget(cb, 1, i, Qt.AlignmentFlag.AlignHCenter)
            self.color_chips.append(chip)
            self.color_checks.append(cb)
        pal_lay.addLayout(chips_grid)

        # 动态区 A：内联收藏输入条
        self.save_bar = QFrame()
        self.save_bar.setObjectName("InlineCard")
        sb_lay = QHBoxLayout(self.save_bar)
        sb_lay.setContentsMargins(8, 7, 8, 7)
        sb_lay.setSpacing(6)
        self.save_input = QLineEdit()
        self.save_input.returnPressed.connect(self._on_confirm_save)
        self.save_ok_btn = QPushButton()
        self.save_ok_btn.setObjectName("AccentBtn")
        self.save_ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_ok_btn.clicked.connect(self._on_confirm_save)
        self.save_cancel_btn = QPushButton()
        self.save_cancel_btn.setObjectName("SoftBtn")
        self.save_cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_cancel_btn.clicked.connect(self._on_cancel_save)
        sb_lay.addWidget(self.save_input, 1)
        sb_lay.addWidget(self.save_ok_btn)
        sb_lay.addWidget(self.save_cancel_btn)
        self.save_bar.hide()
        pal_lay.addWidget(self.save_bar)

        # 动态区 B：内联极简选色抽屉
        self.picker_drawer = QFrame()
        self.picker_drawer.setObjectName("InlineCard")
        pd_lay = QVBoxLayout(self.picker_drawer)
        pd_lay.setContentsMargins(10, 8, 10, 8)
        pd_lay.setSpacing(7)

        pd_top = QHBoxLayout()
        self.picker_title_lbl = QLabel()
        self.picker_title_lbl.setProperty("class", "SectionTitle")
        self.picker_done_btn = QPushButton()
        self.picker_done_btn.setObjectName("AccentBtn")
        self.picker_done_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.picker_done_btn.clicked.connect(self._on_close_picker)
        pd_top.addWidget(self.picker_title_lbl)
        pd_top.addStretch(1)
        pd_top.addWidget(self.picker_done_btn)
        pd_lay.addLayout(pd_top)

        dots_grid = QGridLayout()
        dots_grid.setSpacing(6)
        self.swatch_dots = []
        for idx, hex_c in enumerate(QUICK_SWATCHES):
            dot = SwatchDotWidget(hex_c)
            dot.picked.connect(self._on_swatch_picked)
            dots_grid.addWidget(dot, idx // 7, idx % 7, Qt.AlignmentFlag.AlignCenter)
            self.swatch_dots.append(dot)
        pd_lay.addLayout(dots_grid)

        self.rainbow_bar = RainbowHueBar()
        self.rainbow_bar.huePicked.connect(self._on_swatch_picked)
        pd_lay.addWidget(self.rainbow_bar)
        self.picker_drawer.hide()
        pal_lay.addWidget(self.picker_drawer)
        root.addWidget(pal_card)

        # 5. 卡片三：透卡参数（浓度 + 模式专属滑条 + 胶囊开关）
        param_card, param_lay = self._make_card()
        op_box, self.opacity_lbl, self.opacity_val, self.opacity_slider = self._make_slider_block(
            4, 45, self._on_opacity_changed
        )
        param_lay.addWidget(op_box)

        # 5A. 彩色透卡专属容器（行高 + 上下微调 2 列并排更清爽）
        self.stripes_box = QWidget()
        st_lay = QVBoxLayout(self.stripes_box)
        st_lay.setContentsMargins(0, 0, 0, 0)
        st_lay.setSpacing(7)

        st_grid = QHBoxLayout()
        st_grid.setContentsMargins(0, 0, 0, 0)
        st_grid.setSpacing(12)
        sh_box, self.stripe_h_lbl, self.stripe_h_val, self.stripe_h_slider = self._make_slider_block(
            32, 360, self._on_stripe_h_changed
        )
        so_box, self.stripe_off_lbl, self.stripe_off_val, self.stripe_off_slider = self._make_slider_block(
            0, 360, self._on_stripe_off_changed
        )
        st_grid.addWidget(sh_box, 1)
        st_grid.addWidget(so_box, 1)
        st_lay.addLayout(st_grid)

        self.stripe_sync_cb = SwitchRowWidget()
        self.stripe_sync_cb.toggled.connect(self._on_scroll_sync_toggled)
        st_lay.addWidget(self.stripe_sync_cb)
        param_lay.addWidget(self.stripes_box)

        # 5B. 专注视窗专属容器
        self.window_box = QWidget()
        wn_lay = QVBoxLayout(self.window_box)
        wn_lay.setContentsMargins(0, 0, 0, 0)
        wn_lay.setSpacing(6)
        wh_box, self.win_h_lbl, self.win_h_val, self.win_h_slider = self._make_slider_block(
            50, 420, self._on_win_h_changed
        )
        self.win_frost_cb = SwitchRowWidget()
        self.win_frost_cb.toggled.connect(self._on_frost_toggled)
        self.win_clear_cb = SwitchRowWidget()
        self.win_clear_cb.toggled.connect(self._on_clear_toggled)

        lock_row = QHBoxLayout()
        lock_row.setSpacing(6)
        self.win_lock_btn = QPushButton()
        self.win_lock_btn.setObjectName("SoftBtn")
        self.win_lock_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.win_lock_btn.clicked.connect(self._on_toggle_lock)
        self.step_up_btn = QPushButton()
        self.step_up_btn.setObjectName("SoftBtn")
        self.step_up_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.step_up_btn.clicked.connect(self._on_step_up)
        self.step_down_btn = QPushButton()
        self.step_down_btn.setObjectName("SoftBtn")
        self.step_down_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.step_down_btn.clicked.connect(self._on_step_down)
        lock_row.addWidget(self.win_lock_btn, 2)
        lock_row.addWidget(self.step_up_btn, 1)
        lock_row.addWidget(self.step_down_btn, 1)

        wn_lay.addWidget(wh_box)
        wn_lay.addWidget(self.win_frost_cb)
        wn_lay.addWidget(self.win_clear_cb)
        wn_lay.addLayout(lock_row)
        param_lay.addWidget(self.window_box)

        self.dark_cb = SwitchRowWidget()
        self.dark_cb.toggled.connect(self._on_dark_toggled)
        param_lay.addWidget(self.dark_cb)
        root.addWidget(param_card)

        # 6. 卡片四：覆盖区域（轻盈分段槽 + 2×2 黄金比例微调网格）
        scope_card, scope_lay = self._make_card()
        scope_head = QHBoxLayout()
        scope_head.setSpacing(8)
        self.scope_lbl = QLabel()
        self.scope_lbl.setProperty("class", "SectionTitle")
        scope_head.addWidget(self.scope_lbl)
        scope_head.addStretch(1)

        seg_track = QFrame()
        seg_track.setObjectName("SegmentTrack")
        seg_lay = QHBoxLayout(seg_track)
        seg_lay.setContentsMargins(3, 3, 3, 3)
        seg_lay.setSpacing(3)
        self.scope_group = QButtonGroup(self)
        self.scope_center_btn = QPushButton()
        self.scope_center_btn.setObjectName("SegmentBtn")
        self.scope_center_btn.setCheckable(True)
        self.scope_center_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.scope_full_btn = QPushButton()
        self.scope_full_btn.setObjectName("SegmentBtn")
        self.scope_full_btn.setCheckable(True)
        self.scope_full_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.scope_group.addButton(self.scope_center_btn, 0)
        self.scope_group.addButton(self.scope_full_btn, 1)
        self.scope_group.idClicked.connect(self._on_scope_changed)
        seg_lay.addWidget(self.scope_center_btn)
        seg_lay.addWidget(self.scope_full_btn)
        scope_head.addWidget(seg_track)
        scope_lay.addLayout(scope_head)

        layout_grid = QGridLayout()
        layout_grid.setContentsMargins(0, 2, 0, 0)
        layout_grid.setHorizontalSpacing(12)
        layout_grid.setVerticalSpacing(7)
        w_box, self.width_lbl, self.width_val, self.width_slider = self._make_slider_block(
            480, 2200, self._on_width_changed
        )
        ox_box, self.offx_lbl, self.offx_val, self.offx_slider = self._make_slider_block(
            -500, 500, self._on_offx_changed
        )
        tm_box, self.topm_lbl, self.topm_val, self.topm_slider = self._make_slider_block(
            0, 240, self._on_topm_changed
        )
        bm_box, self.botm_lbl, self.botm_val, self.botm_slider = self._make_slider_block(
            0, 240, self._on_botm_changed
        )
        layout_grid.addWidget(w_box, 0, 0)
        layout_grid.addWidget(ox_box, 0, 1)
        layout_grid.addWidget(tm_box, 1, 0)
        layout_grid.addWidget(bm_box, 1, 1)
        scope_lay.addLayout(layout_grid)
        root.addWidget(scope_card)

        # 7. 底部温润鼠尾草深绿收起按钮 + 提示
        self.hide_btn = QPushButton()
        self.hide_btn.setObjectName("PrimaryHideBtn")
        self.hide_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hide_btn.clicked.connect(self.hide)
        root.addWidget(self.hide_btn)

        self.footer_lbl = QLabel()
        self.footer_lbl.setProperty("class", "FooterTip")
        self.footer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.footer_lbl)

    def _rebuild_palette_combo(self):
        self.pal_combo.blockSignals(True)
        self.pal_combo.clear()
        cur_key = self.cfg.get("paletteKey", "contrast")
        select_idx = 0

        custom_list = self.cfg.get("customPalettes", [])
        for item in custom_list:
            key = f"custom:{item['id']}"
            self.pal_combo.addItem(f"★ {item['name']}", key)
            if cur_key == key:
                select_idx = self.pal_combo.count() - 1

        if custom_list:
            self.pal_combo.insertSeparator(self.pal_combo.count())

        pal_names = self._t("palettes")
        for key in PALETTE_ORDER:
            self.pal_combo.addItem(pal_names.get(key, key), key)
            if cur_key == key:
                select_idx = self.pal_combo.count() - 1

        self.pal_combo.setCurrentIndex(select_idx)
        self.pal_combo.blockSignals(False)

    def _sync_active_custom_palette(self):
        cur_key = str(self.cfg.get("paletteKey", ""))
        if cur_key.startswith("custom:"):
            item = find_custom_palette(self.cfg, cur_key.split(":", 1)[1])
            if item is not None:
                item["colors"] = list(self.cfg["colors"])
                item["enabledFlags"] = list(self.cfg["enabledFlags"])

    def sync_ui(self):
        self._syncing = True
        try:
            cfg = self.cfg
            is_zh = cfg.get("lang", "zh") == "zh"
            self.setWindowTitle(self._t("panel_title"))
            self.brand_title.setText("ADHD透卡" if is_zh else "ADHD-Tint")
            self.brand_sub.setText("ADHD-Tint" if is_zh else "Reading Veil")
            self.lang_btn.setText(self._t("lang_btn"))

            enabled = bool(cfg.get("enabled", True))
            status_txt = self._t("toggle_off_title") if enabled else self._t("toggle_on_title")
            self.status_bar.set_state(enabled, status_txt, self.hotkey_label or "")

            self.mode_lbl.setText(self._t("mode_label"))
            self.mode_stripes_btn.setText(self._t("mode_stripes"))
            self.mode_window_btn.setText(self._t("mode_window"))
            mode = cfg.get("mode", "stripes")
            self.mode_stripes_btn.setChecked(mode != "window")
            self.mode_window_btn.setChecked(mode == "window")

            self.pal_lbl.setText(self._t("palette_label"))
            self.pal_hint_lbl.setText(self._t("palette_hint"))
            self.shuffle_btn.setText(self._t("shuffle"))
            self.save_pal_btn.setText(self._t("save_pal"))
            is_custom = str(cfg.get("paletteKey", "")).startswith("custom:")
            self.del_or_reset_btn.setText(self._t("del_pal") if is_custom else self._t("reset_pal"))
            self._rebuild_palette_combo()
            self.pal_strip.set_colors(get_active_colors(cfg))

            for i in range(5):
                chip = self.color_chips[i]
                chip.hex_color = cfg["colors"][i]
                chip.is_enabled = bool(cfg["enabledFlags"][i])
                chip.is_selected = (self.editing_chip_idx == i)
                chip.update()
                self.color_checks[i].setChecked(bool(cfg["enabledFlags"][i]))

            # 内联保存条
            self.save_input.setPlaceholderText(self._t("save_placeholder"))
            self.save_ok_btn.setText(self._t("save_ok"))
            self.save_cancel_btn.setText(self._t("save_cancel"))
            self.save_bar.setVisible(self.save_bar_open)

            # 内联选色抽屉
            self.picker_done_btn.setText(self._t("picker_done"))
            self.picker_drawer.setVisible(self.editing_chip_idx is not None)
            if self.editing_chip_idx is not None:
                cur_hex = cfg["colors"][self.editing_chip_idx].lower()
                self.picker_title_lbl.setText(self._t("picker_title").format(self.editing_chip_idx + 1))
                for dot in self.swatch_dots:
                    dot.is_active = (dot.hex_color.lower() == cur_hex)
                    dot.update()

            self.opacity_lbl.setText(self._t("opacity"))
            self.opacity_val.setText(f"{int(cfg['intensity'])}%")
            self.opacity_slider.setValue(int(cfg["intensity"]))

            self.dark_cb.setText(self._t("dark_mode"))
            self.dark_cb.setChecked(bool(cfg.get("darkMode", False)))

            # 模式专属显隐
            self.stripes_box.setVisible(mode != "window")
            self.window_box.setVisible(mode == "window")

            self.stripe_h_lbl.setText(self._t("stripe_height"))
            self.stripe_h_val.setText(f"{int(cfg['stripeHeight'])}px")
            self.stripe_h_slider.setValue(int(cfg["stripeHeight"]))

            self.stripe_off_lbl.setText(self._t("stripe_offset"))
            self.stripe_off_val.setText(f"{int(cfg['stripeOffsetY'])}px")
            self.stripe_off_slider.setValue(int(cfg["stripeOffsetY"]))

            self.stripe_sync_cb.setText(self._t("stripe_scroll_sync"))
            self.stripe_sync_cb.setChecked(bool(cfg.get("stripeScrollSync", True)))

            self.win_h_lbl.setText(self._t("window_height"))
            self.win_h_val.setText(f"{int(cfg['windowHeight'])}px")
            self.win_h_slider.setValue(int(cfg["windowHeight"]))

            self.win_frost_cb.setText(self._t("window_frosted"))
            self.win_frost_cb.setChecked(bool(cfg.get("windowFrosted", True)))

            self.win_clear_cb.setText(self._t("window_clear"))
            self.win_clear_cb.setChecked(bool(cfg.get("windowClearSlot", True)))

            locked = bool(cfg.get("windowLocked", False))
            self.win_lock_btn.setText(
                ("🔒 " + self._t("window_unlock")) if locked else ("🔓 " + self._t("window_lock"))
            )
            self.step_up_btn.setText(self._t("step_up"))
            self.step_down_btn.setText(self._t("step_down"))

            self.scope_lbl.setText(self._t("scope_label"))
            self.scope_center_btn.setText(self._t("scope_center"))
            self.scope_full_btn.setText(self._t("scope_full"))
            is_full = cfg.get("scope", "center") == "full"
            self.scope_center_btn.setChecked(not is_full)
            self.scope_full_btn.setChecked(is_full)

            self.width_lbl.setText(self._t("width"))
            self.width_val.setText(f"{int(cfg['width'])}px")
            self.width_slider.setValue(int(cfg["width"]))
            self.width_slider.setEnabled(not is_full)

            self.offx_lbl.setText(self._t("offset_x"))
            self.offx_val.setText(f"{int(cfg['offsetX'])}px")
            self.offx_slider.setValue(int(cfg["offsetX"]))
            self.offx_slider.setEnabled(not is_full)

            self.topm_lbl.setText(self._t("top_margin"))
            self.topm_val.setText(f"{int(cfg['topMargin'])}px")
            self.topm_slider.setValue(int(cfg["topMargin"]))

            self.botm_lbl.setText(self._t("bottom_margin"))
            self.botm_val.setText(f"{int(cfg.get('bottomMargin', 48))}px")
            self.botm_slider.setValue(int(cfg.get("bottomMargin", 48)))

            self.hide_btn.setText(self._t("hide_panel"))
            if self.hotkey_label:
                self.footer_lbl.setText(self._t("footer_tip_hotkey").format(self.hotkey_label))
            else:
                self.footer_lbl.setText(self._t("footer_tip"))

            self.adjustSize()
        finally:
            self._syncing = False

    def _emit(self, sync=True):
        if self._syncing:
            return
        if sync:
            self.sync_ui()
        if self.on_change:
            self.on_change()

    # —— 交互事件 ——
    def _on_toggle_enabled(self):
        self.cfg["enabled"] = not bool(self.cfg.get("enabled", True))
        self._emit()

    def _on_toggle_lang(self):
        self.cfg["lang"] = "en" if self.cfg.get("lang", "zh") == "zh" else "zh"
        self._emit()

    def _on_mode_changed(self, idx):
        self.cfg["mode"] = "window" if idx == 1 else "stripes"
        self.cfg["enabled"] = True
        self._emit()

    def _on_palette_changed(self, idx):
        if self._syncing or idx < 0:
            return
        key = self.pal_combo.itemData(idx)
        if not key:
            return
        if str(key).startswith("custom:"):
            custom = find_custom_palette(self.cfg, str(key).split(":", 1)[1])
            if custom:
                self.cfg["paletteKey"] = str(key)
                self.cfg["colors"] = list(custom["colors"])
                self.cfg["enabledFlags"] = list(custom["enabledFlags"])
                self._emit()
        elif key in BUILTIN_PALETTES:
            pal = BUILTIN_PALETTES[key]
            self.cfg["paletteKey"] = key
            self.cfg["colors"] = list(pal["colors"])
            self.cfg["enabledFlags"] = list(pal["defaultEnabled"])
            self._emit()

    def _on_shuffle(self):
        shuffle_active_colors(self.cfg)
        self._sync_active_custom_palette()
        self._emit()

    def _on_toggle_save_bar(self):
        self.save_bar_open = not self.save_bar_open
        if self.save_bar_open:
            self.editing_chip_idx = None
            next_idx = len(self.cfg.get("customPalettes", [])) + 1
            self.save_input.setText(f"{self._t('default_pal_name')} {next_idx}")
        self.sync_ui()
        if self.save_bar_open:
            self.save_input.setFocus()
            self.save_input.selectAll()

    def _on_confirm_save(self):
        next_idx = len(self.cfg.get("customPalettes", [])) + 1
        name = self.save_input.text().strip() or f"{self._t('default_pal_name')} {next_idx}"
        add_custom_palette(self.cfg, name)
        self.save_bar_open = False
        self._emit()

    def _on_cancel_save(self):
        self.save_bar_open = False
        self.sync_ui()

    def _on_del_or_reset(self):
        cur_key = str(self.cfg.get("paletteKey", "contrast"))
        if cur_key.startswith("custom:"):
            delete_custom_palette(self.cfg, cur_key.split(":", 1)[1])
        else:
            pal = BUILTIN_PALETTES.get(cur_key, BUILTIN_PALETTES["contrast"])
            self.cfg["colors"] = list(pal["colors"])
            self.cfg["enabledFlags"] = list(pal["defaultEnabled"])
        self._emit()

    def _on_chip_clicked(self, idx):
        if self.editing_chip_idx == idx:
            self.editing_chip_idx = None
        else:
            self.editing_chip_idx = idx
            self.save_bar_open = False
        self.sync_ui()

    def _on_close_picker(self):
        self.editing_chip_idx = None
        self.sync_ui()

    def _on_swatch_picked(self, hex_color):
        idx = self.editing_chip_idx
        if idx is None or not (0 <= idx < 5):
            return
        self.cfg["colors"][idx] = hex_color
        self.cfg["enabledFlags"][idx] = True
        self._sync_active_custom_palette()
        self._emit(sync=True)

    def _on_flag_toggled(self, idx, checked):
        if self._syncing:
            return
        if not checked and sum(1 for f in self.cfg["enabledFlags"] if f) <= 1:
            self._syncing = True
            self.color_checks[idx].setChecked(True)
            self._syncing = False
            return
        self.cfg["enabledFlags"][idx] = checked
        self._sync_active_custom_palette()
        self.color_chips[idx].is_enabled = checked
        self.color_chips[idx].update()
        self.pal_strip.set_colors(get_active_colors(self.cfg))
        self._emit(sync=False)

    def _on_opacity_changed(self, v):
        if self._syncing:
            return
        self.cfg["intensity"] = int(v)
        self.opacity_val.setText(f"{int(v)}%")
        self._emit(sync=False)

    def _on_dark_toggled(self, checked):
        if self._syncing:
            return
        self.cfg["darkMode"] = bool(checked)
        self._emit(sync=False)

    def _on_stripe_h_changed(self, v):
        if self._syncing:
            return
        self.cfg["stripeHeight"] = int(v)
        self.stripe_h_val.setText(f"{int(v)}px")
        self._emit(sync=False)

    def _on_stripe_off_changed(self, v):
        if self._syncing:
            return
        self.cfg["stripeOffsetY"] = int(v)
        self.stripe_off_val.setText(f"{int(v)}px")
        self._emit(sync=False)

    def _on_scroll_sync_toggled(self, checked):
        if self._syncing:
            return
        self.cfg["stripeScrollSync"] = bool(checked)
        self._emit(sync=False)

    def _on_win_h_changed(self, v):
        if self._syncing:
            return
        self.cfg["windowHeight"] = int(v)
        self.win_h_val.setText(f"{int(v)}px")
        self._emit(sync=False)

    def _on_frost_toggled(self, checked):
        if self._syncing:
            return
        self.cfg["windowFrosted"] = bool(checked)
        self._emit(sync=False)

    def _on_clear_toggled(self, checked):
        if self._syncing:
            return
        self.cfg["windowClearSlot"] = bool(checked)
        self._emit(sync=False)

    def _on_toggle_lock(self):
        self.cfg["windowLocked"] = not bool(self.cfg.get("windowLocked", False))
        self._emit()

    def _on_step_up(self):
        self.cfg["windowLocked"] = True
        self.cfg["windowY"] = max(40.0, float(self.cfg.get("windowY", 360)) - 36.0)
        self._emit()

    def _on_step_down(self):
        self.cfg["windowLocked"] = True
        self.cfg["windowY"] = float(self.cfg.get("windowY", 360)) + 36.0
        self._emit()

    def _on_scope_changed(self, idx):
        self.cfg["scope"] = "full" if idx == 1 else "center"
        self._emit()

    def _on_width_changed(self, v):
        if self._syncing:
            return
        self.cfg["width"] = int(v)
        self.width_val.setText(f"{int(v)}px")
        self._emit(sync=False)

    def _on_offx_changed(self, v):
        if self._syncing:
            return
        self.cfg["offsetX"] = int(v)
        self.offx_val.setText(f"{int(v)}px")
        self._emit(sync=False)

    def _on_topm_changed(self, v):
        if self._syncing:
            return
        self.cfg["topMargin"] = int(v)
        self.topm_val.setText(f"{int(v)}px")
        self._emit(sync=False)

    def _on_botm_changed(self, v):
        if self._syncing:
            return
        self.cfg["bottomMargin"] = int(v)
        self.botm_val.setText(f"{int(v)}px")
        self._emit(sync=False)
