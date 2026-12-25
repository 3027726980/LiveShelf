"""LHF · 2026-12-25 · 文件浏览、排序、框选和操作菜单。"""
from __future__ import annotations

import re
from itertools import groupby

from PySide6.QtCore import (QEvent, QItemSelection, QItemSelectionModel, QRect, QRectF,
                            QSize, Qt, QTimer, Signal)
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView,
                               QListView, QMenu, QStackedWidget, QStyle, QStyledItemDelegate,
                               QTableView, QVBoxLayout, QWidget)

from catalog import CHECK, Item
from artwork import icon
from presentation import (GLYPHS, PALETTE, REPEATS, TINT, MenuChoice, Table, button,
                          file_type, human, icon_button, modified)
from preview import Thumbnails

DETAILS, COMPACT = "详细信息", "列表"
GRID_WIDTHS = {"中等图标": 130, "大图标": 180, "超大图标": 242}
SORT_FIELDS = ("名称", "分类", "拍摄时间", "大小", "类型", "时长", "修改时间")
SELECT = QItemSelectionModel.SelectionFlag


def name_key(text):
    """让 IMG_2 排在 IMG_10 前面。"""
    return tuple(int(p) if p.isascii() and p.isdecimal() else p.casefold()
                 for p in re.split(r"([0-9]+)", text))


def sort_key(item: Item, field: str):
    if field == "名称":
        return name_key(item.title)
    if field == "拍摄时间":
        main = item.files[0]
        return main.taken if main.taken and main.day == item.day else item.day
    if field == "分类":
        return REPEATS if item.duplicate else item.category
    if field == "类型":
        return file_type(item)
    if field == "修改时间":
        return modified(item)
    if field == "时长":
        return item.video.seconds if item.video and item.video.seconds else -1
    return item.size



def draw_check(painter, rect, state, muted=False):
    """蓝色表示浏览选中，绿勾表示归档；部分勾选用短横线。"""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#077463" if state else "#c9d6d7" if muted else "#91a5ae"), 1))
    painter.setBrush(QColor("#087766" if state else "#eef1f2" if muted else "#ffffff"))
    painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 4, 4)
    if state:
        painter.setPen(QPen(QColor("white"), 2))
        x, y = rect.x(), rect.y()
        if state == 2:
            painter.drawLine(x+4, y+9, x+8, y+13)
            painter.drawLine(x+8, y+13, x+14, y+6)
        else:
            painter.drawLine(x+5, y+9, x+13, y+9)
    painter.restore()


def thumbnail(painter, rect, image, kind):
    """预览缩略图可裁切，右侧查看器始终保留完整画幅。"""
    painter.save()
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(rect), 6, 6)
    painter.setClipPath(clip, Qt.ClipOperation.IntersectClip)
    painter.fillRect(rect, QColor(TINT[kind]))
    if image is not None and not image.isNull():
        source = QRectF(image.rect())
        ratio = rect.width() / max(1, rect.height())
        if source.width() > source.height() * ratio:
            source.setWidth(source.height() * ratio)
        else:
            source.setHeight(source.width() / ratio)
        source.moveCenter(QRectF(image.rect()).center())
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(QRectF(rect), image, source)
    else:
        edge = min(rect.height() - 6, 26)
        spot = QRect(0, 0, edge, edge)
        spot.moveCenter(rect.center())
        icon(GLYPHS[kind], PALETTE[kind], edge).paint(painter, spot)
    painter.restore()


class CheckHeader(QHeaderView):
    def __init__(self, table):
        super().__init__(Qt.Orientation.Horizontal, table)
        self.mark = 0

    def update_mark(self):
        rows = self.model().items
        eligible = sum(not i.duplicate for i in rows)
        checked = sum(i.checked and not i.duplicate for i in rows)
        self.mark = 2 if checked and checked == eligible else int(bool(checked))
        self.viewport().update()

    def paintSection(self, painter, rect, logical):
        if logical:
            return super().paintSection(painter, rect, logical)
        painter.fillRect(rect, QColor("#f3f6f7"))
        mark = QRect(0, 0, 19, 19)
        mark.moveCenter(rect.center())
        draw_check(painter, mark, self.mark)


class DetailsDelegate(QStyledItemDelegate):
    """详细视图共用缩略图缓存。列表模式改用格式图标，适合快速浏览。"""
    def __init__(self, table, thumbnails):
        super().__init__(table)
        self.thumbnails = thumbnails
        self.compact = False

    def paint(self, painter, option, index):
        row = index.model().items[index.row()]
        rect = option.rect
        kind = REPEATS if row.duplicate else row.category
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = option.state & QStyle.StateFlag.State_MouseOver
        focused = self.parent().currentIndex().row() == index.row()
        color = "#e5f0ff" if selected else "#f1f6fa" if hovered or focused else "#ffffff"
        painter.save()
        painter.setClipRect(rect)
        painter.fillRect(rect, QColor(color))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor("#edf2f4"))
        painter.drawLine(rect.bottomLeft(), rect.bottomRight())
        center = rect.center().y()
        column = index.column()
        align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        if column == 0:
            if focused or selected:
                painter.fillRect(QRect(rect.x(), rect.y(), 3, rect.height()), QColor("#4d85d4"))
            box = QRect(0, 0, 19, 19)
            box.moveCenter(rect.center())
            draw_check(painter, box, 2 if row.checked else 0, bool(row.duplicate))
        elif column == 2:
            tag = QRect(rect.left()+5, center-11, min(rect.width()-10, 72), 23)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(TINT[kind]))
            painter.drawRoundedRect(tag, 6, 6)
            painter.setPen(QColor(PALETTE[kind]))
            font = painter.font()
            font.setPixelSize(12)
            painter.setFont(font)
            painter.drawText(tag, Qt.AlignmentFlag.AlignCenter, kind)
        else:
            content = rect.adjusted(6, 0, -6, 0)
            if column == 1:
                edge = 18 if self.compact else 34
                spot = QRect(rect.left()+4, center-edge//2, edge, edge)
                if self.compact:
                    icon(GLYPHS[kind], PALETTE[kind]).paint(painter, spot)
                else:
                    thumbnail(painter, spot, self.thumbnails.get(row.files[0]), kind)
                content.setLeft(spot.right()+10)
            if column == 4:
                align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            painter.setPen(QColor("#162f34" if column == 1 else "#536a74"))
            value = str(index.data() or "—")
            value = option.fontMetrics.elidedText(value, Qt.TextElideMode.ElideMiddle, max(1, content.width()))
            painter.drawText(content, align, value)
        painter.restore()

    def editorEvent(self, event, model, option, index):
        if (index.column() == 0 and event.type() == QEvent.Type.MouseButtonRelease
                and event.button() == Qt.MouseButton.LeftButton):
            selected = model.items[index.row()].checked
            value = Qt.CheckState.Unchecked if selected else Qt.CheckState.Checked
            return model.setData(index, value, Qt.ItemDataRole.CheckStateRole)
        return False


class Tiles(QStyledItemDelegate):
    """图片、视频和配对素材共用同一个网格单元。"""
    def __init__(self, view):
        super().__init__(view)
        self.thumbs = Thumbnails(self)
        self.thumbs.refreshed.connect(view.viewport().update)
        self.cell = QSize(GRID_WIDTHS["大图标"], 180)

    def sizeHint(self, option, index):
        return self.cell

    @staticmethod
    def box(rect):
        return QRect(rect.left() + 12, rect.top() + 12, 18, 18)

    def paint(self, painter: QPainter, option, index):
        row = index.model().items[index.row()]
        selected = option.state & QStyle.StateFlag.State_Selected
        hover = option.state & QStyle.StateFlag.State_MouseOver
        rect = option.rect.adjusted(3, 3, -3, -3)
        painter.save()
        painter.setClipRect(rect)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#4b83d5"), 2) if selected else Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#e7f1ff" if selected else "#f0f5f8" if hover else "#ffffff"))
        painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 9, 9)
        image_bounds = rect.adjusted(4, 4, -4, -49)
        kind = REPEATS if row.duplicate else row.category
        color = QColor(PALETTE[kind])
        thumbnail(painter, image_bounds, self.thumbs.get(row.files[0]), kind)
        if not row.duplicate:
            draw_check(painter, self.box(option.rect), 2 if row.checked else 0)
        if row.video:
            duration = int(row.video.seconds or 0)
            stamp = "实况" if len(row.files) == 2 and not row.candidate else (
                f"{duration//60}:{duration%60:02}" if duration else "视频")
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(16, 32, 40, 195))
            pill = QRect(image_bounds.right()-51, image_bounds.bottom()-23, 47, 20)
            painter.drawRoundedRect(pill, 5, 5)
            painter.setPen(QColor("white"))
            painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, stamp)
        painter.setPen(QColor("#19383a"))
        title = QRect(rect.x()+5, rect.bottom()-45, rect.width()-10, 21)
        text = option.fontMetrics.elidedText(row.title, Qt.TextElideMode.ElideMiddle, title.width())
        align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        painter.drawText(title, align, text)
        painter.setPen(color)
        font = painter.font()
        font.setPixelSize(11)
        painter.setFont(font)
        extra = "" if rect.width() < 150 else "  ·  " + human(row.size)
        painter.drawText(title.translated(0, 19), align, kind + extra)
        painter.restore()

    def editorEvent(self, event, model, option, index):
        if (event.type() == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton
                and self.box(option.rect).contains(event.position().toPoint())):
            check = index.siblingAtColumn(0)
            checked = model.items[index.row()].checked
            value = Qt.CheckState.Unchecked if checked else Qt.CheckState.Checked
            return model.setData(check, value, Qt.ItemDataRole.CheckStateRole)
        return False


class Browser(QWidget):
    """表格和图标视图共用一个媒体模型，选中范围与归档勾选分离。"""
    focus_item = Signal(object)
    command = Signal(str)
    preferences_changed = Signal()
    enlarge = Signal()
    highlighted = Signal(int, int)

    def __init__(self, settings):
        super().__init__()
        self.model = Table()
        self.order = "asc" if settings.value("browser/order", "desc") == "asc" else "desc"
        self.rebuilding = False
        self.table = QTableView()
        self.grid = QListView()
        self.tiles = Tiles(self.grid)
        self.view = self.table
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        tools = QHBoxLayout()
        tools.setSpacing(6)
        self.mode = MenuChoice([DETAILS, COMPACT, *GRID_WIDTHS], ["details", "list", "all", "all", "all"],
                               settings.value("browser/view", "大图标"))
        self.mode.setToolTip("查看方式")
        self.mode.setAccessibleName("查看方式")
        self.field = MenuChoice(SORT_FIELDS, "sort", settings.value("browser/sort", "拍摄时间"))
        self.field.setToolTip("排序依据")
        self.field.setAccessibleName("排序依据")
        self.order_btn = icon_button("down", "切换排序方向", self.flip)
        for w in (self.mode, self.field, self.order_btn):
            tools.addWidget(w)
        tools.addStretch()
        self.menu_btn = button("批量操作", self.show_menu, "", "batch", "#176b5f")
        self.menu_btn.setToolTip("按 Ctrl 或 Shift 多选，右键打开相同菜单")
        tools.addWidget(self.menu_btn)
        layout.addLayout(tools)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        for view in (self.table, self.grid):
            view.setModel(self.model)
            view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
            view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            view.setMouseTracking(True)
            view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
            view.customContextMenuRequested.connect(self.context)
            view.selectionModel().currentChanged.connect(self.focus_changed)
            view.selectionModel().selectionChanged.connect(self.selection_changed)
            view.doubleClicked.connect(self.open_item)
            view.installEventFilter(self)
            self.stack.addWidget(view)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(False)
        self.table.verticalHeader().hide()
        self.table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.lines = DetailsDelegate(self.table, self.tiles.thumbs)
        self.table.setItemDelegate(self.lines)
        self.tiles.thumbs.refreshed.connect(self.table.viewport().update)
        header = CheckHeader(self.table)
        self.table.setHorizontalHeader(header)
        self.model.dataChanged.connect(header.update_mark)
        self.model.modelReset.connect(header.update_mark)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setMinimumSectionSize(30)
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.sectionClicked.connect(self.header_clicked)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        for col, width in enumerate((38, 190, 89, 147, 86, 112, 79, 147)):
            self.table.setColumnWidth(col, width)
        self.grid.setViewMode(QListView.ViewMode.IconMode)
        self.grid.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.grid.setModelColumn(1)
        self.grid.setMovement(QListView.Movement.Static)
        self.grid.setResizeMode(QListView.ResizeMode.Adjust)
        self.grid.setWrapping(True)
        # 预留滚动条的宽度，避免临界高度下图块随滚动条显隐反复换行。
        self.grid.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.grid.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.grid.setUniformItemSizes(True)
        self.grid.setSelectionRectVisible(True)
        self.grid.setItemDelegate(self.tiles)
        self.grid.setDragEnabled(False)
        self.grid.setAcceptDrops(False)
        self.fit_timer = QTimer(self)
        self.fit_timer.setSingleShot(True)
        self.fit_timer.timeout.connect(self.fit_columns)
        self.mode.currentIndexChanged.connect(self.change_view)
        self.field.currentIndexChanged.connect(self.sort_existing)
        self.change_view()
        self.sort_existing()

    def picked(self):
        """返回高亮项，去掉详细视图多列造成的重复索引。"""
        if self.view is self.table:
            indexes = self.table.selectionModel().selectedRows(1)
        else:
            indexes = self.grid.selectionModel().selectedIndexes()
        return [self.model.items[i] for i in sorted({i.row() for i in indexes})
                if 0 <= i < len(self.model.items)]

    def snapshot(self):
        index = self.view.currentIndex()
        focus = self.model.items[index.row()] if 0 <= index.row() < len(self.model.items) else None
        return {id(row) for row in self.picked()}, focus

    def restore(self, prior):
        saved, focus = prior
        selected = QItemSelection()
        model = self.view.selectionModel()
        current = -1
        rows = []
        for n, row in enumerate(self.model.items):
            if id(row) in saved:
                rows.append(n)
            if row is focus:
                current = n
        if current < 0 and self.model.items:
            current = rows[0] if rows else 0
        for _, run in groupby(enumerate(rows), key=lambda pair: pair[1] - pair[0]):
            values = [position for _, position in run]
            selected.select(self.model.index(values[0], 1), self.model.index(values[-1], 1))
        flags = SELECT.ClearAndSelect
        if self.view is self.table:
            flags |= SELECT.Rows
        model.select(selected, flags)
        if current >= 0:
            index = self.model.index(current, 1)
            model.setCurrentIndex(index, SELECT.NoUpdate)
            self.view.scrollTo(index)
        self.rebuilding = False
        self.selection_changed()
        self.focus_item.emit(self.model.items[current] if current >= 0 else None)

    def replace(self, rows, preserve=False):
        prior = self.snapshot() if preserve else (set(), None)
        self.rebuilding = True
        rows = sorted(rows, key=lambda row: sort_key(row, self.field.currentText()),
                      reverse=self.order == "desc")
        self.model.replace(rows)
        self.restore(prior)

    def change_view(self):
        prior = self.snapshot()
        self.rebuilding = True
        mode = self.mode.currentText()
        if mode in GRID_WIDTHS:
            self.view = self.grid
            self.fit_columns()
        else:
            self.view = self.table
            compact = mode == COMPACT
            self.table.verticalHeader().setDefaultSectionSize(31 if compact else 49)
            self.lines.compact = compact
            self.fit_columns()
        self.stack.setCurrentWidget(self.view)
        self.fit_timer.start(0)
        self.restore(prior)
        self.preferences_changed.emit()

    def open_item(self, index):
        if index.isValid() and index.column() != 0:
            self.enlarge.emit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "fit_timer"):
            self.fit_timer.start(30)

    def fit_columns(self):
        """网格按可用宽度平分整行，详细视图在空间不足时隐藏低优先级列。"""
        if self.view is self.grid:
            width = self.grid.viewport().width()
            target = GRID_WIDTHS[self.mode.currentText()]
            # 首次切换时视口可能还没布局，使用标准宽度，显示后再按实际宽度分列。
            if width < 100:
                width = target
            columns = max(1, (width + target // 4) // target)
            edge = width // columns
            size = QSize(edge, (edge - 14) * 3 // 4 + 59)
            if size != self.grid.gridSize():
                self.tiles.cell = size
                self.grid.setGridSize(size)
                self.grid.doItemsLayout()
            return
        width = self.table.viewport().width()
        compact = self.mode.currentText() == COMPACT
        for col, minimum in ((2, 318), (3, 466), (4, 550), (5, 691), (6, 785), (7, 933)):
            self.table.setColumnHidden(col, width < minimum or (compact and col >= 3))

    def header_clicked(self, column):
        if column == 0:
            self.table.horizontalHeader().setSortIndicator(
                self.field.currentIndex()+1,
                Qt.SortOrder.DescendingOrder if self.order == "desc" else Qt.SortOrder.AscendingOrder)
            self.command.emit("toggle_page")
        elif self.field.currentIndex() == column - 1:
            self.flip()
        else:
            self.field.setCurrentIndex(column-1)

    def flip(self):
        self.order = "asc" if self.order == "desc" else "desc"
        self.sort_existing()

    def sort_existing(self):
        descending = self.order == "desc"
        direction = "当前降序，切换为升序" if descending else "当前升序，切换为降序"
        self.order_btn.setToolTip(direction)
        self.order_btn.setAccessibleName(direction)
        self.order_btn.setIcon(icon("down" if descending else "up"))
        self.table.horizontalHeader().setSortIndicator(
            self.field.currentIndex()+1,
            Qt.SortOrder.DescendingOrder if descending else Qt.SortOrder.AscendingOrder)
        self.replace(self.model.items, preserve=True)
        self.preferences_changed.emit()

    def focus_changed(self, index, previous):
        if not self.rebuilding and index.isValid() and index.row() < len(self.model.items):
            self.focus_item.emit(self.model.items[index.row()])

    def selection_changed(self):
        if not self.rebuilding:
            picked = self.picked()
            self.menu_btn.setEnabled(bool(picked))
            self.highlighted.emit(len(picked), sum(not item.duplicate for item in picked))

    def context(self, pos):
        index = self.view.indexAt(pos)
        if index.isValid() and not self.view.selectionModel().isSelected(index):
            self.view.setCurrentIndex(index)
        self.show_menu(self.view.viewport().mapToGlobal(pos))

    def show_menu(self, position=None):
        rows = self.picked()
        if not rows:
            return
        eligible = [i for i in rows if not i.duplicate]
        pending = [i for i in eligible if i.category == CHECK]
        menu = QMenu(self)

        def add(caption, key, enabled=True):
            action = menu.addAction(caption)
            action.setEnabled(bool(enabled))
            action.triggered.connect(lambda checked=False: self.command.emit(key))

        add(f"只归档选中的 {len(eligible)} 组…", "archive", eligible)
        add("复制选中的文件\tCtrl+C", "clipboard")
        menu.addSeparator()
        add("勾选所选项", "check", eligible)
        add("取消勾选所选项", "uncheck", eligible)
        add("仅勾选所选项", "only", eligible)
        add("反转所选项的勾选\t空格", "toggle", eligible)
        menu.addSeparator()
        add("确认为实况照片…", "live", any(i.candidate for i in pending))
        add("拆成照片和独立视频…", "split", any(i.candidate for i in pending))
        add("按文件类型确认单项…", "classify",
            any(len(i.files) == 1 and (i.files[0].image or i.video) for i in pending))
        add("转到待确认", "review", any(i.category != CHECK for i in eligible))
        menu.exec(position or self.menu_btn.mapToGlobal(self.menu_btn.rect().bottomLeft()))
        menu.deleteLater()

    def eventFilter(self, target, event):
        if event.type() == QEvent.Type.KeyPress and target is self.view:
            key, mods = event.key(), event.modifiers()
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.enlarge.emit()
                return True
            if key == Qt.Key.Key_Space and mods == Qt.KeyboardModifier.NoModifier:
                if not event.isAutoRepeat():
                    self.command.emit("toggle")
                return True
            if key == Qt.Key.Key_C and mods == Qt.KeyboardModifier.ControlModifier:
                self.command.emit("clipboard")
                return True
            if key == Qt.Key.Key_A and mods == Qt.KeyboardModifier.ControlModifier:
                self.view.selectAll()
                return True
        return super().eventFilter(target, event)
