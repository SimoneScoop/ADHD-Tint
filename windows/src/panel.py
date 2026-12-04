# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 悬浮控制面板（C3 玻璃白轻盈感 + C4 紧凑顶栏，一体式滑块条，全程零 px）。"""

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
    hex_to_rgb255,
    hue_to_hex,
    shuffle_active_colors,
)

# C3 玻璃白轻盈感（纯白 #FFFFFF + 1px 极细冷灰线框 #E4E6EC）+ C4 紧凑顶栏
PANEL_QSS = """
QWidget#PanelRoot {
    background-color: #FFFFFF;
    color: #1A1B1F;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 12px;
}
QFrame#CompactSeg {
    background-color: #F4F5F8;
    border: 1px solid #ECEEF2;
    border-radius: 8px;
}
QFrame#InlineDrawer {
    background-color: #F7F8FA;
    border: 1px solid #E5E7ED;
    border-radius: 8px;
}
QFrame#FooterLine {
    background-color: #F0F1F5;
    min-height: 1px;
    max-height: 1px;
    border: none;
}
QPushButton#SegBtn {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 2px 8px;
    color: #70737E;
    font-size: 11.5px;
    font-weight: 500;
}
QPushButton#SegBtn:hover {
    color: #1A1B1F;
}
QPushButton#SegBtn:checked {
    background-color: #FFFFFF;
    border: 1px solid #E3E5EC;
    color: #1A1B1F;
    font-weight: 600;
}
QPushButton#TopChipBtn {
    background-color: #FFFFFF;
    border: 1px solid #E4E6EC;
    border-radius: 7px;
    padding: 3px 7px;
    color: #585C66;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#TopChipBtn:hover {
    background-color: #F5F6F9;
    border-color: #CFD4DF;
    color: #1A1B1F;
}
QPushButton#TopPowerBtn {
    background-color: #FFFFFF;
    border: 1px solid #E4E6EC;
    border-radius: 7px;
    padding: 3px 8px;
    color: #757986;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#TopPowerBtn[activePower="true"] {
    background-color: #F0F2F7;
    border: 1px solid #CFD4DF;
    color: #1A1B1F;
}
QPushButton#TopPowerBtn:hover {
    border-color: #BFC5D2;
}
QPushButton#MiniBtn {
    background-color: #FFFFFF;
    border: 1px solid #E4E6EC;
    border-radius: 7px;
    padding: 4px 8px;
    color: #565963;
    font-size: 11px;
}
QPushButton#MiniBtn:hover {
    background-color: #F5F6F9;
    border-color: #D0D4DE;
    color: #1A1B1F;
}
QPushButton#MiniBtn:disabled {
    color: #B6BAC4;
    background-color: #FAFAFC;
    border-color: #EFF0F4;
}
QPushButton#ConfirmBtn {
    background-color: #2D3039;
    border: 1px solid #2D3039;
    border-radius: 6px;
    padding: 4px 10px;
    color: #FFFFFF;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#ConfirmBtn:hover {
    background-color: #3D414D;
}
QPushButton#HideBtn {
    background-color: #FFFFFF;
    border: 1px solid #D8DBE3;
    border-radius: 7px;
    padding: 5px 14px;
    color: #1A1B1F;
    font-size: 11.5px;
    font-weight: 600;
}
QPushButton#HideBtn:hover {
    background-color: #F4F5F8;
    border-color: #C4C9D4;
}
QPushButton#LogLinkBtn {
    background-color: transparent;
    border: none;
    padding: 2px 2px;
    color: #848894;
    font-size: 11px;
}
QPushButton#LogLinkBtn:hover {
    color: #1A1B1F;
    text-decoration: underline;
}
QLabel#DrawerTitle {
    font-size: 11.5px;
    font-weight: 600;
    color: #343740;
}
QLabel#FooterMeta {
    font-size: 11px;
    color: #8B8F9B;
}
QComboBox#CleanCombo {
    background-color: #FFFFFF;
    border: 1px solid #E4E6EC;
    border-radius: 7px;
    padding: 3px 24px 3px 9px;
    color: #202228;
    font-size: 12px;
    min-height: 21px;
}
QComboBox#CleanCombo:hover {
    border-color: #CFD4DF;
}
QComboBox#CleanCombo:focus {
    border-color: #AEB5C4;
}
QComboBox#CleanCombo::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 22px;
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
    border: 1px solid #E2E5EC;
    border-radius: 8px;
    padding: 3px;
    outline: 0;
    color: #202228;
    selection-background-color: #F2F4F8;
    selection-color: #1A1B1F;
}
QComboBox#CleanCombo QAbstractItemView::item {
    min-height: 24px;
    padding: 3px 8px;
    border-radius: 5px;
}
QLineEdit {
    background-color: #FFFFFF;
    border: 1px solid #DCDFE7;
    border-radius: 6px;
    padding: 4px 8px;
    color: #1A1B1F;
}
QLineEdit:focus {
    border-color: #9FA6B6;
}
"""


class BrandMiniIcon(QWidget):
    """顶栏 22x22 品牌三色小图标（与任务栏/托盘/EXE 图标完全同比例严格垂直居中）。"""

    def __init__(self):
        super().__init__()
        self.setFixedSize(22, 22)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        m = 0.8
        box_s = 22.0 - 2.0 * m
        p.setBrush(QColor("#FFFFFF"))
        p.setPen(QPen(QColor("#C2BCB3"), 1.0))
        p.drawRoundedRect(QRectF(m, m, box_s, box_s), box_s * 0.22, box_s * 0.22)

        p.setPen(Qt.PenStyle.NoPen)
        bh = box_s * 0.145
        br = bh / 2.0
        bars = [
            (0.16, 0.2150, 0.50, QColor("#D96B38")),
            (0.16, 0.4275, 0.68, QColor("#E5AF37")),
            (0.16, 0.6400, 0.47, QColor("#7E9A7A")),
        ]
        for nx, ny, nw, col in bars:
            p.setBrush(col)
            p.drawRoundedRect(QRectF(m + box_s * nx, m + box_s * ny, box_s * nw, bh), br, br)


class CleanComboBox(QComboBox):
    """自绘超细 1.35px 圆润 ∨ 折线箭头的下拉框。"""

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
        cx = self.width() - 12.0
        cy = self.height() / 2.0 + 0.5
        col = QColor("#3A3E48") if self._hovered else QColor("#7B7F8C")
        pen = QPen(col, 1.35)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)

        path = QPainterPath()
        path.moveTo(cx - 3.4, cy - 1.7)
        path.lineTo(cx, cy + 1.7)
        path.lineTo(cx + 3.4, cy - 1.7)
        p.drawPath(path)


class SwatchChipTile(QWidget):
    """C3 集成勾选色块：点右下角小圆标切换启用/禁用，点主体区域展开内联选色抽屉。"""

    pickRequested = Signal(int)
    toggleRequested = Signal(int)

    def __init__(self, index):
        super().__init__()
        self.index = index
        self.hex_color = "#2563eb"
        self.is_enabled = True
        self.is_selected = False
        self._hovered = False
        self.setFixedHeight(26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, event):
        self._hovered = True
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pt = event.position()
        # 右下角 20x18 命中区用于快捷开关该色块；其余区域用于打开选色抽屉
        if pt.x() >= self.width() - 20.0 and pt.y() >= self.height() - 18.0:
            self.toggleRequested.emit(self.index)
        else:
            self.pickRequested.emit(self.index)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r, g, b = hex_to_rgb255(self.hex_color)
        alpha = 235 if self.is_enabled else 68

        if self.is_selected:
            p.setBrush(QColor("#FFFFFF"))
            p.setPen(QPen(QColor("#484C58"), 1.6))
            p.drawRoundedRect(QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0), 7.5, 7.5)
            p.setBrush(QColor(r, g, b, alpha))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(3.0, 3.0, self.width() - 6.0, self.height() - 6.0), 5.5, 5.5)
        else:
            p.setBrush(QColor(r, g, b, alpha))
            if self.is_enabled:
                bd = QColor(0, 0, 0, 38) if self._hovered else QColor(0, 0, 0, 18)
                p.setPen(QPen(bd, 0.9))
            else:
                pen = QPen(QColor("#CFD3DC"), 1.0)
                pen.setStyle(Qt.PenStyle.DashLine)
                p.setPen(pen)
            p.drawRoundedRect(QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0), 7.0, 7.0)

        # 右下角内置极简小圆标
        bx = self.width() - 14.5
        by = self.height() - 14.5
        badge = QRectF(bx, by, 11.0, 11.0)
        if self.is_enabled:
            p.setBrush(QColor(255, 255, 255, 236))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(badge)
            pen = QPen(QColor(r, g, b), 1.45)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            path = QPainterPath()
            path.moveTo(bx + 2.8, by + 5.7)
            path.lineTo(bx + 4.8, by + 7.7)
            path.lineTo(bx + 8.3, by + 3.6)
            p.drawPath(path)
        else:
            p.setBrush(QColor(255, 255, 255, 190))
            p.setPen(QPen(QColor("#B8BDC9"), 1.0))
            p.drawEllipse(badge)


class FillSliderBar(QWidget):
    """C3 控制中心一体式厚滑块条（直接点击/拖动/滚轮调节，零冗余轨道与 px）。"""

    valueChanged = Signal(int)

    def __init__(self, min_v, max_v, value=0):
        super().__init__()
        self._min = int(min_v)
        self._max = int(max_v)
        self._value = int(value)
        self._label = ""
        self._right_text = ""
        self._hovered = False
        self._dragging = False
        self.setFixedHeight(30)
        self.setCursor(Qt.CursorShape.SizeHorCursor)

    def setText(self, label):
        if label != self._label:
            self._label = label
            self.update()

    def setRightText(self, text):
        if text != self._right_text:
            self._right_text = text
            self.update()

    def value(self):
        return self._value

    def setValue(self, val):
        clamped = max(self._min, min(self._max, int(val)))
        if clamped != self._value:
            self._value = clamped
            self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self.update()

    def _update_from_x(self, x):
        if not self.isEnabled():
            return
        w = max(1.0, float(self.width()) - 4.0)
        ratio = max(0.0, min(1.0, (float(x) - 2.0) / w))
        new_v = int(round(self._min + ratio * (self._max - self._min)))
        if new_v != self._value:
            self._value = new_v
            self.update()
            self.valueChanged.emit(new_v)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self._dragging = True
            self._update_from_x(event.position().x())

    def mouseMoveEvent(self, event):
        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            self._update_from_x(event.position().x())

    def mouseReleaseEvent(self, event):
        self._dragging = False

    def wheelEvent(self, event):
        if not self.isEnabled():
            return
        delta = event.angleDelta().y()
        if delta == 0:
            return
        step = max(1, (self._max - self._min) // 25)
        new_v = max(self._min, min(self._max, self._value + (step if delta > 0 else -step)))
        if new_v != self._value:
            self._value = new_v
            self.update()
            self.valueChanged.emit(new_v)
        event.accept()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        enabled = self.isEnabled()
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        radius = 7.5

        bg = QColor("#F5F6F9") if enabled else QColor("#FAFAFC")
        bd = (
            QColor("#D3D7E2") if (enabled and (self._hovered or self._dragging))
            else (QColor("#EAECEF") if enabled else QColor("#F0F1F5"))
        )

        # 裁剪圆角内绘制填充进度条
        clip = QPainterPath()
        clip.addRoundedRect(rect, radius, radius)
        p.save()
        p.setClipPath(clip)
        p.fillRect(rect, bg)

        span = max(1, self._max - self._min)
        ratio = max(0.0, min(1.0, float(self._value - self._min) / float(span)))
        fill_w = rect.width() * ratio
        if fill_w > 0.5:
            fill_col = (
                QColor("#DCE0EA") if (enabled and (self._hovered or self._dragging))
                else (QColor("#E5E8F0") if enabled else QColor("#EFF0F5"))
            )
            p.fillRect(QRectF(rect.x(), rect.y(), fill_w, rect.height()), fill_col)
        p.restore()

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(bd, 1.0))
        p.drawRoundedRect(rect, radius, radius)

        # 左侧标签
        f = QFont("Microsoft YaHei UI", 9)
        f.setWeight(QFont.Weight.Medium)
        p.setFont(f)
        p.setPen(QColor("#24262D") if enabled else QColor("#A6AAB6"))
        left_w = self.width() - (50.0 if self._right_text else 18.0)
        p.drawText(
            QRectF(10.0, 0.0, max(20.0, left_w), self.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            self._label,
        )

        # 右侧可选提示（仅用于浓度 % / 宽度 全屏或 %，绝不出现 px）
        if self._right_text:
            rf = QFont("Segoe UI", 8)
            p.setFont(rf)
            p.setPen(QColor("#757986") if enabled else QColor("#B4B8C4"))
            p.drawText(
                QRectF(10.0, 0.0, self.width() - 20.0, self.height()),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                self._right_text,
            )


class ToggleTile(QWidget):
    """C3 玻璃白轻盈方格开关（无黑大块，开启为极浅冷灰底 + 右侧小勾框）。"""

    toggled = Signal(bool)

    def __init__(self):
        super().__init__()
        self._checked = False
        self._hovered = False
        self._text = ""
        self.setFixedHeight(30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def setText(self, text):
        if text != self._text:
            self._text = text
            self.update()

    def isChecked(self):
        return self._checked

    def setChecked(self, val):
        nv = bool(val)
        if nv != self._checked:
            self._checked = nv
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
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)

        if self._checked:
            bg = QColor("#ECEFF5") if self._hovered else QColor("#F2F4F8")
            bd = QColor("#C4CAD8") if self._hovered else QColor("#CFD4DF")
            fg = QColor("#1A1B1F")
        else:
            bg = QColor("#F8F9FB") if self._hovered else QColor("#FFFFFF")
            bd = QColor("#D2D6E0") if self._hovered else QColor("#E4E6EC")
            fg = QColor("#5F636E")

        p.setBrush(bg)
        p.setPen(QPen(bd, 1.0))
        p.drawRoundedRect(rect, 7.5, 7.5)

        f = QFont("Microsoft YaHei UI", 9)
        f.setWeight(QFont.Weight.DemiBold if self._checked else QFont.Weight.Normal)
        p.setFont(f)
        p.setPen(fg)
        p.drawText(
            QRectF(10.0, 0.0, self.width() - 34.0, self.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            self._text,
        )

        # 右侧 14x14 极简小方勾
        bx = self.width() - 23.0
        by = (self.height() - 14.0) / 2.0
        cbox = QRectF(bx, by, 14.0, 14.0)
        if self._checked:
            p.setBrush(QColor("#2D3039"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(cbox, 4.0, 4.0)
            pen = QPen(QColor("#FFFFFF"), 1.45)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            path = QPainterPath()
            path.moveTo(bx + 3.4, by + 7.2)
            path.lineTo(bx + 6.0, by + 9.8)
            path.lineTo(bx + 10.6, by + 4.4)
            p.drawPath(path)
        else:
            p.setBrush(QColor("#FFFFFF"))
            p.setPen(QPen(QColor("#CFD3DC"), 1.2))
            p.drawRoundedRect(cbox, 4.0, 4.0)


class ActionTile(QWidget):
    """与 ToggleTile 高度、线框严格对齐的轻量动作方格（如「重置全屏」）。"""

    clicked = Signal()

    def __init__(self):
        super().__init__()
        self._text = ""
        self._right = ""
        self._hovered = False
        self.setFixedHeight(30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def setText(self, text, right=""):
        self._text = text
        self._right = right
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self.clicked.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        en = self.isEnabled()
        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        bg = QColor("#F6F7FA") if (en and self._hovered) else (QColor("#FFFFFF") if en else QColor("#FAFAFC"))
        bd = QColor("#CFD4DF") if (en and self._hovered) else (QColor("#E4E6EC") if en else QColor("#EFF0F4"))
        p.setBrush(bg)
        p.setPen(QPen(bd, 1.0))
        p.drawRoundedRect(rect, 7.5, 7.5)

        f = QFont("Microsoft YaHei UI", 9)
        p.setFont(f)
        p.setPen(QColor("#3A3E48") if en else QColor("#B0B4C0"))
        p.drawText(
            QRectF(10.0, 0.0, self.width() - 20.0, self.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            self._text,
        )
        if self._right:
            rf = QFont("Segoe UI", 8)
            p.setFont(rf)
            p.setPen(QColor("#8E929E") if en else QColor("#C0C4CE"))
            p.drawText(
                QRectF(10.0, 0.0, self.width() - 20.0, self.height()),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                self._right,
            )


class SwatchDotWidget(QWidget):
    """内联选色抽屉里的单枚色片。"""

    picked = Signal(str)

    def __init__(self, hex_color):
        super().__init__()
        self.hex_color = hex_color
        self.is_active = False
        self.setFixedSize(22, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r, g, b = hex_to_rgb255(self.hex_color)
        rect = QRectF(2.5, 2.5, self.width() - 5.0, self.height() - 5.0)
        p.setBrush(QColor(r, g, b))
        if self.is_active:
            p.setPen(QPen(QColor("#FFFFFF"), 1.8))
            p.drawRoundedRect(rect, 5.0, 5.0)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor("#3E424D"), 1.4))
            p.drawRoundedRect(QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0), 6.0, 6.0)
        else:
            p.setPen(QPen(QColor(0, 0, 0, 20), 0.8))
            p.drawRoundedRect(rect, 5.0, 5.0)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.picked.emit(self.hex_color)


class RainbowHueBar(QWidget):
    """水平柔和彩虹色相滑条。"""

    huePicked = Signal(str)

    def __init__(self):
        super().__init__()
        self.thumb_pos = None
        self.setFixedHeight(18)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        h = float(self.height())
        bar_h = 9.0
        bar_y = (h - bar_h) / 2.0

        grad = QLinearGradient(0, 0, w, 0)
        stops = [
            (0.00, QColor(240, 92, 92)),
            (0.17, QColor(244, 186, 66)),
            (0.33, QColor(90, 200, 116)),
            (0.50, QColor(60, 190, 212)),
            (0.67, QColor(84, 136, 236)),
            (0.83, QColor(172, 108, 234)),
            (1.00, QColor(236, 94, 156)),
        ]
        for pos, col in stops:
            grad.setColorAt(pos, col)

        p.setBrush(grad)
        p.setPen(QPen(QColor(0, 0, 0, 20), 0.8))
        p.drawRoundedRect(QRectF(0.5, bar_y, w - 1.0, bar_h), 4.5, 4.5)

        if self.thumb_pos is not None:
            tx = max(6.5, min(w - 6.5, self.thumb_pos * w))
            p.setBrush(QColor("#FFFFFF"))
            p.setPen(QPen(QColor("#3E424D"), 1.5))
            p.drawEllipse(QPointF(tx, h / 2.0), 5.5, 5.5)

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
    """永远置顶、C3 玻璃白轻盈感 + C4 紧凑顶栏的悬浮控制面板。"""

    def __init__(self, cfg, on_change, on_open_log=None, on_panel_moved=None):
        super().__init__()
        self.cfg = cfg
        self.on_change = on_change
        self.on_open_log = on_open_log
        self.on_panel_moved = on_panel_moved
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
        self.setFixedWidth(352)
        self.setStyleSheet(PANEL_QSS)
        self._build_ui()
        self.sync_ui()

    def closeEvent(self, event):
        event.ignore()
        self.hide()

    def moveEvent(self, event):
        super().moveEvent(event)
        if self.on_panel_moved and self.isVisible():
            self.on_panel_moved(hidden=False)

    def hideEvent(self, event):
        super().hideEvent(event)
        if self.on_panel_moved:
            self.on_panel_moved(hidden=True)

    def _t(self, key):
        lang = self.cfg.get("lang", "zh")
        return I18N.get(lang, I18N["zh"]).get(key, key)

    def set_hotkey_label(self, label):
        self.hotkey_label = label
        self.sync_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(13, 12, 13, 11)
        root.setSpacing(9)

        # 1. C4 紧凑顶栏：品牌小图标 + 内嵌模式双切换 + 语言 + 总开关
        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        self.brand_icon = BrandMiniIcon()

        seg = QFrame()
        seg.setObjectName("CompactSeg")
        seg.setFixedHeight(29)
        seg_lay = QHBoxLayout(seg)
        seg_lay.setContentsMargins(2, 2, 2, 2)
        seg_lay.setSpacing(2)
        self.mode_group = QButtonGroup(self)
        self.mode_stripes_btn = QPushButton()
        self.mode_stripes_btn.setObjectName("SegBtn")
        self.mode_stripes_btn.setCheckable(True)
        self.mode_stripes_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mode_window_btn = QPushButton()
        self.mode_window_btn.setObjectName("SegBtn")
        self.mode_window_btn.setCheckable(True)
        self.mode_window_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mode_group.addButton(self.mode_stripes_btn, 0)
        self.mode_group.addButton(self.mode_window_btn, 1)
        self.mode_group.idClicked.connect(self._on_mode_changed)
        seg_lay.addWidget(self.mode_stripes_btn, 1)
        seg_lay.addWidget(self.mode_window_btn, 1)

        self.lang_btn = QPushButton()
        self.lang_btn.setObjectName("TopChipBtn")
        self.lang_btn.setFixedHeight(28)
        self.lang_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lang_btn.clicked.connect(self._on_toggle_lang)

        self.power_btn = QPushButton()
        self.power_btn.setObjectName("TopPowerBtn")
        self.power_btn.setFixedHeight(28)
        self.power_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.power_btn.clicked.connect(self._on_toggle_enabled)

        top_row.addWidget(self.brand_icon)
        top_row.addWidget(seg, 1)
        top_row.addWidget(self.lang_btn)
        top_row.addWidget(self.power_btn)
        root.addLayout(top_row)

        # 2. 配色栏 + 5 枚集成勾选色块
        pal_row = QHBoxLayout()
        pal_row.setSpacing(5)
        self.pal_combo = CleanComboBox()
        self.pal_combo.currentIndexChanged.connect(self._on_palette_changed)
        self.shuffle_btn = QPushButton()
        self.shuffle_btn.setObjectName("MiniBtn")
        self.shuffle_btn.setFixedHeight(28)
        self.shuffle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.shuffle_btn.clicked.connect(self._on_shuffle)
        self.save_pal_btn = QPushButton()
        self.save_pal_btn.setObjectName("MiniBtn")
        self.save_pal_btn.setFixedHeight(28)
        self.save_pal_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_pal_btn.clicked.connect(self._on_toggle_save_bar)
        self.del_or_reset_btn = QPushButton()
        self.del_or_reset_btn.setObjectName("MiniBtn")
        self.del_or_reset_btn.setFixedHeight(28)
        self.del_or_reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.del_or_reset_btn.clicked.connect(self._on_del_or_reset)
        pal_row.addWidget(self.pal_combo, 1)
        pal_row.addWidget(self.shuffle_btn)
        pal_row.addWidget(self.save_pal_btn)
        pal_row.addWidget(self.del_or_reset_btn)
        root.addLayout(pal_row)

        chips_row = QHBoxLayout()
        chips_row.setSpacing(6)
        self.color_chips = []
        for i in range(5):
            chip = SwatchChipTile(i)
            chip.pickRequested.connect(self._on_chip_clicked)
            chip.toggleRequested.connect(self._on_chip_toggle_flag)
            chips_row.addWidget(chip, 1)
            self.color_chips.append(chip)
        root.addLayout(chips_row)

        # 动态区 A：内联收藏输入条
        self.save_bar = QFrame()
        self.save_bar.setObjectName("InlineDrawer")
        sb_lay = QHBoxLayout(self.save_bar)
        sb_lay.setContentsMargins(7, 6, 7, 6)
        sb_lay.setSpacing(5)
        self.save_input = QLineEdit()
        self.save_input.returnPressed.connect(self._on_confirm_save)
        self.save_ok_btn = QPushButton()
        self.save_ok_btn.setObjectName("ConfirmBtn")
        self.save_ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_ok_btn.clicked.connect(self._on_confirm_save)
        self.save_cancel_btn = QPushButton()
        self.save_cancel_btn.setObjectName("MiniBtn")
        self.save_cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_cancel_btn.clicked.connect(self._on_cancel_save)
        sb_lay.addWidget(self.save_input, 1)
        sb_lay.addWidget(self.save_ok_btn)
        sb_lay.addWidget(self.save_cancel_btn)
        self.save_bar.hide()
        root.addWidget(self.save_bar)

        # 动态区 B：内联极简选色抽屉
        self.picker_drawer = QFrame()
        self.picker_drawer.setObjectName("InlineDrawer")
        pd_lay = QVBoxLayout(self.picker_drawer)
        pd_lay.setContentsMargins(9, 7, 9, 7)
        pd_lay.setSpacing(6)

        pd_top = QHBoxLayout()
        self.picker_title_lbl = QLabel()
        self.picker_title_lbl.setObjectName("DrawerTitle")
        self.picker_done_btn = QPushButton()
        self.picker_done_btn.setObjectName("ConfirmBtn")
        self.picker_done_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.picker_done_btn.clicked.connect(self._on_close_picker)
        pd_top.addWidget(self.picker_title_lbl)
        pd_top.addStretch(1)
        pd_top.addWidget(self.picker_done_btn)
        pd_lay.addLayout(pd_top)

        dots_grid = QGridLayout()
        dots_grid.setSpacing(5)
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
        root.addWidget(self.picker_drawer)

        # 3A. 彩色透卡模式：C3 2列一体式滑块 + 轻盈方格开关（含可调白色分割线，全程零 px）
        self.stripes_box = QWidget()
        sb_lay = QVBoxLayout(self.stripes_box)
        sb_lay.setContentsMargins(0, 0, 0, 0)
        sb_lay.setSpacing(7)

        sg = QGridLayout()
        sg.setContentsMargins(0, 0, 0, 0)
        sg.setHorizontalSpacing(7)
        sg.setVerticalSpacing(7)

        self.s_opacity = FillSliderBar(5, 100, 40)
        self.s_opacity.valueChanged.connect(self._on_s_opacity_changed)
        self.s_stripe_h = FillSliderBar(4, 68, 12)
        self.s_stripe_h.valueChanged.connect(self._on_stripe_h_changed)
        self.s_divider = FillSliderBar(0, 5, 1)
        self.s_divider.valueChanged.connect(self._on_divider_changed)
        self.s_stripe_off = FillSliderBar(0, 100, 0)
        self.s_stripe_off.valueChanged.connect(self._on_stripe_off_changed)
        self.s_width = FillSliderBar(20, 100, 100)
        self.s_width.valueChanged.connect(self._on_width_pct_changed)
        self.s_posx = FillSliderBar(0, 100, 50)
        self.s_posx.valueChanged.connect(self._on_posx_pct_changed)
        self.s_topm = FillSliderBar(0, 25, 5)
        self.s_topm.valueChanged.connect(self._on_topm_changed)
        self.s_botm = FillSliderBar(0, 25, 5)
        self.s_botm.valueChanged.connect(self._on_botm_changed)

        self.s_sync_tile = ToggleTile()
        self.s_sync_tile.toggled.connect(self._on_scroll_sync_toggled)
        self.s_dark_tile = ToggleTile()
        self.s_dark_tile.toggled.connect(self._on_dark_toggled)

        sg.addWidget(self.s_opacity, 0, 0)
        sg.addWidget(self.s_stripe_h, 0, 1)
        sg.addWidget(self.s_divider, 1, 0)
        sg.addWidget(self.s_stripe_off, 1, 1)
        sg.addWidget(self.s_width, 2, 0)
        sg.addWidget(self.s_posx, 2, 1)
        sg.addWidget(self.s_topm, 3, 0)
        sg.addWidget(self.s_botm, 3, 1)
        sg.addWidget(self.s_sync_tile, 4, 0)
        sg.addWidget(self.s_dark_tile, 4, 1)
        sb_lay.addLayout(sg)

        self.s_reset_full = QPushButton()
        self.s_reset_full.setObjectName("MiniBtn")
        self.s_reset_full.setFixedHeight(27)
        self.s_reset_full.setCursor(Qt.CursorShape.PointingHandCursor)
        self.s_reset_full.clicked.connect(self._on_reset_full)
        sb_lay.addWidget(self.s_reset_full)
        root.addWidget(self.stripes_box)

        # 3B. 专注视窗模式：C3 2列一体式滑块 + 轻盈方格开关（完整保留顶部/底部留白，全程零 px）
        self.window_box = QWidget()
        wb_lay = QVBoxLayout(self.window_box)
        wb_lay.setContentsMargins(0, 0, 0, 0)
        wb_lay.setSpacing(7)

        wg = QGridLayout()
        wg.setContentsMargins(0, 0, 0, 0)
        wg.setHorizontalSpacing(7)
        wg.setVerticalSpacing(7)

        self.w_opacity = FillSliderBar(5, 100, 40)
        self.w_opacity.valueChanged.connect(self._on_w_opacity_changed)
        self.w_win_h = FillSliderBar(6, 45, 16)
        self.w_win_h.valueChanged.connect(self._on_win_h_changed)
        self.w_width = FillSliderBar(20, 100, 100)
        self.w_width.valueChanged.connect(self._on_width_pct_changed)
        self.w_posx = FillSliderBar(0, 100, 50)
        self.w_posx.valueChanged.connect(self._on_posx_pct_changed)
        self.w_topm = FillSliderBar(0, 25, 5)
        self.w_topm.valueChanged.connect(self._on_topm_changed)
        self.w_botm = FillSliderBar(0, 25, 5)
        self.w_botm.valueChanged.connect(self._on_botm_changed)

        self.w_frost_tile = ToggleTile()
        self.w_frost_tile.toggled.connect(self._on_frost_toggled)
        self.w_clear_tile = ToggleTile()
        self.w_clear_tile.toggled.connect(self._on_clear_toggled)
        self.w_lock_tile = ToggleTile()
        self.w_lock_tile.toggled.connect(self._on_lock_toggled)
        self.w_dark_tile = ToggleTile()
        self.w_dark_tile.toggled.connect(self._on_dark_toggled)

        wg.addWidget(self.w_opacity, 0, 0)
        wg.addWidget(self.w_win_h, 0, 1)
        wg.addWidget(self.w_width, 1, 0)
        wg.addWidget(self.w_posx, 1, 1)
        wg.addWidget(self.w_topm, 2, 0)
        wg.addWidget(self.w_botm, 2, 1)
        wg.addWidget(self.w_frost_tile, 3, 0)
        wg.addWidget(self.w_clear_tile, 3, 1)
        wg.addWidget(self.w_lock_tile, 4, 0)
        wg.addWidget(self.w_dark_tile, 4, 1)
        wb_lay.addLayout(wg)

        w_sub_row = QHBoxLayout()
        w_sub_row.setSpacing(6)
        self.step_up_btn = QPushButton()
        self.step_up_btn.setObjectName("MiniBtn")
        self.step_up_btn.setFixedHeight(27)
        self.step_up_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.step_up_btn.clicked.connect(self._on_step_up)
        self.step_down_btn = QPushButton()
        self.step_down_btn.setObjectName("MiniBtn")
        self.step_down_btn.setFixedHeight(27)
        self.step_down_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.step_down_btn.clicked.connect(self._on_step_down)
        self.w_reset_full_btn = QPushButton()
        self.w_reset_full_btn.setObjectName("MiniBtn")
        self.w_reset_full_btn.setFixedHeight(27)
        self.w_reset_full_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.w_reset_full_btn.clicked.connect(self._on_reset_full)
        w_sub_row.addWidget(self.step_up_btn, 1)
        w_sub_row.addWidget(self.step_down_btn, 1)
        w_sub_row.addWidget(self.w_reset_full_btn, 1)
        wb_lay.addLayout(w_sub_row)
        root.addWidget(self.window_box)

        # 4. 底部极细分隔线 + 收起面板 + 热键提示 + 开发日志
        fline = QFrame()
        fline.setObjectName("FooterLine")
        root.addWidget(fline)

        foot = QHBoxLayout()
        foot.setContentsMargins(0, 0, 0, 0)
        foot.setSpacing(8)
        self.hide_btn = QPushButton()
        self.hide_btn.setObjectName("HideBtn")
        self.hide_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hide_btn.clicked.connect(self.hide)
        self.footer_lbl = QLabel()
        self.footer_lbl.setObjectName("FooterMeta")
        self.log_btn = QPushButton()
        self.log_btn.setObjectName("LogLinkBtn")
        self.log_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.log_btn.clicked.connect(self._on_open_log)

        foot.addWidget(self.hide_btn)
        foot.addStretch(1)
        foot.addWidget(self.footer_lbl)
        foot.addWidget(self.log_btn)
        root.addLayout(foot)

    def _rebuild_palette_combo(self):
        self.pal_combo.blockSignals(True)
        self.pal_combo.clear()
        cur_key = self.cfg.get("paletteKey", "calm")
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

    def _sync_width_labels(self):
        w_pct = max(20, min(100, int(self.cfg.get("widthPct", 100))))
        is_full = w_pct >= 100
        w_tag = self._t("width_full_tag") if is_full else f"{w_pct}%"
        for bar in (self.s_width, self.w_width):
            bar.setText(self._t("width_pct"))
            bar.setRightText(w_tag)
            bar.setValue(w_pct)
        for p_bar in (self.s_posx, self.w_posx):
            p_bar.setText(self._t("pos_x"))
            p_bar.setRightText("")
            p_bar.setValue(int(self.cfg.get("posXPct", 50)))
            p_bar.setEnabled(not is_full)
        self.s_reset_full.setText(self._t("reset_full"))
        self.s_reset_full.setEnabled(not is_full)
        self.w_reset_full_btn.setText(self._t("reset_full"))
        self.w_reset_full_btn.setEnabled(not is_full)

    def sync_ui(self):
        self._syncing = True
        try:
            cfg = self.cfg
            self.setWindowTitle(self._t("panel_title"))
            self.lang_btn.setText(self._t("lang_btn"))

            enabled = bool(cfg.get("enabled", True))
            # 动词直觉：当前已开启 -> 显示「关」（点它即关）；当前已关闭 -> 显示「开」（高亮提示点它即开）
            self.power_btn.setText(self._t("power_off") if enabled else self._t("power_on"))
            self.power_btn.setProperty("activePower", "false" if enabled else "true")
            self.power_btn.style().unpolish(self.power_btn)
            self.power_btn.style().polish(self.power_btn)

            mode = cfg.get("mode", "stripes")
            self.mode_stripes_btn.setText(self._t("mode_stripes"))
            self.mode_window_btn.setText(self._t("mode_window"))
            self.mode_stripes_btn.setChecked(mode != "window")
            self.mode_window_btn.setChecked(mode == "window")

            self.shuffle_btn.setText(self._t("shuffle"))
            self.save_pal_btn.setText(self._t("save_pal"))
            is_custom = str(cfg.get("paletteKey", "")).startswith("custom:")
            self.del_or_reset_btn.setText(self._t("del_pal") if is_custom else self._t("reset_pal"))
            self._rebuild_palette_combo()

            for i in range(5):
                chip = self.color_chips[i]
                chip.hex_color = cfg["colors"][i]
                chip.is_enabled = bool(cfg["enabledFlags"][i])
                chip.is_selected = (self.editing_chip_idx == i)
                chip.update()

            self.save_input.setPlaceholderText(self._t("save_placeholder"))
            self.save_ok_btn.setText(self._t("save_ok"))
            self.save_cancel_btn.setText(self._t("save_cancel"))
            self.save_bar.setVisible(self.save_bar_open)

            self.picker_done_btn.setText(self._t("picker_done"))
            self.picker_drawer.setVisible(self.editing_chip_idx is not None)
            if self.editing_chip_idx is not None:
                cur_hex = cfg["colors"][self.editing_chip_idx].lower()
                self.picker_title_lbl.setText(self._t("picker_title").format(self.editing_chip_idx + 1))
                for dot in self.swatch_dots:
                    dot.is_active = (dot.hex_color.lower() == cur_hex)
                    dot.update()

            self.stripes_box.setVisible(mode != "window")
            self.window_box.setVisible(mode == "window")

            # 同步双模式各自独立浓度（初始化均为 40%，全程零 px）
            s_op = max(5, min(100, int(cfg.get("intensity", 40))))
            w_op = max(5, min(100, int(cfg.get("windowIntensity", 40))))
            self.s_opacity.setText(self._t("opacity"))
            self.s_opacity.setRightText(f"{s_op}%")
            self.s_opacity.setValue(s_op)
            self.w_opacity.setText(self._t("opacity"))
            self.w_opacity.setRightText(f"{w_op}%")
            self.w_opacity.setValue(w_op)

            self.s_stripe_h.setText(self._t("stripe_height"))
            self.s_stripe_h.setRightText("")
            self.s_stripe_h.setValue(int(cfg.get("stripeHeightPct", 12)))

            div_v = max(0, min(5, int(cfg.get("stripeDivider", 1))))
            div_labels = self._t("divider_labels")
            self.s_divider.setText(self._t("stripe_divider"))
            self.s_divider.setRightText(div_labels[div_v] if isinstance(div_labels, list) and div_v < len(div_labels) else "")
            self.s_divider.setValue(div_v)

            self.s_stripe_off.setText(self._t("stripe_offset"))
            self.s_stripe_off.setRightText("")
            self.s_stripe_off.setValue(int(cfg.get("stripeOffsetPct", 0)))

            self.w_win_h.setText(self._t("window_height"))
            self.w_win_h.setRightText("")
            self.w_win_h.setValue(int(cfg.get("windowHeightPct", 16)))

            top_v = int(cfg.get("topMarginPct", 5))
            bot_v = int(cfg.get("bottomMarginPct", 5))
            for tb in (self.s_topm, self.w_topm):
                tb.setText(self._t("top_margin"))
                tb.setRightText("")
                tb.setValue(top_v)
            for bb in (self.s_botm, self.w_botm):
                bb.setText(self._t("bottom_margin"))
                bb.setRightText("")
                bb.setValue(bot_v)

            self._sync_width_labels()

            self.s_sync_tile.setText(self._t("stripe_scroll_sync"))
            self.s_sync_tile.setChecked(bool(cfg.get("stripeScrollSync", True)))

            dark_v = bool(cfg.get("darkMode", False))
            self.s_dark_tile.setText(self._t("dark_mode"))
            self.s_dark_tile.setChecked(dark_v)
            self.w_dark_tile.setText(self._t("dark_mode"))
            self.w_dark_tile.setChecked(dark_v)

            self.w_frost_tile.setText(self._t("window_frosted"))
            self.w_frost_tile.setChecked(bool(cfg.get("windowFrosted", True)))
            self.w_clear_tile.setText(self._t("window_clear"))
            self.w_clear_tile.setChecked(bool(cfg.get("windowClearSlot", True)))

            locked = bool(cfg.get("windowLocked", False))
            self.w_lock_tile.setText(self._t("window_unlock") if locked else self._t("window_lock"))
            self.w_lock_tile.setChecked(locked)
            self.step_up_btn.setText(self._t("step_up"))
            self.step_down_btn.setText(self._t("step_down"))

            self.hide_btn.setText(self._t("hide_panel"))
            self.log_btn.setText(self._t("open_log"))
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
        cur_key = str(self.cfg.get("paletteKey", "calm"))
        if cur_key.startswith("custom:"):
            delete_custom_palette(self.cfg, cur_key.split(":", 1)[1])
        else:
            pal = BUILTIN_PALETTES.get(cur_key, BUILTIN_PALETTES["calm"])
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

    def _on_chip_toggle_flag(self, idx):
        cur = bool(self.cfg["enabledFlags"][idx])
        if cur and sum(1 for f in self.cfg["enabledFlags"] if f) <= 1:
            return
        self.cfg["enabledFlags"][idx] = not cur
        self._sync_active_custom_palette()
        self.color_chips[idx].is_enabled = not cur
        self.color_chips[idx].update()
        self._emit(sync=False)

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

    def _on_s_opacity_changed(self, v):
        if self._syncing:
            return
        iv = max(5, min(100, int(v)))
        self.cfg["intensity"] = iv
        self.s_opacity.setRightText(f"{iv}%")
        self.s_opacity.setValue(iv)
        self._emit(sync=False)

    def _on_w_opacity_changed(self, v):
        if self._syncing:
            return
        iv = max(5, min(100, int(v)))
        self.cfg["windowIntensity"] = iv
        self.w_opacity.setRightText(f"{iv}%")
        self.w_opacity.setValue(iv)
        self._emit(sync=False)

    def _on_dark_toggled(self, checked):
        if self._syncing:
            return
        self.cfg["darkMode"] = bool(checked)
        self.s_dark_tile.setChecked(bool(checked))
        self.w_dark_tile.setChecked(bool(checked))
        self._emit(sync=False)

    def _on_stripe_h_changed(self, v):
        if self._syncing:
            return
        self.cfg["stripeHeightPct"] = max(4, min(68, int(v)))
        self._emit(sync=False)

    def _on_divider_changed(self, v):
        if self._syncing:
            return
        dv = max(0, min(5, int(v)))
        self.cfg["stripeDivider"] = dv
        div_labels = self._t("divider_labels")
        self.s_divider.setRightText(div_labels[dv] if isinstance(div_labels, list) and dv < len(div_labels) else "")
        self._emit(sync=False)

    def _on_stripe_off_changed(self, v):
        if self._syncing:
            return
        self.cfg["stripeOffsetPct"] = max(0, min(100, int(v)))
        self._emit(sync=False)

    def _on_scroll_sync_toggled(self, checked):
        if self._syncing:
            return
        self.cfg["stripeScrollSync"] = bool(checked)
        self._emit(sync=False)

    def _on_win_h_changed(self, v):
        if self._syncing:
            return
        self.cfg["windowHeightPct"] = max(6, min(45, int(v)))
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

    def _on_lock_toggled(self, checked):
        if self._syncing:
            return
        self.cfg["windowLocked"] = bool(checked)
        self.w_lock_tile.setText(self._t("window_unlock") if checked else self._t("window_lock"))
        self._emit(sync=False)

    def _on_step_up(self):
        self.cfg["windowLocked"] = True
        self.cfg["windowY"] = max(40.0, float(self.cfg.get("windowY", 360)) - 36.0)
        self._emit()

    def _on_step_down(self):
        self.cfg["windowLocked"] = True
        self.cfg["windowY"] = float(self.cfg.get("windowY", 360)) + 36.0
        self._emit()

    def _on_reset_full(self):
        self.cfg["widthPct"] = 100
        self.cfg["posXPct"] = 50
        self._emit()

    def _on_width_pct_changed(self, v):
        if self._syncing:
            return
        self.cfg["widthPct"] = max(20, min(100, int(v)))
        self._sync_width_labels()
        self._emit(sync=False)

    def _on_posx_pct_changed(self, v):
        if self._syncing:
            return
        self.cfg["posXPct"] = max(0, min(100, int(v)))
        for p_bar in (self.s_posx, self.w_posx):
            p_bar.setValue(self.cfg["posXPct"])
        self._emit(sync=False)

    def _on_topm_changed(self, v):
        if self._syncing:
            return
        tv = max(0, min(25, int(v)))
        self.cfg["topMarginPct"] = tv
        for tb in (self.s_topm, self.w_topm):
            tb.setValue(tv)
        self._emit(sync=False)

    def _on_botm_changed(self, v):
        if self._syncing:
            return
        bv = max(0, min(25, int(v)))
        self.cfg["bottomMarginPct"] = bv
        for bb in (self.s_botm, self.w_botm):
            bb.setValue(bv)
        self._emit(sync=False)

    def _on_open_log(self):
        if self.on_open_log:
            self.on_open_log()
