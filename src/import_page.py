"""LHF · 2026-12-25 · PySide6 素材导入页与归档选项。"""
import os
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLineEdit, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)

from artwork import SCENE, icon, render
from presentation import OptionSwitch, button, frame, label, rule


class ImportPage(QWidget):
    """目录只在开始扫描时采用。返回清单时恢复原目录，保留新的归档选项。"""
    scan_requested = Signal()
    return_requested = Signal()
    directories_changed = Signal()
    options_changed = Signal()

    def __init__(self, settings):
        super().__init__()
        self.previous_paths = None
        outer = QHBoxLayout(self)
        outer.setContentsMargins(24, 14, 24, 14)
        card = frame("importPanel")
        card.setMaximumSize(1060, 536)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        outer.addStretch()
        outer.addWidget(card, 20)
        outer.addStretch()
        content = QHBoxLayout(card)
        content.setContentsMargins(12, 12, 12, 12)
        content.setSpacing(0)
        self.drop_zone = self.make_drop_zone()
        content.addWidget(self.drop_zone, 9)
        content.addLayout(self.make_form(settings), 11)
        self.refresh()

    def make_drop_zone(self):
        """让整个插画区域可以点击、聚焦并通过空格键选择目录。"""
        zone = QPushButton()
        zone.setObjectName("dropZone")
        zone.setAccessibleName("选择素材文件夹")
        zone.setCursor(Qt.CursorShape.PointingHandCursor)
        zone.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        zone.clicked.connect(lambda: self.pick(self.source))
        layout = QVBoxLayout(zone)
        layout.setContentsMargins(16, 20, 16, 20)
        layout.setSpacing(9)
        layout.addStretch(3)
        art = label()
        art.setPixmap(render(SCENE, 320, 204))
        self.drop_title = label("", "heading")
        self.drop_hint = label("", "subhead")
        formats = label("HEIC    JPG    MOV    MP4    AAE", "format")
        for line in (art, self.drop_title, self.drop_hint, formats):
            line.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            line.setAlignment(Qt.AlignmentFlag.AlignCenter)
            if line is formats:
                layout.addSpacing(13)
            layout.addWidget(line)
        layout.addStretch(4)
        return zone

    def make_form(self, settings):
        layout = QVBoxLayout()
        layout.setContentsMargins(34, 12, 24, 12)
        layout.setSpacing(0)
        layout.addStretch(1)
        self.title = label("", "hero")
        layout.addWidget(self.title)
        layout.addSpacing(6)
        self.subtitle = label("", "subhead", True)
        layout.addWidget(self.subtitle)
        layout.addSpacing(17)
        self.source = self.add_directory(layout, "素材来源", "选择本地照片或视频文件夹")
        layout.addSpacing(11)
        self.destination = self.add_directory(layout, "归档位置", "选择独立的文件夹")
        layout.addSpacing(16)
        layout.addWidget(rule())
        layout.addSpacing(15)
        self.transfer = OptionSwitch("归档方式", (
            ("复制", "copy", "创建归档副本，保留全部源文件"),
            ("移动", "move", "移走源文件，归档前将再次确认"),
        ), int(settings.value("archive/action", "copy") == "move"))
        self.live = OptionSwitch("实况照片", (
            ("同一文件夹", "folder", "在实况照片目录中一起存放原片和动态片段"),
            ("原片与 MOV 分开", "split", "分别存入原片和 MOV 子文件夹，仍按一组素材展示"),
        ), int(settings.value("archive/live", "together") == "split"))
        for title, control in (("归档方式", self.transfer), ("实况照片", self.live)):
            row = QHBoxLayout()
            row.setSpacing(16)
            row.addWidget(label(title, "field"))
            row.addWidget(control, 1)
            layout.addLayout(row)
            layout.addSpacing(10)
            control.currentIndexChanged.connect(self.change_options)
        self.note = label("", "secondary", True)
        layout.addWidget(self.note)
        layout.addSpacing(16)
        actions = QHBoxLayout()
        actions.setSpacing(10)
        self.back = button("返回素材库", self.return_requested.emit, "", "left")
        self.back.setMinimumHeight(40)
        actions.addWidget(self.back)
        self.scan = button("", self.advance, "primary")
        actions.addWidget(self.scan, 1)
        layout.addLayout(actions)
        layout.addStretch(1)
        return layout

    def add_directory(self, layout, title, hint):
        """输入框保留手输、粘贴和清除，拖入目录统一由主窗口处理。"""
        field = QLineEdit()
        field.setAcceptDrops(False)
        field.setAccessibleName(title)
        field.setPlaceholderText(hint)
        field.setClearButtonEnabled(True)
        field.textChanged.connect(field.setToolTip)
        field.textChanged.connect(self.change_directories)
        caption = label(title, "field")
        caption.setBuddy(field)
        layout.addWidget(caption)
        layout.addSpacing(5)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(field, 1)
        browse = button("浏览", lambda: self.pick(field), "", "folder")
        browse.setAccessibleName(f"浏览{title}")
        row.addWidget(browse)
        layout.addLayout(row)
        return field

    def pick(self, field):
        start = Path(field.text().strip().strip('"'))
        folder = QFileDialog.getExistingDirectory(self, field.accessibleName(),
                                                  str(start) if start.is_absolute() else "")
        if folder:
            field.setText(os.path.normpath(folder))

    def missing_directory(self):
        return next((field for field in (self.source, self.destination) if not field.text().strip()), None)

    def advance(self):
        """按当前输入引导补齐目录，选完后仍需主动开始扫描。"""
        missing = self.missing_directory()
        if missing is not None:
            self.pick(missing)
        else:
            self.scan_requested.emit()

    def change_directories(self):
        self.refresh()
        self.directories_changed.emit()

    def change_options(self):
        self.refresh()
        self.options_changed.emit()

    def edit_paths(self, reviewing):
        """仅保存此轮清单对应的输入，不把目录历史写到偏好文件里。"""
        self.previous_paths = (self.source.text(), self.destination.text()) if reviewing else None
        self.refresh()

    def restore_paths(self):
        if self.previous_paths is not None:
            source, destination = self.previous_paths
            self.source.setText(source)
            self.destination.setText(destination)
            self.edit_paths(False)

    def refresh(self):
        reviewing = self.previous_paths is not None
        paths = (self.source.text(), self.destination.text())
        changed = reviewing and self.previous_paths != paths
        self.title.setText("目录与设置" if reviewing else "导入素材")
        self.subtitle.setText("归档选项立即生效，重新扫描会重置勾选和手动分类。" if reviewing
                              else "自动配对照片与实况片段，将独立视频单独归类。")
        self.drop_title.setText("拖入素材文件夹" if not paths[0].strip() else "已选择素材文件夹")
        self.drop_hint.setText("或点击这里选择本地目录" if not paths[0].strip() else "点击或拖入其他文件夹以更换来源")
        self.back.setVisible(reviewing)
        self.back.setText("放弃目录更改" if changed else "返回素材库")
        missing = self.missing_directory()
        if missing is not None:
            self.scan.setText("选择素材文件夹" if missing is self.source else "选择归档位置")
        else:
            self.scan.setText("重新扫描" if reviewing else "扫描素材")
        self.scan.setIcon(icon("folder" if missing is not None else "scan", "#ffffff"))
        moving = self.transfer.currentIndex() == 1
        self.note.setText("移动后，原文件将离开来源目录。归档前需再次确认。" if moving
                          else "复制后保留源文件，确认归档前不会写入素材。")
        self.note.setStyleSheet("color:#a54a12;" if moving else "")

    def show_scanning(self):
        self.title.setText("正在扫描素材")
        self.subtitle.setText("正在配对实况照片并检查重复项，可在窗口下方停止。")
        self.scan.setText("扫描中…")
        self.drop_title.setText("正在整理素材清单")
        self.drop_hint.setText("扫描期间请保持来源目录可用")

    def set_dragging(self, active):
        self.drop_zone.setProperty("hovered", active)
        self.drop_zone.style().unpolish(self.drop_zone)
        self.drop_zone.style().polish(self.drop_zone)
        self.drop_zone.update()
