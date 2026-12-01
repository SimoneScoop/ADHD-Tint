# -*- coding: utf-8 -*-
"""ADHD-Tint Windows 悬浮控制面板（PySide6 现代极简 UI + 内联选色抽屉 + 内联收藏条）。"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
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
    hex_to_rgb255,
    hue_to_hex,
    shuffle_active_colors,
)
from win32_api import exclude_window_from_capture

PANEL_QSS = """
QWidget#PanelRoot {
    background-color: #f6f7f9;
    color: #18181b;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 12px;
}
QLabel.SectionTitle {
    font-weight: 700;
    font-size: 12px;
    color: #18181b;
    margin-top: 2px;
}
QLabel.ValueBadge {
    font-weight: 700;
    font-size: 11px;
    color: #52525b;
}
QLabel.FooterTip {
    font-size: 11px;
    color: #71717a;
}
QPushButton {
    background-color: #ffffff;
    border: 1px solid #d4d4d8;
    border-radius: 7px;
    padding: 5px 10px;
    color: #18181b;
    font-size: 12px;
}
QPushButton:hover {
    background-color: #f4f4f5;
    border-color: #a1a1aa;
}
QPushButton:pressed {
    background-color: #e4e4e7;
}
QPushButton:checked {
    background-color: #18181b;
    border-color: #18181b;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#PrimaryBtn {
    background-color: #18181b;
    border: 1px solid #18181b;
    color: #ffffff;
    font-weight: 600;
    padding: 7px 12px;
}
QPushButton#PrimaryBtn:hover {
    background-color: #27272a;
}
QComboBox {
    background-color: #ffffff;
    border: 1px solid #d4d4d8;
    border-radius: 7px;
    padding: 4px 8px;
    min-height: 20px;
}
QLineEdit {
    background-color: #ffffff;
    border: 1px solid #d4d4d8;
    border-radius: 6px;
    padding: 4px 8px;
}
QLineEdit:focus {
    border-color: #2563eb;
}
QFrame#InlineCard {
    background-color: #eceef2;
    border: 1px solid #d4d4d8;
    border-radius: 9px;
}
QCheckBox {
    spacing: 6px;
    color: #18181b;
}
QSlider::groove:horizontal {
    height: 4px;
    background: #d4d4d8;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: #2563eb;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #ffffff;
    border: 1.5px solid #2563eb;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}
"""


class ColorChipButton(QWidget):
    """圆角扁平色块按钮：点击展开内联极简选色抽屉。"""

    clicked = Signal(int)

    def __init__(self, index):
        super().__init__()
        self.index = index
        self.hex_color = "#2563eb"
        self.is_enabled = True
        self.is_selected = False
        self.setFixedHeight(28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r, g, b = hex_to_rgb255(self.hex_color)
        alpha = 255 if self.is_enabled else 76
        rect = self.rect().adjusted(2, 2, -2, -2)

        painter.setBrush(QColor(r, g, b, alpha))
        if self.is_selected:
            painter.setPen(QPen(QColor(24, 24, 27), 2.2))
        else:
            painter.setPen(QPen(QColor(0, 0, 0, 36), 1.0))
        painter.drawRoundedRect(rect, 7, 7)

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
        self.setFixedSize(26, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r, g, b = hex_to_rgb255(self.hex_color)
        rect = self.rect().adjusted(2, 2, -2, -2)
        painter.setBrush(QColor(r, g, b))
        if self.is_active:
            painter.setPen(QPen(QColor(255, 255, 255), 2.0))
            painter.drawRoundedRect(rect, 6, 6)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(24, 24, 27), 1.5))
            painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 7, 7)
        else:
            painter.setPen(QPen(QColor(0, 0, 0, 32), 1.0))
            painter.drawRoundedRect(rect, 6, 6)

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
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = self.width()
        h = self.height()
        bar_h = 12
        bar_y = (h - bar_h) // 2

        grad = QLinearGradient(0, 0, w, 0)
        stops = [
            (0.00, QColor(255, 64, 64)),
            (0.17, QColor(250, 184, 30)),
            (0.33, QColor(56, 214, 92)),
            (0.50, QColor(15, 194, 220)),
            (0.67, QColor(61, 122, 245)),
            (0.83, QColor(173, 87, 242)),
            (1.00, QColor(245, 66, 143)),
        ]
        for pos, col in stops:
            grad.setColorAt(pos, col)

        painter.setBrush(grad)
        painter.setPen(QPen(QColor(0, 0, 0, 32), 1.0))
        painter.drawRoundedRect(0, bar_y, w - 1, bar_h, bar_h / 2.0, bar_h / 2.0)

        if self.thumb_pos is not None:
            tx = max(7, min(w - 7, int(round(self.thumb_pos * w))))
            painter.setBrush(QColor(255, 255, 255))
            painter.setPen(QPen(QColor(0, 0, 0, 95), 1.3))
            painter.drawEllipse(tx - 6, (h - 12) // 2, 12, 12)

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
    """永远置顶、支持内联选色与收藏配色的现代悬浮控制面板。"""

    def __init__(self, cfg, on_change):
        super().__init__()
        self.cfg = cfg
        self.on_change = on_change
        self.editing_chip_idx = None
        self.save_bar_open = False
        self._syncing = False

        self.setObjectName("PanelRoot")
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowCloseButtonHint
            | Qt.WindowType.WindowTitleHint
        )
        self.setFixedWidth(388)
        self.setStyleSheet(PANEL_QSS)
        self._build_ui()
        self.sync_ui()

    def showEvent(self, event):
        super().showEvent(event)
        # 确保控制面板截屏排己，不干扰底层视觉同步
        exclude_window_from_capture(int(self.winId()))

    def closeEvent(self, event):
        # 点击右上角 X 仅隐藏面板，保持托盘常驻与透卡运行
        event.ignore()
        self.hide()

    def _t(self, key):
        lang = self.cfg.get("lang", "zh")
        return I18N.get(lang, I18N["zh"]).get(key, key)

    def _make_slider_block(self, min_v, max_v, on_val):
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(3)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel()
        val = QLabel()
        val.setProperty("class", "ValueBadge")
        val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(lbl)
        top.addStretch(1)
        top.addWidget(val)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(min_v, max_v)
        slider.valueChanged.connect(on_val)

        lay.addLayout(top)
        lay.addWidget(slider)
        return box, lbl, val, slider

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(9)

        # 1. 顶部：总开关 + 中英切换
        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        self.toggle_btn = QPushButton()
        self.toggle_btn.clicked.connect(self._on_toggle_enabled)
        self.lang_btn = QPushButton()
        self.lang_btn.setFixedWidth(56)
        self.lang_btn.clicked.connect(self._on_toggle_lang)
        top_row.addWidget(self.toggle_btn, 1)
        top_row.addWidget(self.lang_btn)
        root.addLayout(top_row)

        # 2. 模式二选一
        self.mode_lbl = QLabel()
        self.mode_lbl.setProperty("class", "SectionTitle")
        root.addWidget(self.mode_lbl)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        self.mode_group = QButtonGroup(self)
        self.mode_stripes_btn = QPushButton()
        self.mode_stripes_btn.setCheckable(True)
        self.mode_window_btn = QPushButton()
        self.mode_window_btn.setCheckable(True)
        self.mode_group.addButton(self.mode_stripes_btn, 0)
        self.mode_group.addButton(self.mode_window_btn, 1)
        self.mode_group.idClicked.connect(self._on_mode_changed)
        mode_row.addWidget(self.mode_stripes_btn, 1)
        mode_row.addWidget(self.mode_window_btn, 1)
        root.addLayout(mode_row)

        # 3. 配色栏
        self.pal_lbl = QLabel()
        self.pal_lbl.setProperty("class", "SectionTitle")
        root.addWidget(self.pal_lbl)

        pal_row = QHBoxLayout()
        pal_row.setSpacing(5)
        self.pal_combo = QComboBox()
        self.pal_combo.currentIndexChanged.connect(self._on_palette_changed)
        self.shuffle_btn = QPushButton()
        self.shuffle_btn.clicked.connect(self._on_shuffle)
        self.save_pal_btn = QPushButton()
        self.save_pal_btn.clicked.connect(self._on_toggle_save_bar)
        self.del_or_reset_btn = QPushButton()
        self.del_or_reset_btn.clicked.connect(self._on_del_or_reset)
        pal_row.addWidget(self.pal_combo, 1)
        pal_row.addWidget(self.shuffle_btn)
        pal_row.addWidget(self.save_pal_btn)
        pal_row.addWidget(self.del_or_reset_btn)
        root.addLayout(pal_row)

        # 4. 5 个圆角色块 + 启用复选框
        chips_grid = QGridLayout()
        chips_grid.setContentsMargins(0, 2, 0, 2)
        chips_grid.setHorizontalSpacing(8)
        chips_grid.setVerticalSpacing(4)
        self.color_chips = []
        self.color_checks = []
        for i in range(5):
            chip = ColorChipButton(i)
            chip.clicked.connect(self._on_chip_clicked)
            cb = QCheckBox()
            cb.toggled.connect(lambda checked, idx=i: self._on_flag_toggled(idx, checked))
            chips_grid.addWidget(chip, 0, i)
            chips_grid.addWidget(cb, 1, i, Qt.AlignmentFlag.AlignHCenter)
            self.color_chips.append(chip)
            self.color_checks.append(cb)
        root.addLayout(chips_grid)

        # 动态区 A：内联收藏输入条
        self.save_bar = QFrame()
        self.save_bar.setObjectName("InlineCard")
        sb_lay = QHBoxLayout(self.save_bar)
        sb_lay.setContentsMargins(8, 7, 8, 7)
        sb_lay.setSpacing(6)
        self.save_input = QLineEdit()
        self.save_input.returnPressed.connect(self._on_confirm_save)
        self.save_ok_btn = QPushButton()
        self.save_ok_btn.clicked.connect(self._on_confirm_save)
        self.save_cancel_btn = QPushButton()
        self.save_cancel_btn.clicked.connect(self._on_cancel_save)
        sb_lay.addWidget(self.save_input, 1)
        sb_lay.addWidget(self.save_ok_btn)
        sb_lay.addWidget(self.save_cancel_btn)
        self.save_bar.hide()
        root.addWidget(self.save_bar)

        # 动态区 B：内联极简选色抽屉（14 色豆 + 彩虹滑条）
        self.picker_drawer = QFrame()
        self.picker_drawer.setObjectName("InlineCard")
        pd_lay = QVBoxLayout(self.picker_drawer)
        pd_lay.setContentsMargins(10, 8, 10, 8)
        pd_lay.setSpacing(7)

        pd_top = QHBoxLayout()
        self.picker_title_lbl = QLabel()
        self.picker_title_lbl.setProperty("class", "SectionTitle")
        self.picker_done_btn = QPushButton()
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
        root.addWidget(self.picker_drawer)

        # 5. 浓度 + 深色屏幕适配
        op_box, self.opacity_lbl, self.opacity_val, self.opacity_slider = self._make_slider_block(
            4, 45, self._on_opacity_changed
        )
        root.addWidget(op_box)

        self.dark_cb = QCheckBox()
        self.dark_cb.toggled.connect(self._on_dark_toggled)
        root.addWidget(self.dark_cb)

        # 6A. 彩色透卡专属容器
        self.stripes_box = QWidget()
        st_lay = QVBoxLayout(self.stripes_box)
        st_lay.setContentsMargins(0, 0, 0, 0)
        st_lay.setSpacing(8)
        sh_box, self.stripe_h_lbl, self.stripe_h_val, self.stripe_h_slider = self._make_slider_block(
            32, 360, self._on_stripe_h_changed
        )
        so_box, self.stripe_off_lbl, self.stripe_off_val, self.stripe_off_slider = self._make_slider_block(
            0, 360, self._on_stripe_off_changed
        )
        self.stripe_sync_cb = QCheckBox()
        self.stripe_sync_cb.toggled.connect(self._on_scroll_sync_toggled)
        st_lay.addWidget(sh_box)
        st_lay.addWidget(so_box)
        st_lay.addWidget(self.stripe_sync_cb)
        root.addWidget(self.stripes_box)

        # 6B. 专注视窗专属容器
        self.window_box = QWidget()
        wn_lay = QVBoxLayout(self.window_box)
        wn_lay.setContentsMargins(0, 0, 0, 0)
        wn_lay.setSpacing(7)
        wh_box, self.win_h_lbl, self.win_h_val, self.win_h_slider = self._make_slider_block(
            50, 420, self._on_win_h_changed
        )
        self.win_frost_cb = QCheckBox()
        self.win_frost_cb.toggled.connect(self._on_frost_toggled)
        self.win_clear_cb = QCheckBox()
        self.win_clear_cb.toggled.connect(self._on_clear_toggled)

        lock_row = QHBoxLayout()
        lock_row.setSpacing(6)
        self.win_lock_btn = QPushButton()
        self.win_lock_btn.clicked.connect(self._on_toggle_lock)
        self.step_up_btn = QPushButton()
        self.step_up_btn.clicked.connect(self._on_step_up)
        self.step_down_btn = QPushButton()
        self.step_down_btn.clicked.connect(self._on_step_down)
        lock_row.addWidget(self.win_lock_btn, 2)
        lock_row.addWidget(self.step_up_btn, 1)
        lock_row.addWidget(self.step_down_btn, 1)

        wn_lay.addWidget(wh_box)
        wn_lay.addWidget(self.win_frost_cb)
        wn_lay.addWidget(self.win_clear_cb)
        wn_lay.addLayout(lock_row)
        root.addWidget(self.window_box)

        # 7. 覆盖区域与版面微调
        self.scope_lbl = QLabel()
        self.scope_lbl.setProperty("class", "SectionTitle")
        root.addWidget(self.scope_lbl)

        scope_row = QHBoxLayout()
        scope_row.setSpacing(6)
        self.scope_group = QButtonGroup(self)
        self.scope_center_btn = QPushButton()
        self.scope_center_btn.setCheckable(True)
        self.scope_full_btn = QPushButton()
        self.scope_full_btn.setCheckable(True)
        self.scope_group.addButton(self.scope_center_btn, 0)
        self.scope_group.addButton(self.scope_full_btn, 1)
        self.scope_group.idClicked.connect(self._on_scope_changed)
        scope_row.addWidget(self.scope_center_btn, 1)
        scope_row.addWidget(self.scope_full_btn, 1)
        root.addLayout(scope_row)

        w_box, self.width_lbl, self.width_val, self.width_slider = self._make_slider_block(
            480, 2200, self._on_width_changed
        )
        ox_box, self.offx_lbl, self.offx_val, self.offx_slider = self._make_slider_block(
            -500, 500, self._on_offx_changed
        )
        tm_box, self.topm_lbl, self.topm_val, self.topm_slider = self._make_slider_block(
            0, 240, self._on_topm_changed
        )
        root.addWidget(w_box)
        root.addWidget(ox_box)
        root.addWidget(tm_box)

        # 8. 底部按钮与提示
        self.hide_btn = QPushButton()
        self.hide_btn.setObjectName("PrimaryBtn")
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
            self.setWindowTitle(self._t("panel_title"))
            self.lang_btn.setText(self._t("lang_btn"))

            enabled = bool(cfg.get("enabled", True))
            self.toggle_btn.setText(
                ("● " + self._t("toggle_off")) if enabled else ("○ " + self._t("toggle_on"))
            )

            self.mode_lbl.setText(self._t("mode_label"))
            self.mode_stripes_btn.setText(self._t("mode_stripes"))
            self.mode_window_btn.setText(self._t("mode_window"))
            mode = cfg.get("mode", "stripes")
            self.mode_stripes_btn.setChecked(mode != "window")
            self.mode_window_btn.setChecked(mode == "window")

            self.pal_lbl.setText(self._t("palette_label"))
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

            self.hide_btn.setText(self._t("hide_panel"))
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
