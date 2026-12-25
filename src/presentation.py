"""LHF · 2026-12-25 · 拾光的桌面控件、配色和素材清单。"""
from datetime import datetime

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSize, Qt, Signal
from PySide6.QtGui import QActionGroup, QColor
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QMenu,
                               QPushButton, QSizePolicy, QToolButton)

from artwork import icon
from catalog import PHOTO, LIVE, VIDEO, EDIT, CHECK, Item

ALL, REPEATS = "全部素材", "重复素材"
PALETTE = {ALL: "#076b5d", PHOTO: "#246099", LIVE: "#006f5a", VIDEO: "#6b52ab",
           EDIT: "#546276", CHECK: "#a3560e", REPEATS: "#875167"}
TINT = {ALL: "#e2f5ef", PHOTO: "#e8f2ff", LIVE: "#def6ed", VIDEO: "#f1ecfc",
        EDIT: "#edf1f6", CHECK: "#fff1dc", REPEATS: "#faedf1"}
GLYPHS = {ALL: "all", PHOTO: "photo", LIVE: "live", VIDEO: "video",
          EDIT: "edit", CHECK: "check", REPEATS: "copy"}
STYLE = """
QWidget {font-family:"Microsoft YaHei UI"; font-size:13px; color:#23313d;}
QMainWindow, QWidget#root, QDialog {background:#f3f6f8;}
QFrame#header, QFrame#footer, QFrame#center {background:white; border:none;}
QFrame#header {border-bottom:1px solid #e1e7ea;}
QFrame#footer {border-top:1px solid #dee6e9;}
QFrame#panel, QFrame#importPanel {background:white; border:1px solid #dfe6e9; border-radius:12px;}
QFrame#importPanel {border-radius:18px;}
QFrame#rail {background:#f7f9fa; border-right:1px solid #e0e6ea;}
QFrame#inspector {background:#fafbfc; border-left:1px solid #e3e9ec;}
QFrame#switch {background:#eef2f4; border-radius:9px;}
QFrame#notice {background:#eaf5f1; border-radius:8px;}
QFrame#rule {background:#e7ecef; border:0;}
QFrame#selection {background:#eaf2ff; border-radius:7px;}
QSplitter::handle {background:white;}
QSplitter::handle:hover {background:#b7dcd5;}
QAbstractScrollArea {background:transparent; border:none;}
QLabel {background:transparent; border:none;}
QLabel#brand {font-size:19px; font-weight:700; color:#172d30;}
QLabel#wordmark {font-family:"Segoe UI"; font-size:15px; font-weight:600; color:#75838e;}
QLabel#secondary, QLabel#eyebrow {font-size:12px; color:#62727f;}
QLabel#eyebrow {font-weight:600;}
QLabel#section {font-size:15px; font-weight:600; color:#182d39;}
QLabel#count {font-size:12px; color:#607482;}
QLabel#accent {font-size:13px; font-weight:600; color:#076855;}
QLabel#caution {font-size:12px; font-weight:600; color:#a64b12;}
QLabel#hero {font-size:24px; font-weight:700; color:#142d36;}
QLabel#heading {font-size:20px; font-weight:700; color:#172e38;}
QLabel#subhead {font-size:13px; color:#586e79;}
QLabel#format {font-family:"Segoe UI"; font-size:12px; font-weight:600; color:#547b79;}
QLabel#field {font-size:13px; font-weight:600; color:#344952;}
QPushButton {padding:0 12px; border-radius:7px; background:white; border:1px solid #d8e1e5;
    min-height:32px; color:#344a56;}
QPushButton:hover {background:#f5f9fa; border-color:#9ab7bb;}
QPushButton:pressed {background:#e1eeeb;}
QPushButton:disabled {color:#91a1ac; background:#f6f8f9; border-color:#e6ecec;}
QPushButton#primary,QPushButton#move {background:#087767; color:white; font-weight:600;
    padding:0 19px; min-height:38px; border:1px solid #087767; border-radius:8px;}
QPushButton#primary:hover {background:#056455;}
QPushButton#primary:pressed {background:#064f46;}
QPushButton#move {background:#ae4a0e; border-color:#ae4a0e;}
QPushButton#move:hover {background:#923b07;}
QPushButton#primary:disabled,QPushButton#move:disabled {color:white; background:#99b9b4; border-color:#99b9b4;}
QPushButton#dropZone {padding:0; background:#e8f5f1; border:1px solid #e8f5f1; border-radius:12px;}
QPushButton#dropZone:hover {background:#e0f3ed; border:1px dashed #60ad9e;}
QPushButton#dropZone[hovered="true"] {background:#d6f4e9; border:2px dashed #148a75;}
QPushButton#tab {padding:0; min-height:38px; border:1px solid transparent; background:transparent;}
QPushButton#tab:hover {background:#edf1f3;}
QPushButton#tab:checked {background:#daefe9;}
QPushButton#tab:checked QLabel {color:#075e50; font-weight:600;}
QPushButton#link,QPushButton#tool {border:1px solid transparent; padding:0 8px; color:#405662;
   background:transparent; min-height:29px;}
QPushButton#link {font-size:12px; color:#08725e;}
QPushButton#link:hover,QPushButton#tool:hover {background:#edf4f4;}
QPushButton#tool:checked {background:#e4f3ee; color:#056553;}
QPushButton#link:disabled,QPushButton#tool:disabled {color:#95a5a9;}
QFrame#selection QLabel, QFrame#selection QPushButton {color:#2458a0; font-weight:600; font-size:12px;}
QFrame#selection QPushButton:hover {background:#d7e7fd;}
QFrame#selection QPushButton:disabled {color:#8394a9;}
QPushButton#segment,QPushButton#moveSegment {border:1px solid transparent; padding:0 6px;
    min-height:30px; color:#536974; background:transparent; border-radius:7px;}
QPushButton#segment:hover,QPushButton#moveSegment:hover {background:#e2eae9;}
QPushButton#segment:checked {color:#026654; background:white; border-color:#dce6e5; font-weight:600;}
QPushButton#moveSegment:checked {color:#a44007; background:#ffefde; border-color:#f4d7b5; font-weight:600;}
QPushButton:focus, QPushButton#tab:focus, QPushButton#segment:focus,
QPushButton#moveSegment:focus, QPushButton#dropZone:focus {border:1px solid #50a695;}
QPushButton#primary:focus,QPushButton#move:focus {border:2px solid #224f48;}
QToolButton#choice {padding:0 18px 0 7px; background:#f4f7f9; border:1px solid transparent;
    min-height:30px; border-radius:7px; color:#36505b;}
QToolButton#choice:hover, QToolButton#choice:pressed {background:#e8eeef;}
QToolButton#choice:focus {border-color:#70b3a5;}
QToolButton#choice::menu-indicator {subcontrol-origin:padding; subcontrol-position:right center; right:5px;}
QMenu {background:white; border:1px solid #d8e3e3;
    selection-color:#044e40; selection-background-color:#e2f4ee; padding:4px;}
QMenu::item {padding:8px 28px 8px 12px; border-radius:5px;}
QMenu#viewChoices::item {padding:8px 24px 8px 30px;}
QMenu::item:selected {background:#e4f3ef; color:#06594e;}
QMenu::item:disabled {color:#91a3a4;}
QMenu::separator {height:1px; background:#e5eceb; margin:4px 8px;}
QLineEdit {padding:0 9px; min-height:33px; border:1px solid #d8e2e6; border-radius:7px;
    selection-background-color:#147c69; background:white; placeholder-text-color:#7e909a;}
QLineEdit#search {background:#f4f7f9; border-color:#edf1f3;}
QLineEdit#search:focus {background:white; border-color:#58a899;}
QLineEdit:focus {border-color:#2c9785;background:white;}
QLineEdit:disabled {color:#829599;}
QListView, QTableView {background:white; border:none; outline:none;
    selection-background-color:#e7f0ff; selection-color:#193a62;}
QTableView::item {padding:0 6px; border:none; border-bottom:1px solid #eff3f4;}
QTableView::item:hover {background:#f3f8f8;}
QTableView::item:selected {background:#e5f0ff;}
QHeaderView::section {background:#f3f6f7; color:#556b72; font-size:12px;
    padding:8px 6px; border:none; border-bottom:1px solid #e6edef;}
QHeaderView::section:hover {background:#e8f0f0;}
QScrollBar:vertical {width:10px; background:transparent;}
QScrollBar:horizontal {height:10px; background:transparent;}
QScrollBar::handle {background:#c7d5d6; min-height:26px; min-width:26px; border-radius:4px;}
QScrollBar::handle:hover {background:#9caaad;}
QScrollBar::handle:disabled {background:transparent;}
QScrollBar::add-line, QScrollBar::sub-line {width:0; height:0;}
QProgressBar {background:#e3edeb; border:none; border-radius:3px; max-height:6px;}
QProgressBar::chunk {background:#118772; border-radius:3px;}
QDialog#lightbox {background:#122029;}
QDialog#lightbox QLabel#section {color:#f4f8f9;}
QDialog#lightbox QLabel#secondary {color:#bbccd4;}
QDialog#lightbox QPushButton#tool {color:#edf4f7;}
QDialog#lightbox QPushButton#tool:hover {background:#2b424e;}
QToolTip {color:white; background:#173d39; padding:5px; border:none;}
"""


def frame(name="panel"):
    widget = QFrame()
    widget.setObjectName(name)
    return widget


def label(text="", style="", wrap=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(style)
    widget.setWordWrap(wrap)
    widget.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
    return widget


def button(name, action, style="", glyph="", color="#405e62"):
    widget = QPushButton(name)
    widget.setObjectName(style)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    if glyph:
        widget.setIcon(icon(glyph, color))
        widget.setIconSize(QSize(17, 17))
    widget.clicked.connect(lambda checked=False: action())
    return widget


def icon_button(glyph, tip, action):
    widget = button("", action, "tool", glyph)
    widget.setFixedWidth(36)
    widget.setToolTip(tip)
    widget.setAccessibleName(tip)
    return widget


def rule():
    line = QFrame()
    line.setObjectName("rule")
    line.setFixedHeight(1)
    return line


class MenuChoice(QToolButton):
    """工具栏保留当前选择，菜单的显示、勾选和键盘导航交给 Qt。"""
    currentIndexChanged = Signal()

    def __init__(self, names, glyphs, current):
        super().__init__()
        self.setObjectName("choice")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setIconSize(QSize(16, 16))
        self.setMinimumWidth(108)
        self.glyphs = glyphs
        self.options = QMenu(self)
        self.options.setObjectName("viewChoices")
        self.choices = QActionGroup(self)
        self.choices.setExclusive(True)
        for index, caption in enumerate(names):
            action = self.options.addAction(caption)
            action.setData(index)
            action.setCheckable(True)
            self.choices.addAction(action)
        self.setMenu(self.options)
        self.choices.triggered.connect(lambda action: self.setCurrentIndex(action.data()))
        self.index = -1
        self.setCurrentIndex(names.index(current) if current in names else 0)

    def currentIndex(self):
        return self.index

    def currentText(self):
        return self.text()

    def setCurrentIndex(self, index):
        if index == self.index:
            return
        action = self.choices.actions()[index]
        action.setChecked(True)
        self.index = index
        self.setText(action.text())
        self.setIcon(icon(self.glyphs if isinstance(self.glyphs, str) else self.glyphs[index]))
        self.currentIndexChanged.emit()


class OptionSwitch(QFrame):
    """互斥选项常驻表单，原件移走时提供额外的警示色。"""
    currentIndexChanged = Signal()

    def __init__(self, title, choices, initial):
        super().__init__()
        self.setObjectName("switch")
        self.setAccessibleName(title)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        row = QHBoxLayout(self)
        row.setContentsMargins(3, 3, 3, 3)
        row.setSpacing(2)
        for index, (caption, glyph, hint) in enumerate(choices):
            entry = QPushButton(caption)
            entry.setCheckable(True)
            entry.setCursor(Qt.CursorShape.PointingHandCursor)
            entry.setAccessibleName(f"{title}，{caption}")
            entry.setToolTip(hint)
            entry.setIcon(icon(glyph, "#a64b12" if glyph == "move" else "#087363"))
            entry.setObjectName("moveSegment" if glyph == "move" else "segment")
            self.group.addButton(entry, index)
            row.addWidget(entry, 1)
        self.group.button(initial).setChecked(True)
        self.group.idClicked.connect(lambda _id: self.currentIndexChanged.emit())

    def currentIndex(self):
        return self.group.checkedId()


class Category(QPushButton):
    """固定图标和数字的位置，让大批量素材的数量仍然对齐。"""
    def __init__(self, name):
        super().__init__()
        self.setObjectName("tab")
        self.setAccessibleName(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setCheckable(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 10, 0)
        layout.setSpacing(9)
        graphic = label()
        graphic.setPixmap(icon(GLYPHS[name], PALETTE[name]).pixmap(18, 18))
        self.amount = label("0", "count")
        for child in (graphic, label(name), self.amount):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            if child is self.amount:
                layout.addStretch()
            layout.addWidget(child)


def human(total: int) -> str:
    size = float(total)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:,.1f} {unit}" if unit != "B" else f"{total} B"
        size /= 1024


def display_date(item: Item):
    first = item.files[0]
    return first.taken[:16] if first.taken and first.day == item.day else item.day


def file_type(item: Item):
    return " + ".join(f.ext[1:].upper() for f in item.files)


def modified(item: Item):
    return max(f.modified for f in item.files)


class Table(QAbstractTableModel):
    """只绘制当前可见的行，过滤不改变源清单中的选择。"""
    changed = Signal()
    headers = ("", "名称", "分类", "拍摄时间", "大小", "类型", "时长", "修改时间")

    def __init__(self):
        super().__init__()
        self.items: list[Item] = []

    def replace(self, items):
        self.beginResetModel()
        self.items = items
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.items)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.headers[section]
        return None

    def flags(self, index):
        flags = Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled
        if index.isValid() and index.column() == 0 and not self.items[index.row()].duplicate:
            flags |= Qt.ItemFlag.ItemIsUserCheckable
        return flags

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row, col = self.items[index.row()], index.column()
        kind = REPEATS if row.duplicate else row.category
        if role == Qt.ItemDataRole.DisplayRole:
            if col == 1:
                return row.title
            if col == 2:
                return kind
            if col == 3:
                return display_date(row)
            if col == 4:
                return human(row.size)
            if col == 5:
                return file_type(row)
            if col == 6 and row.video and row.video.seconds:
                return f"{row.video.seconds:,.1f} 秒"
            if col == 7:
                return datetime.fromtimestamp(modified(row) / 1e9).strftime("%Y-%m-%d %H:%M")
        if role == Qt.ItemDataRole.ToolTipRole:
            return "\n".join([*(str(f.path) for f in row.files), row.duplicate or row.reason])
        if role == Qt.ItemDataRole.CheckStateRole and col == 0:
            return Qt.CheckState.Checked if row.checked else Qt.CheckState.Unchecked
        if role == Qt.ItemDataRole.ForegroundRole:
            if col == 2:
                return QColor(PALETTE[kind])
            if col > 2 or row.duplicate:
                return QColor("#66787d")
        if role == Qt.ItemDataRole.TextAlignmentRole and col == 4:
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        return None

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):
        if not index.isValid() or index.column() or role != Qt.ItemDataRole.CheckStateRole:
            return False
        item = self.items[index.row()]
        if item.duplicate:
            return False
        item.checked = value in (Qt.CheckState.Checked, Qt.CheckState.Checked.value)
        self.dataChanged.emit(index, index.siblingAtColumn(1), [role])
        self.changed.emit()
        return True
