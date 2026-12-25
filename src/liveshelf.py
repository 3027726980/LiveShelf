"""LHF · 2026-12-25 · 拾光 LiveShelf，面向本地 iPhone 素材的 Windows 归档工具。"""
from __future__ import annotations

import os
import sys
from collections import Counter
from pathlib import Path

from PySide6.QtCore import QEvent, QItemSelectionModel, QMimeData, QSettings, QThread, Qt, QUrl, Signal
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QDialog, QScrollArea, QSplitter,
    QHBoxLayout, QLineEdit, QMainWindow, QMessageBox, QProgressBar,
    QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from archive import ArchiveOptions, Plan, Result, archive, batch_source, last_batch, scan, undo
from artwork import icon
from browser import Browser
from catalog import APP_DIR, CATEGORIES, CHECK, LIVE, PHOTO, VIDEO, Item, Progress, Stopped, roots
from import_page import ImportPage
from presentation import (ALL, PALETTE, REPEATS, STYLE, Category, button, display_date,
                          file_type, frame, human, icon_button, label, rule)
from preview import Lightbox, Preview


class Job(QThread):
    """所有耗时文件操作离开主线程，通过信号汇报。"""
    status = Signal(str, int, int)

    def __init__(self, operation, *args, readers=()):
        super().__init__()
        self.operation, self.args = operation, args
        self.readers = readers
        self.progress = Progress(self.status.emit)
        self.result = None
        self.error = None

    def run(self):
        try:
            # 后台等待解码任务交还文件句柄，避免 Windows 在移动时发生共享冲突。
            for pool in self.readers:
                self.progress.show("正在释放预览文件…")
                while not pool.waitForDone(120):
                    self.progress.check()
            self.progress.check()
            self.result = self.operation(*self.args, self.progress)
        except Stopped:
            self.error = "操作已停止"
        except Exception as exc:
            self.error = f"{type(exc).__name__} · {exc}"


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("拾光  ·  LiveShelf")
        self.setMinimumSize(960, 595)
        available = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1480, int(available.width() * 0.92)), min(940, int(available.height() * 0.91)))
        self.plan: Plan | None = None
        self.job: Job | None = None
        self.current: Item | None = None
        self.category = ALL
        self.settings = QSettings(str(APP_DIR / "preferences.ini"), QSettings.Format.IniFormat)
        self.warned_save = False
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.setup = ImportPage(self.settings)
        self.setup.scan_requested.connect(self.request_scan)
        self.setup.return_requested.connect(self.return_to_library)
        outer.addWidget(self.header())
        self.workspace = QStackedWidget()
        self.workspace.addWidget(self.setup)
        self.library = self.library_page()
        self.workspace.addWidget(self.library)
        outer.addWidget(self.workspace, 1)
        outer.addWidget(self.footer())
        self.setAcceptDrops(True)
        self.shortcut = QShortcut(QKeySequence("Ctrl+F"), self)
        self.shortcut.activated.connect(self.search.setFocus)
        self.preview_key = QShortcut(QKeySequence("F4"), self)
        self.preview_key.activated.connect(self.preview_toggle.click)
        self.setup.options_changed.connect(self.change_preferences)
        self.setup.directories_changed.connect(self.nav_state)
        self.browser.preferences_changed.connect(self.save_preferences)
        self.browser.enlarge.connect(self.open_preview)
        self.browser.highlighted.connect(self.highlight_count)
        self.clear_plan()
        self.status.setText("本地处理    ·    扫描包含子文件夹，不会修改原文件")

    def header(self):
        """常用的目录操作跨页面可见，浏览时用简短路径代替两条输入框。"""
        bar = frame("header")
        row = QHBoxLayout(bar)
        row.setContentsMargins(20, 11, 20, 11)
        row.setSpacing(9)
        logo = label()
        logo.setPixmap(QApplication.windowIcon().pixmap(32, 32))
        row.addWidget(logo)
        row.addWidget(label("拾光", "brand"))
        row.addWidget(label("LiveShelf", "wordmark"))
        row.addSpacing(14)
        self.settings_btn = button("目录与设置", self.show_settings, "tool", "edit")
        self.settings_btn.setToolTip("更改归档选项，或选择新的目录重新扫描")
        row.addWidget(self.settings_btn)
        self.route = label("", "secondary")
        self.route.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row.addWidget(self.route, 1)
        self.undo_btn = button("撤销归档", self.request_undo, "tool", "undo")
        self.undo_btn.setToolTip("撤销所选归档目录的最近一次归档")
        self.open_btn = button("打开归档目录", lambda: self.open_folder(self.path(self.setup.destination)), "", "open")
        row.addWidget(self.undo_btn)
        row.addWidget(self.open_btn)
        return bar

    def library_page(self):
        """连续的分类侧栏、素材浏览区和可调整宽度的预览栏。"""
        library = QWidget()
        row = QHBoxLayout(library)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self.sidebar())
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setHandleWidth(5)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self.center())
        self.right = self.inspector()
        self.splitter.addWidget(self.right)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self.splitter.setSizes([max(430, self.width()-495), 310])
        row.addWidget(self.splitter, 1)
        return library

    def switch_page(self, browsing):
        self.workspace.setCurrentWidget(self.library if browsing else self.setup)
        self.settings_btn.setVisible(browsing)
        for widget in (self.total, self.mode_note, self.copy_btn):
            widget.setVisible(browsing)
        if browsing:
            source, destination = self.plan.source, self.plan.destination
            names = [self.route.fontMetrics().elidedText(path.name or str(path),
                     Qt.TextElideMode.ElideMiddle, 124) for path in (source, destination)]
            self.route.setText("   →   ".join(names))
            self.route.setToolTip(f"{source}\n{destination}")
        else:
            self.route.clear()
            self.route.setToolTip("")
        self.nav_state()

    def show_settings(self):
        if self.job or not self.plan or self.workspace.currentWidget() is self.setup:
            return
        self.viewer.halt()
        self.setup.edit_paths(True)
        self.switch_page(False)

    def return_to_library(self):
        if self.job or not self.plan:
            return
        self.setup.restore_paths()
        self.switch_page(True)
        self.display(self.current)
        self.browser.view.setFocus()

    def options(self):
        return ArchiveOptions(self.setup.transfer.currentIndex() == 1, self.setup.live.currentIndex() == 1)

    def change_preferences(self):
        self.save_preferences()
        self.display_location()
        self.summary()

    def save_preferences(self):
        options = self.options()
        self.settings.setValue("archive/action", "move" if options.move else "copy")
        self.settings.setValue("archive/live", "split" if options.split_live else "together")
        self.settings.setValue("browser/view", self.browser.mode.currentText())
        self.settings.setValue("browser/sort", self.browser.field.currentText())
        self.settings.setValue("browser/order", self.browser.order)
        self.settings.sync()
        if self.settings.status() != QSettings.Status.NoError and not self.warned_save:
            self.warned_save = True
            QMessageBox.warning(self, "设置未保存", "无法写入程序目录的 preferences.ini，本次选择仅对当前窗口有效。")

    def sidebar(self):
        left = frame("rail")
        left.setFixedWidth(184)
        layout = QVBoxLayout(left)
        layout.setContentsMargins(10, 20, 10, 16)
        layout.setSpacing(4)
        self.filters = {}
        self.tabs = QButtonGroup(self)
        self.tabs.setExclusive(True)
        for category in (ALL, *CATEGORIES, REPEATS):
            if category in (ALL, CHECK):
                if category == CHECK:
                    layout.addSpacing(4)
                    layout.addWidget(rule())
                    layout.addSpacing(4)
                caption = label("素材库" if category == ALL else "整理检查", "eyebrow")
                caption.setContentsMargins(10, 2, 0, 5)
                layout.addWidget(caption)
            tab = Category(category)
            tab.clicked.connect(lambda checked=False, key=category: self.select_tab(key))
            self.filters[category] = tab
            self.tabs.addButton(tab)
            layout.addWidget(tab)
        layout.addStretch()
        self.side_hint = label("重复素材自动跳过", "secondary", True)
        self.side_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.side_hint)
        return left

    def center(self):
        center = frame("center")
        center.setMinimumWidth(442)
        layout = QVBoxLayout(center)
        layout.setContentsMargins(18, 16, 14, 10)
        layout.setSpacing(9)
        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)
        self.section = label(ALL, "heading")
        self.list_count = label("", "count")
        toolbar.addWidget(self.section)
        toolbar.addWidget(self.list_count)
        toolbar.addStretch()
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setAccessibleName("搜索文件名或日期")
        self.search.addAction(icon("search"), QLineEdit.ActionPosition.LeadingPosition)
        self.search.setPlaceholderText("搜索素材    Ctrl+F")
        self.search.setMinimumWidth(156)
        self.search.setMaximumWidth(320)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.apply_filter)
        toolbar.addWidget(self.search, 2)
        self.preview_toggle = icon_button("panel", "显示或隐藏预览栏   F4", self.toggle_inspector)
        self.preview_toggle.setCheckable(True)
        self.preview_toggle.setChecked(True)
        toolbar.addWidget(self.preview_toggle)
        layout.addLayout(toolbar)
        self.stack = QStackedWidget()
        self.browser = Browser(self.settings)
        self.model = self.browser.model
        self.model.changed.connect(self.summary)
        self.browser.focus_item.connect(self.display)
        self.browser.command.connect(self.batch_action)
        empty = QWidget()
        welcome = QVBoxLayout(empty)
        welcome.setSpacing(10)
        welcome.addStretch()
        magnifier = label()
        magnifier.setPixmap(icon("search", "#91b2ad", 40).pixmap(40, 40))
        welcome.addWidget(magnifier, 0, Qt.AlignmentFlag.AlignCenter)
        self.empty_title = label("", "section", True)
        self.empty_hint = label("", "secondary", True)
        for widget in (self.empty_title, self.empty_hint):
            widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
            welcome.addWidget(widget)
        self.reset_filter = button("查看全部素材", self.clear_filter, "link")
        welcome.addWidget(self.reset_filter, 0, Qt.AlignmentFlag.AlignCenter)
        welcome.addStretch()
        self.stack.addWidget(self.browser)
        self.stack.addWidget(empty)
        layout.addWidget(self.stack, 1)
        layout.addWidget(rule())
        self.selection_tools = QStackedWidget()
        self.selection_tools.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        general = QWidget()
        bar = QHBoxLayout(general)
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(4)
        hint = label("Ctrl / Shift 多选   ·   双击查看", "secondary")
        hint.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        bar.addWidget(hint, 1)
        self.mark_all = button("勾选列表", lambda: self.bulk(True), "link")
        self.unmark_all = button("取消列表勾选", lambda: self.bulk(False), "link")
        self.mark_all.setToolTip("勾选整个筛选结果，含滚动区域内的素材")
        self.unmark_all.setToolTip("清除整个筛选结果的勾选，不影响其他分类")
        bar.addWidget(self.mark_all)
        bar.addWidget(self.unmark_all)
        self.selection_tools.addWidget(general)
        self.selection_tools.addWidget(self.selection_bar())
        layout.addWidget(self.selection_tools)
        return center

    def selection_bar(self):
        """蓝色操作栏只针对本次高亮，不改变底部归档按钮的范围。"""
        panel = frame("selection")
        row = QHBoxLayout(panel)
        row.setContentsMargins(10, 2, 4, 2)
        row.setSpacing(3)
        self.selection_count = label()
        self.selection_count.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row.addWidget(self.selection_count, 1)
        self.quick_actions = []
        for caption, key, hint in (
                ("勾选", "check", "将选中项加入归档清单"),
                ("取消勾选", "uncheck", "将选中项移出归档清单"),
                ("仅勾选所选", "only", "清空所有分类的勾选，再勾选高亮项")):
            control = button(caption, lambda action=key: self.batch_action(action), "link")
            control.setToolTip(hint)
            row.addWidget(control)
            self.quick_actions.append(control)
        row.addWidget(icon_button("close", "取消高亮，保留归档勾选", lambda: self.browser.view.clearSelection()))
        return panel

    def inspector(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(246)
        scroll.setMaximumWidth(620)
        panel = frame("inspector")
        scroll.setWidget(panel)
        layout = QVBoxLayout(panel)
        layout.setSpacing(9)
        layout.setContentsMargins(16, 16, 16, 16)
        top = QHBoxLayout()
        top.addWidget(label("素材详情", "section"))
        top.addStretch()
        self.reveal = icon_button("folder", "打开所在文件夹", self.reveal_source)
        self.large = icon_button("expand", "大图查看   Enter", self.open_preview)
        top.addWidget(self.reveal)
        top.addWidget(self.large)
        layout.addLayout(top)
        self.viewer = Preview()
        self.viewer.setMinimumHeight(170)
        self.viewer.enlarge.connect(self.open_preview)
        self.viewer.setToolTip("双击打开大图，使用方向键翻页")
        layout.addWidget(self.viewer, 1)
        self.play_btn = button("播放片段", self.play, "", "play")
        self.viewer.playing.connect(self.play_state)
        self.playing = False
        layout.addWidget(self.play_btn)
        self.names = label("", "section")
        self.names.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.names.installEventFilter(self)
        self.detail = label("", "secondary", True)
        self.reason = label("", "", True)
        self.location = label("", "accent", True)
        for widget in (self.names, self.detail, self.reason, self.location):
            widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.names)
        layout.addWidget(self.detail)
        layout.addWidget(rule())
        self.why = label("分类依据", "eyebrow")
        layout.addWidget(self.why)
        layout.addWidget(self.reason)
        self.destination_info = frame("notice")
        location_box = QVBoxLayout(self.destination_info)
        location_box.setContentsMargins(11, 9, 11, 9)
        location_box.setSpacing(5)
        self.directory_note = label("归档位置", "secondary")
        location_box.addWidget(self.directory_note)
        location_box.addWidget(self.location)
        layout.addWidget(self.destination_info)
        actions = QHBoxLayout()
        actions.setSpacing(6)
        self.accept_btn = button("确认为实况", self.confirm_kind)
        self.split_btn = button("拆成两项", self.split)
        actions.addWidget(self.accept_btn)
        actions.addWidget(self.split_btn)
        layout.addLayout(actions)
        return scroll

    def footer(self):
        panel = frame("footer")
        row = QHBoxLayout(panel)
        row.setContentsMargins(20, 12, 20, 12)
        row.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(5)
        badge = label()
        badge.setPixmap(icon("lock", "#69918a", 16).pixmap(16, 16))
        badge.setToolTip("仅在本地处理文件")
        row.addWidget(badge)
        self.status = label("", "secondary")
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.hide()
        left.addWidget(self.status)
        left.addWidget(self.progress)
        row.addLayout(left, 1)
        self.info_btn = button("扫描提示", self.show_warnings, "link", "check", "#a55413")
        self.stop_btn = button("停止", self.cancel, "", "stop")
        self.stop_btn.hide()
        row.addWidget(self.info_btn)
        row.addWidget(self.stop_btn)
        results = QVBoxLayout()
        results.setSpacing(2)
        self.total = label("", "section")
        self.mode_note = label("", "secondary")
        for message in (self.total, self.mode_note):
            message.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            results.addWidget(message)
        row.addLayout(results)
        self.copy_btn = button("归档已勾选项", self.request_archive, "primary")
        row.addWidget(self.copy_btn)
        return panel

    @staticmethod
    def path(edit: QLineEdit):
        return Path(edit.text().strip().strip('"'))

    def dragEnterEvent(self, event):
        if not self.job and event.mimeData().hasUrls():
            self.setup.set_dragging(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.setup.set_dragging(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        self.setup.set_dragging(False)
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if not self.job and paths and Path(paths[0]).is_dir():
            point = event.position().toPoint()
            # 在素材库拖入新目录时先进入设置，未重新扫描前仍可返回旧清单。
            destination = self.setup.destination
            on_dest = destination.isVisible() and destination.rect().contains(destination.mapFrom(self, point))
            self.show_settings()
            if on_dest and len(paths) == 1:
                self.setup.destination.setText(os.path.normpath(paths[0]))
            else:
                self.setup.source.setText(os.path.normpath(paths[0]))
                if len(paths) > 1 and Path(paths[1]).is_dir():
                    self.setup.destination.setText(os.path.normpath(paths[1]))
            event.acceptProposedAction()

    def open_folder(self, path):
        if not path.is_absolute() or not path.is_dir():
            QMessageBox.information(self, "目录不可用", "请先选择已有的文件夹。")
            return
        try:
            os.startfile(str(path))
        except OSError as exc:
            QMessageBox.warning(self, "无法打开文件夹", str(exc))

    def reveal_source(self):
        if self.current:
            self.open_folder(self.current.files[0].path.parent)

    def nav_state(self):
        ready = not self.job and bool(self.setup.destination.text().strip())
        browsing = self.workspace.currentWidget() is self.library
        self.open_btn.setEnabled(ready)
        self.undo_btn.setEnabled(ready)
        self.settings_btn.setEnabled(not self.job)
        self.shortcut.setEnabled(browsing and not self.job)
        self.preview_key.setEnabled(browsing and not self.job)

    def clear_plan(self):
        self.plan = None
        self.setup.edit_paths(False)
        self.browser.tiles.thumbs.clear()
        self.search.clear()
        self.select_tab(ALL)
        self.info_btn.hide()
        self.switch_page(False)

    def select_tab(self, name):
        self.category = name
        self.filters[name].setChecked(True)
        self.section.setText(name)
        self.apply_filter()

    def clear_filter(self):
        self.search.clear()
        self.select_tab(ALL)

    def highlight_count(self, count, eligible):
        self.selection_tools.setCurrentIndex(int(count > 0))
        self.selection_count.setText(f"选中 {count:,} 组")
        self.selection_count.setToolTip(f"本次选中 {count:,} 组，其中 {eligible:,} 组可归档。重复项会跳过。")
        for control in self.quick_actions:
            control.setEnabled(eligible > 0)

    def apply_filter(self, *_ignored, preserve=False):
        query = self.search.text().strip().casefold()
        items = self.plan.items if self.plan else []
        counts = Counter(REPEATS if x.duplicate else x.category for x in items)
        counts[ALL] = len(items)
        for category, tab in self.filters.items():
            tab.amount.setText(f"{counts[category]:,}")
            tab.setToolTip(f"{category}  ·  {counts[category]:,} 组")
        visible = [x for x in items if (self.category == ALL or
                   (REPEATS if x.duplicate else x.category) == self.category)
                   and (not query or query in x.day or any(query in f.path.name.casefold() for f in x.files))]
        self.browser.replace(visible, preserve=preserve)
        self.list_count.setText(f"{len(visible):,} 组")
        self.stack.setCurrentIndex(0 if visible else 1)
        self.side_hint.setText(f"已跳过重复 {counts[REPEATS]:,} 组" if counts[REPEATS] else "未发现重复素材")
        self.mark_all.setEnabled(bool(visible) and self.category != REPEATS)
        self.unmark_all.setEnabled(self.mark_all.isEnabled())
        self.reset_filter.setVisible(bool(items))
        if not items:
            self.empty_title.setText("没有找到支持的素材")
            self.empty_hint.setText("请选择包含照片、视频或编辑记录的本地目录")
        elif not visible:
            self.empty_title.setText("未找到匹配的素材" if query else f"没有{self.category}")
            self.empty_hint.setText("试试其他文件名或日期" if query else "可在左侧切换素材分类")
        self.summary()

    def toggle_inspector(self):
        show = self.preview_toggle.isChecked()
        self.right.setVisible(show)
        if show:
            self.display(self.current)
        else:
            self.viewer.choose(None)

    def open_preview(self):
        """大图翻页只移动焦点，保留 Ctrl / Shift 高亮范围和清单勾选。"""
        if self.job or not self.current:
            return
        index = self.browser.view.currentIndex().row()
        if index < 0 or index >= len(self.model.items):
            return
        self.viewer.halt()
        viewer = Lightbox(self, self.model.items, index)
        viewer.exec()
        focus = self.model.index(viewer.index, 1)
        view = self.browser.view
        view.selectionModel().setCurrentIndex(focus, QItemSelectionModel.SelectionFlag.NoUpdate)
        view.scrollTo(focus)
        if index == viewer.index:
            self.display(self.current)
        view.setFocus()
        viewer.deleteLater()

    def display_location(self):
        item = self.current
        self.destination_info.setVisible(bool(item and not item.duplicate))
        if not item or item.duplicate:
            return
        options = self.options()
        places = list(dict.fromkeys(options.directories(item)))
        text = f"{item.day}  /  {item.category}"
        if len(places) > 1:
            text += "\n" + "   +   ".join(d.name for d in places)
        self.directory_note.setText(f"勾选后{options.verb}到")
        self.location.setText(text)
        self.location.setToolTip("\n".join(str(self.plan.destination / part) for part in places))

    def eventFilter(self, target, event):
        if event.type() == QEvent.Type.Resize and target is getattr(self, "names", None):
            self.update_names(event.size().width())
        return super().eventFilter(target, event)

    def update_names(self, width):
        if self.current:
            self.names.setText("\n".join(self.names.fontMetrics().elidedText(
                f.path.name, Qt.TextElideMode.ElideMiddle, max(90, width-3)) for f in self.current.files))

    def display(self, item):
        self.current = item
        self.viewer.choose(item if self.preview_toggle.isChecked() else None)
        self.reveal.setEnabled(bool(item))
        self.large.setEnabled(bool(item))
        self.why.setVisible(bool(item))
        self.play_btn.setVisible(bool(item and item.video))
        mutable = bool(item and item.category == CHECK and not item.duplicate)
        self.split_btn.setVisible(mutable and item.candidate)
        self.accept_btn.setVisible(mutable and (item.candidate or item.files[0].image or bool(item.video)))
        self.display_location()
        if not item:
            self.names.setText("尚未选择素材")
            self.detail.setText("选择素材，查看画面和分类依据。")
            self.names.setToolTip("")
            self.reason.clear()
            return
        self.update_names(self.names.width())
        self.names.setToolTip("\n".join(str(f.path) for f in item.files))
        duration = f"   ·   {item.video.seconds:.1f} 秒" if item.video and item.video.seconds else ""
        self.detail.setText(f"{file_type(item)}   ·   {human(item.size)}{duration}\n"
                            f"{display_date(item)}   ·   {'修改日期' if item.date_source == '文件修改时间' else '拍摄日期'}")
        self.detail.setToolTip(f"日期依据   {item.date_source}")
        kind = REPEATS if item.duplicate else item.category
        self.why.setText(f"{kind}   /   分类依据")
        self.why.setStyleSheet(f"color:{PALETTE[kind]};")
        self.reason.setText(item.duplicate or item.reason)
        self.accept_btn.setText("确认为实况" if item.candidate else ("确认为视频" if item.video else "确认为照片"))

    def play_state(self, playing):
        self.playing = playing
        self.play_btn.setIcon(icon("stop" if playing else "play"))
        self.play_btn.setText("停止播放" if playing else "静音预览  ·  最长 10 秒")

    def play(self):
        if self.playing:
            self.viewer.choose(self.current)
        else:
            self.viewer.play()

    def confirm_kind(self):
        if self.current:
            self.reclassify("live" if self.current.candidate else "classify", [self.current])

    def split(self):
        if self.current:
            self.reclassify("split", [self.current])

    def reclassify(self, action, items):
        """仅修改清单。多选中不适用的项目和重复项保持原样。"""
        commands = {"live": "确认为实况照片", "split": "拆成照片和独立视频",
                    "review": "转到待确认", "classify": "按文件类型确认单项"}
        eligible = []
        for item in items:
            if item.duplicate:
                continue
            if action == "review" and item.category != CHECK:
                eligible.append(item)
            elif item.category == CHECK:
                if action in ("live", "split") and item.candidate:
                    eligible.append(item)
                elif action == "classify" and len(item.files) == 1 and (item.files[0].image or item.video):
                    eligible.append(item)
        if not eligible:
            return
        if len(items) > 1:
            effect = "这些项目会取消勾选。" if action == "review" else "这些项目会勾选归档。"
            if not self.confirm("批量调整分类",
                                f"选中 {len(items)} 组，适用 {len(eligible)} 组。\n"
                                f"{commands[action]}，{effect}\n当前只调整清单，不改动文件。",
                                "确认分类"):
                return
        changes = {id(i) for i in eligible}
        updated = []
        for item in self.plan.items:
            if id(item) in changes:
                if action == "split":
                    photo, clip = item.files
                    updated.extend((Item((photo,), PHOTO, "已手动拆分"),
                                    Item((clip,), VIDEO, "已手动拆分")))
                    continue
                if action == "review":
                    item.category = CHECK
                    item.reason = "已手动移入待确认"
                    item.candidate = len(item.files) == 2
                    item.checked = False
                else:
                    item.category = LIVE if action == "live" else (VIDEO if item.video else PHOTO)
                    item.reason, item.candidate, item.checked = "已手动确认分类", False, True
            updated.append(item)
        self.plan.items = updated
        self.apply_filter(preserve=True)
        self.status.setText(f"已更新 {len(eligible):,} 组分类。确认归档前不会改动来源文件。")

    def refresh_checks(self):
        if self.model.items:
            self.model.dataChanged.emit(self.model.index(0, 0), self.model.index(len(self.model.items)-1, 1))
            self.browser.grid.viewport().update()
        self.summary()

    def bulk(self, checked):
        for item in self.model.items:
            if not item.duplicate:
                item.checked = checked
        self.refresh_checks()

    def batch_action(self, action):
        if self.job or not self.plan:
            return
        if action == "toggle_page":
            self.bulk(not all(i.checked or i.duplicate for i in self.model.items))
            return
        rows = self.browser.picked()
        if not rows:
            return
        if action == "clipboard":
            data = QMimeData()
            urls = [QUrl.fromLocalFile(str(f.path)) for i in rows for f in i.files]
            data.setUrls(urls)
            QApplication.clipboard().setMimeData(data)
            self.status.setText(f"已复制 {len(urls)} 个文件到剪贴板，可在资源管理器中粘贴。")
            return
        if action in ("review", "live", "split", "classify"):
            self.reclassify(action, rows)
            return
        eligible = [i for i in rows if not i.duplicate]
        if not eligible:
            return
        if action == "archive":
            self.request_archive(eligible)
            return
        if action == "only":
            for item in self.plan.items:
                item.checked = False
        for item in eligible:
            item.checked = not item.checked if action == "toggle" else action in ("check", "only")
        self.refresh_checks()

    def selected(self):
        return [x for x in self.plan.items if x.checked and not x.duplicate] if self.plan else []

    def summary(self):
        items = self.selected()
        action = self.options()
        self.copy_btn.setEnabled(bool(items) and not self.job)
        self.total.setText(f"已勾选 {len(items):,} 组   ·   {human(sum(i.size for i in items))}")
        in_view = sum(i.checked and not i.duplicate for i in self.model.items)
        hidden = max(0, len(items) - in_view)
        scope = f"含当前列表外 {hidden:,} 组   ·   " if hidden else ""
        layout = "实况分存" if action.split_live else "实况合存"
        safety = "移动会移走源文件" if action.move else "复制保留源文件"
        self.mode_note.setText(f"{scope}{layout}   ·   {safety}")
        self.copy_btn.setText(f"{action.verb}已勾选项…")
        self.copy_btn.setIcon(icon("move" if action.move else "copy", "#ffffff"))
        self.copy_btn.setToolTip("处理所有分类的勾选项。只处理高亮素材，请使用右键菜单。")
        widgets = ((self.copy_btn, "move" if action.move else "primary"),
                   (self.mode_note, "caution" if action.move else "secondary"))
        for control, style in widgets:
            if control.objectName() != style:
                control.setObjectName(style)
                control.style().unpolish(control)
                control.style().polish(control)

    def details(self, title, message, notes):
        dialog = QMessageBox(self)
        dialog.setWindowTitle(title)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(message)
        dialog.setIcon(QMessageBox.Icon.Warning if notes else QMessageBox.Icon.Information)
        if notes:
            dialog.setDetailedText("\n".join(notes[:250]) + ("\n仅显示前 250 条" if len(notes) > 250 else ""))
        dialog.exec()

    def show_warnings(self):
        if self.plan:
            self.details("扫描提示", f"共 {len(self.plan.warnings)} 条提示，可展开查看。", self.plan.warnings)

    def confirm(self, title, text, action):
        dialog = QMessageBox(self)
        dialog.setWindowTitle(title)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(text)
        yes = dialog.addButton(action, QMessageBox.ButtonRole.AcceptRole)
        cancel = dialog.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        dialog.setDefaultButton(cancel)
        dialog.exec()
        return dialog.clickedButton() == yes

    def request_scan(self):
        try:
            src, dest = roots(self.path(self.setup.source), self.path(self.setup.destination))
        except (ValueError, OSError, RuntimeError) as exc:
            QMessageBox.warning(self, "请检查目录", str(exc))
            return
        self.clear_plan()
        self.start(scan, src, dest)

    def request_archive(self, selection=None):
        items = self.selected() if selection is None else selection
        if not items or not self.plan:
            return
        options = self.options()
        selected = Counter(i.category for i in items)
        files = sum(len(i.files) for i in items)
        size = human(sum(i.size for i in items))
        hidden = 0
        if selection is None:
            hidden = len(items) - sum(i.checked and not i.duplicate for i in self.model.items)
        # 同时显示作用范围、目录和素材数量，避免高亮项与跨分类勾选项混用。
        prompt = QDialog(self)
        prompt.setWindowTitle(f"确认{options.verb}范围")
        prompt.setMinimumWidth(456)
        prompt.setMaximumWidth(560)
        layout = QVBoxLayout(prompt)
        layout.setContentsMargins(22, 19, 22, 19)
        layout.setSpacing(12)
        scope = "所有已勾选项" if selection is None else "仅本次高亮选中"
        layout.addWidget(label(f"{options.verb} {len(items):,} 组素材", "hero"))
        layout.addWidget(label(f"{scope}    ·    {files:,} 个文件    ·    {size}", "subhead"))
        if hidden:
            layout.addWidget(label(f"其中 {hidden:,} 组不在当前列表内，也会一起{options.verb}。", "caution", True))
        card = frame()
        rows = QVBoxLayout(card)
        rows.setContentsMargins(15, 13, 15, 13)
        rows.setSpacing(8)
        for title, path in (("来源", self.plan.source), ("归档", self.plan.destination)):
            row = QHBoxLayout()
            row.addWidget(label(title, "secondary"))
            value = QLineEdit(str(path))
            value.setReadOnly(True)
            value.setCursorPosition(len(str(path)))
            value.setToolTip(str(path))
            row.addWidget(value, 1)
            rows.addLayout(row)
        rows.addWidget(rule())
        for kind in CATEGORIES:
            if selected[kind]:
                row = QHBoxLayout()
                name = label(kind)
                name.setStyleSheet(f"color:{PALETTE[kind]};font-weight:600")
                row.addWidget(name)
                if kind == LIVE:
                    row.addWidget(label("原片与 MOV 分开" if options.split_live else "同一文件夹", "secondary"))
                row.addStretch()
                row.addWidget(label(f"{selected[kind]:,} 组"))
                rows.addLayout(row)
        layout.addWidget(card)
        caution = "移动会移走源文件，可通过「撤销归档」恢复原位。" if options.move else "复制后保留源文件。"
        layout.addWidget(label(caution, "caution" if options.move else "accent", True))
        layout.addWidget(label("重名自动加序号，重复项留在原处。", "secondary", True))
        controls = QHBoxLayout()
        controls.addStretch()
        cancel = button("取消", prompt.reject)
        cancel.setDefault(True)
        apply = button(f"确认{options.verb} {len(items):,} 组", prompt.accept,
                       "move" if options.move else "primary", "move" if options.move else "copy", "#ffffff")
        apply.setAutoDefault(False)
        controls.addWidget(cancel)
        controls.addWidget(apply)
        layout.addLayout(controls)
        cancel.setFocus()
        accepted = prompt.exec() == QDialog.DialogCode.Accepted
        prompt.deleteLater()
        if accepted:
            self.start(archive, self.plan, items, options)

    def request_undo(self):
        try:
            destination = self.path(self.setup.destination)
            batch = last_batch(destination)
            if not batch:
                QMessageBox.information(self, "撤销归档", "此目录内没有可撤销的归档记录。")
                return
            source = batch_source(batch)
            message = f"撤销批次 {batch.name[:15]} ？\n{destination}\n\n"
            if source:
                message += (f"将移动的素材还原至原始来源及子目录\n{source}\n\n"
                            "请核对来源位置。原位置有不同内容或归档文件被改动时会跳过整组。\n"
                            "跨盘恢复会在归档盘保留暂存副本。")
            else:
                message += ("将未改动的副本移到归档目录下的 .liveshelf\\撤销暂存。\n"
                            "原件不受影响，暂存仍占用磁盘。")
            if self.confirm("撤销上次归档", message, "恢复原位" if source else "移至暂存"):
                self.start(undo, destination, batch, source)
        except (ValueError, OSError, TypeError) as exc:
            QMessageBox.warning(self, "无法读取归档记录", str(exc))

    def start(self, operation, *args):
        if self.job:
            return
        self.viewer.halt()
        self.browser.tiles.thumbs.paused = True
        self.browser.tiles.thumbs.clear()
        readers = () if operation is scan else (self.viewer.pool, self.browser.tiles.thumbs.pool)
        self.job = Job(operation, *args, readers=readers)
        self.job.status.connect(self.update_status)
        self.job.finished.connect(self.finished)
        self.workspace.setEnabled(False)
        if operation is scan:
            self.setup.show_scanning()
        self.stop_btn.setEnabled(True)
        self.stop_btn.show()
        self.info_btn.hide()
        self.copy_btn.setEnabled(False)
        self.nav_state()
        self.progress.show()
        self.update_status("正在准备…", 0, 0)
        self.job.start()

    def update_status(self, message, current, total):
        self.progress.setRange(0, total)
        self.progress.setValue(current)
        suffix = f"    {current:,} / {total:,}" if total else ""
        self.status.setText(message + suffix)
        self.status.setToolTip(message + suffix)

    def cancel(self):
        if self.job:
            self.job.progress.stop.set()
            self.stop_btn.setEnabled(False)
            self.status.setText("正在停止，已完成的更改会保留…")

    def finished(self):
        job, self.job = self.job, None
        self.progress.hide()
        self.stop_btn.hide()
        self.browser.tiles.thumbs.paused = False
        self.workspace.setEnabled(True)
        self.clear_plan()
        job.deleteLater()
        self.status.setToolTip("")
        if job.error:
            self.status.setText(job.error)
            if job.error != "操作已停止":
                QMessageBox.warning(self, "处理未完成", job.error)
            return
        if isinstance(job.result, Plan):
            self.plan = job.result
            self.switch_page(True)
            self.select_tab(ALL)
            files = sum(len(i.files) for i in self.plan.items)
            self.status.setText(f"扫描完成   ·   {files:,} 个文件   /   {len(self.plan.items):,} 组素材")
            self.info_btn.setVisible(bool(self.plan.warnings))
            self.info_btn.setText(f"{len(self.plan.warnings)} 条提示")
        elif isinstance(job.result, Result):
            outcome = job.result
            self.status.setText(outcome.title + "，请重新扫描以更新清单。")
            self.details(outcome.title, outcome.message, outcome.issues)

    def closeEvent(self, event):
        if self.job:
            self.cancel()
            event.ignore()
            return
        self.viewer.halt()
        self.browser.tiles.thumbs.clear()
        super().closeEvent(event)


def report_error(kind, error, traceback):
    """无控制台打包时仍向用户报告界面异常。"""
    if QApplication.instance():
        QMessageBox.critical(None, "拾光 · 操作未完成", f"{kind.__name__} · {error}")
    else:
        sys.__excepthook__(kind, error, traceback)


def main():
    sys.excepthook = report_error
    app = QApplication(sys.argv)
    app.setApplicationName("LiveShelf")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setWindowIcon(QIcon(str(APP_DIR / "tools" / "liveshelf.ico")))
    window = Window()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
