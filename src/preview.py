"""LHF · 2026-12-25 · 限制尺寸的异步图片解码和本地静音视频预览。"""
import os
import shutil
import subprocess
from collections import OrderedDict
from pathlib import Path

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener
from PySide6.QtCore import QObject, QProcess, QRectF, QRunnable, QThreadPool, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QColor, QImage, QKeySequence, QPainter, QPainterPath, QShortcut
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QVBoxLayout, QWidget

from artwork import icon
from presentation import button, human, label

from catalog import APP_DIR, File, Item, VIDEOS

register_heif_opener()
WIDTH, HEIGHT = 640, 512
FRAME_BYTES = WIDTH * HEIGHT * 3
MAX_SECONDS = 10


def encoder_path() -> str:
    """仅调用随项目附带或 PATH 中明确存在的本地 FFmpeg。"""
    bundled = APP_DIR / "tools" / "ffmpeg.exe"
    if bundled.is_file():
        return str(bundled)
    search = os.pathsep.join(s for s in os.environ.get("PATH", "").split(os.pathsep)
                             if s and Path(s).is_absolute())
    return shutil.which("ffmpeg.exe", path=search) or ""


class ImageSignals(QObject):
    done = Signal(int, QImage)


class Decode(QRunnable):
    def __init__(self, path: Path, token: int, edge=1080, decoder=""):
        super().__init__()
        self.path, self.token, self.signals = path, token, ImageSignals()
        self.edge, self.decoder = edge, decoder

    def run(self):
        frame = QImage()
        try:
            if self.path.suffix.lower() in VIDEOS:
                if self.decoder:
                    # 每个任务仅提取一帧，用固定分辨率约束子进程输出。
                    args = [self.decoder, "-v", "error", "-nostdin", "-protocol_whitelist", "file,pipe",
                            "-i", str(self.path), "-an", "-sn", "-map", "0:v:0", "-frames:v", "1",
                            "-vf", f"scale={self.edge}:{self.edge}:force_original_aspect_ratio=decrease",
                            "-f", "image2pipe", "-vcodec", "png", "pipe:1"]
                    result = subprocess.run(args, capture_output=True, timeout=8, check=True,
                                            creationflags=subprocess.CREATE_NO_WINDOW)
                    frame = QImage.fromData(result.stdout)
                return
            with Image.open(self.path) as image:
                image.thumbnail((self.edge, self.edge))
                photo = ImageOps.exif_transpose(image).convert("RGB")
                w, h = photo.size
                data = photo.tobytes()
                frame = QImage(data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
        except (OSError, ValueError, RuntimeError, Image.DecompressionBombError, SyntaxError,
                MemoryError, subprocess.SubprocessError):
            frame = QImage()
        finally:
            self.signals.done.emit(self.token, frame)


class Thumbnails(QObject):
    """只从可见项排队。限制并发与内存，切换目录时隔离旧请求。"""
    refreshed = Signal()
    LIMIT = 200
    MAX_PENDING = 100
    WORKERS = 2

    def __init__(self, parent):
        super().__init__(parent)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(self.WORKERS)
        self.decoder = encoder_path()
        self.cache = OrderedDict()
        self.pending = OrderedDict()
        self.active = {}
        self.seq = 0
        self.paused = False

    def clear(self):
        self.pool.clear()
        self.pending.clear()
        self.active.clear()
        self.cache.clear()

    def get(self, media: File):
        if self.paused or not (media.image or media.ext in VIDEOS):
            return None
        if media in self.cache:
            self.cache.move_to_end(media)
            return self.cache[media]
        if media not in self.active.values():
            self.pending[media] = None
            if len(self.pending) > self.MAX_PENDING:
                self.pending.popitem(last=False)
            self.schedule()
        return None

    def schedule(self):
        while not self.paused and self.pending and len(self.active) < self.WORKERS:
            media, _ = self.pending.popitem(last=True)
            self.seq += 1
            self.active[self.seq] = media
            task = Decode(media.path, self.seq, 280, self.decoder)
            task.signals.done.connect(self.finished)
            self.pool.start(task)

    @Slot(int, QImage)
    def finished(self, token, frame):
        media = self.active.pop(token, None)
        if media is None:
            return
        self.cache[media] = frame
        if len(self.cache) > self.LIMIT:
            self.cache.popitem(last=False)
        self.schedule()
        self.refreshed.emit()


class Preview(QWidget):
    """一次只解码一个当前选择，不缓存原图，也不把帧写入磁盘。"""
    playing = Signal(bool)
    enlarge = Signal()

    def __init__(self, edge=1080):
        super().__init__()
        self.edge = edge
        self.setMinimumHeight(125)
        self.frame = QImage()
        self.message = "选择素材后在此预览"
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.buffer = bytearray()
        self.ffmpeg = encoder_path()
        self.token = 0
        self.item = None
        self.proc = None
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.timeout.connect(self.load)

    def mouseDoubleClickEvent(self, event):
        if self.item and event.button() == Qt.MouseButton.LeftButton:
            self.enlarge.emit()
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # 同一裁切路径用于底色和画面，避免竖图、宽图盖住面板的圆角。
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 9, 9)
        painter.setClipPath(clip)
        painter.fillRect(self.rect(), QColor("#ebf0f4" if not self.item else "#132c30"))
        if self.frame.isNull():
            painter.setPen(QColor("#5d757b" if not self.item else "#c3d5d5"))
            painter.drawText(self.rect().adjusted(10, 5, -10, -5),
                             Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.message)
        else:
            bounds = self.rect()
            size = self.frame.size().scaled(bounds.size(), Qt.AspectRatioMode.KeepAspectRatio)
            bounds.setSize(size)
            bounds.moveCenter(self.rect().center())
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawImage(bounds, self.frame)
        painter.end()

    def halt(self):
        self.token += 1
        self.debounce.stop()
        self.pool.clear()
        prior, self.proc = self.proc, None
        if prior is not None:
            prior.kill()
        self.playing.emit(False)

    def choose(self, item: Item | None):
        self.halt()
        self.item, self.frame = item, QImage()
        self.message = "正在读取…" if item else "选择素材后在此预览"
        self.update()
        if item:
            self.debounce.start(140)

    def load(self):
        first = self.item.files[0]
        if first.image:
            task = Decode(first.path, self.token, self.edge)
            task.signals.done.connect(self.receive)
            self.pool.start(task)
        elif first.ext in VIDEOS:
            self.start_movie(first.path, False)
        else:
            self.message = "编辑记录不包含可预览的画面"
            self.update()

    @Slot(int, QImage)
    def receive(self, token, frame):
        if token != self.token:
            return
        self.frame = frame
        self.message = "无法解码此图片，仍可保留原文件"
        self.update()

    def play(self):
        if self.item and self.item.video:
            self.halt()
            self.start_movie(self.item.video.path, True)

    def start_movie(self, path: Path, motion: bool):
        if not self.ffmpeg:
            self.message = "未找到 FFmpeg，无法预览视频"
            self.frame = QImage()
            self.update()
            return
        self.buffer = bytearray()
        proc = self.proc = QProcess(self)
        # 固定帧尺寸方便分块读取。禁用网络协议、音频和字幕，避免误跟随外部资源。
        filters = (f"fps=20,scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease:"
                   f"force_divisible_by=2,pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=0x132c30")
        args = ["-hide_banner", "-loglevel", "error", "-nostdin", "-protocol_whitelist", "file,pipe"]
        if motion:
            args += ["-re"]
        args += ["-i", str(path), "-an", "-sn", "-map", "0:v:0", "-vf", filters]
        args += ["-t", str(MAX_SECONDS)] if motion else ["-frames:v", "1"]
        args += ["-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
        proc.readyReadStandardOutput.connect(lambda: self.consume(proc))
        proc.readyReadStandardError.connect(lambda: proc.readAllStandardError())
        proc.finished.connect(lambda code, state: self.ended(proc, code != 0))
        proc.errorOccurred.connect(lambda e: self.ended(proc, True) if e == QProcess.ProcessError.FailedToStart else None)
        timeout = QTimer(proc)
        timeout.setSingleShot(True)
        timeout.timeout.connect(proc.kill)
        timeout.start((MAX_SECONDS + 12) * 1000)
        self.playing.emit(motion)
        proc.start(self.ffmpeg, args)

    def consume(self, proc):
        if self.proc is not proc:
            return
        self.buffer.extend(bytes(proc.readAllStandardOutput()))
        complete = len(self.buffer) // FRAME_BYTES
        if complete:
            # 窗口移动或界面繁忙时丢弃旧帧，避免积压导致播放延迟。
            end = complete * FRAME_BYTES
            raw = bytes(self.buffer[end-FRAME_BYTES:end])
            del self.buffer[:end]
            self.frame = QImage(raw, WIDTH, HEIGHT, WIDTH * 3, QImage.Format.Format_RGB888).copy()
            self.update()

    def ended(self, proc, failed):
        if self.proc is proc:
            self.consume(proc)
            self.proc = None
            self.playing.emit(False)
            if failed or self.frame.isNull():
                self.frame = QImage()
                self.message = "无法播放该视频，可在文件夹中查看原件"
                self.update()
        proc.deleteLater()


class Lightbox(QDialog):
    """按当前筛选顺序查看原画幅，方向键翻页不修改归档勾选。"""
    def __init__(self, parent, items: list[Item], initial: int):
        super().__init__(parent)
        self.setWindowTitle("拾光  ·  大图查看")
        self.setObjectName("lightbox")
        self.items = items
        self.index = initial
        self.playing = False
        screen = parent.screen() or QApplication.primaryScreen()
        area = screen.availableGeometry()
        self.resize(int(area.width() * 0.83), int(area.height() * 0.87))
        self.setMinimumSize(620, 420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 15)
        top = QHBoxLayout()
        self.title = label("", "section")
        self.counter = label("", "secondary")
        top.addWidget(self.title, 1)
        top.addWidget(self.counter)
        top.addWidget(button("关闭   Esc", self.reject, "tool", "close", "#dce6ec"))
        layout.addLayout(top)
        layout.addSpacing(4)
        self.preview = Preview(edge=2400)
        self.preview.playing.connect(self.show_play)
        self.preview.enlarge.connect(self.reject)
        layout.addWidget(self.preview, 1)
        layout.addSpacing(4)
        bottom = QHBoxLayout()
        self.previous = button("上一项", lambda: self.step(-1), "", "left")
        self.following = button("下一项", lambda: self.step(1), "", "right")
        self.play_button = button("播放", self.toggle, "primary")
        self.meta = label("", "secondary")
        bottom.addWidget(self.meta)
        bottom.addStretch()
        for widget in (self.previous, self.play_button, self.following):
            widget.setAutoDefault(False)
            bottom.addWidget(widget)
        layout.addLayout(bottom)
        for key, action in (("Left", lambda: self.step(-1)), ("Right", lambda: self.step(1)),
                            ("Space", self.toggle)):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(action)
        self.step(0)

    def show_play(self, playing):
        self.playing = playing
        self.play_button.setText("停止" if playing else "静音预览")
        self.play_button.setIcon(icon("stop" if playing else "play", "#ffffff"))

    def toggle(self):
        item = self.items[self.index]
        if item.video:
            if self.playing:
                self.preview.choose(item)
            else:
                self.preview.play()

    def step(self, change):
        self.index = min(len(self.items) - 1, max(0, self.index + change))
        item = self.items[self.index]
        self.previous.setEnabled(self.index > 0)
        self.following.setEnabled(self.index+1 < len(self.items))
        self.counter.setText(f"{self.index+1:,}  /  {len(self.items):,}")
        self.meta.setText(f"{item.category}   ·   {item.day}   ·   {human(item.size)}")
        names = "    +    ".join(f.path.name for f in item.files)
        self.title.setText(self.title.fontMetrics().elidedText(names, Qt.TextElideMode.ElideMiddle, self.width()-280))
        self.title.setToolTip(names)
        self.play_button.setVisible(bool(item.video))
        self.preview.choose(item)

    def done(self, result):
        self.preview.halt()
        super().done(result)
