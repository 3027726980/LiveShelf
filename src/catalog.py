"""LHF · 2026-12-25 · 本地媒体清点、拍摄日期与 Live Photo 配对。"""
from __future__ import annotations

import json
import math
import os
import re
import stat
import subprocess
import sys
import threading
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from uuid import UUID

PHOTO, LIVE, VIDEO, EDIT, CHECK = "普通照片", "实况照片", "独立视频", "编辑记录", "待确认"
CATEGORIES = (PHOTO, LIVE, VIDEO, EDIT, CHECK)
PICTURES = {".heic", ".heif", ".jpeg", ".jpg", ".png", ".dng", ".tif", ".tiff",
            ".webp", ".avif", ".gif", ".bmp"}
VIDEOS = {".mov", ".mp4", ".m4v", ".avi", ".mkv", ".3gp"}
SIDECARS = {".aae", ".xmp"}
SUPPORTED = PICTURES | VIDEOS | SIDECARS
STATE_DIR = ".liveshelf"
SHORT_MOV_SECONDS = 5.0  # 短片只提示核对，时长不能证明实况关系。
BATCH = 100
META_TIMEOUT = 100
APP_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
META_TOOL = APP_DIR / "tools" / "exiftool.exe"
DATE_TAGS = ("DateTimeOriginal", "CreationDate", "CreateDate", "MediaCreateDate", "TrackCreateDate")
LIVE_TAGS = ("LivePhotoVideoIndex", "LivePhotoInfo", "StillImageTime", "LivePhotoAuto", "LivePhotoVitalityScore")
META_TAGS = ("FileType", "ContentIdentifier", "MediaGroupUUID", "Duration", *DATE_TAGS, *LIVE_TAGS)


class Stopped(Exception):
    """用户要求结束当前后台任务。"""


class Progress:
    def __init__(self, notify):
        self.stop = threading.Event()
        self.notify = notify
        self.last_update = 0.0

    def check(self):
        if self.stop.is_set():
            raise Stopped

    def show(self, message: str, current=0, total=0):
        self.check()
        now = time.monotonic()
        if now - self.last_update >= 0.1 or (total and current == total):
            self.notify(message, current, total)
            self.last_update = now


def linked(path: Path) -> bool:
    """跳过符号链接、目录联接及云占位等可能指向外部的重解析点。"""
    info = path.lstat()
    return bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def roots(source: Path, destination: Path) -> tuple[Path, Path]:
    if not source.is_absolute() or not destination.is_absolute():
        raise ValueError("请选择两个绝对路径。请先将 iPhone 资料复制到本地文件夹。")
    if not source.is_dir() or not destination.is_dir():
        raise ValueError("找不到文件夹。请分别选择已有的本地素材目录和归档目录。")
    src, dst = source.resolve(strict=True), destination.resolve(strict=True)
    if src == dst or src in dst.parents or dst in src.parents:
        raise ValueError("素材目录和归档目录必须分开，不能相同或相互包含。")
    if dst == Path(dst.anchor) or STATE_DIR in {p.casefold() for p in dst.parts}:
        raise ValueError("请选择单独的归档文件夹，不要选磁盘根目录或程序的记录目录。")
    return src, dst


def walk(folder: Path, progress: Progress, warnings: list[str]):
    """迭代式递归，保留无法访问的目录提示，绝不跟随目录联接。"""
    pending = [folder]
    while pending:
        progress.check()
        current = pending.pop()
        try:
            entries = sorted(current.iterdir(), key=lambda p: p.name.casefold())
        except OSError as exc:
            warnings.append(f"无法列出 {current} · {exc}")
            continue
        for path in entries:
            progress.check()
            if path.name.casefold() in {STATE_DIR, "$recycle.bin", "system volume information"}:
                continue
            try:
                if linked(path):
                    warnings.append(f"跳过链接或云占位文件 · {path}")
                elif path.is_dir():
                    pending.append(path)
                elif path.is_file():
                    yield path
            except OSError as exc:
                warnings.append(f"无法访问 {path} · {exc}")


@dataclass(frozen=True)
class File:
    path: Path
    size: int
    modified: int
    day: str
    date_source: str
    identifier: str = ""
    live_hint: bool = False
    seconds: float | None = None
    error: str = ""
    taken: str = ""
    node: int = 0

    @property
    def ext(self):
        return self.path.suffix.lower()

    @property
    def key(self):
        return self.path.parent, self.path.stem.casefold()

    @property
    def image(self):
        return self.ext in PICTURES


@dataclass
class Item:
    files: tuple[File, ...]
    category: str
    reason: str
    day: str = ""
    date_source: str = ""
    duplicate: str = ""
    checked: bool = True
    # 仅有相同文件名的候选，必须由用户选择合并或拆开。
    candidate: bool = False

    def __post_init__(self):
        self.day = self.day or self.files[0].day
        self.date_source = self.date_source or self.files[0].date_source
        if self.category == CHECK or self.duplicate:
            self.checked = False

    @property
    def size(self):
        return sum(f.size for f in self.files)

    @property
    def title(self):
        return self.files[0].path.stem if len(self.files) > 1 else self.files[0].path.name

    @property
    def video(self):
        return next((f for f in self.files if f.ext in VIDEOS), None)

    @property
    def relative(self):
        return Path(self.day, self.category)


def metadata(paths: list[Path], progress: Progress) -> dict[str, dict]:
    """用 ExifTool 的 UTF-8 参数流批量只读，避免命令行过长与中文路径丢失。"""
    if not META_TOOL.is_file():
        raise FileNotFoundError("缺少 tools\\exiftool.exe，请保留完整程序目录。")
    args = [str(META_TOOL), "-config", "", "-charset", "filename=utf8", "-j", "-n",
            "-api", "QuickTimeUTC=1", *("-" + key for key in META_TAGS), "-@", "-"]
    # Windows 普通文件名不含换行，额外防止特殊卷上的路径注入参数文件。
    if any("\n" in str(p) or "\r" in str(p) for p in paths):
        raise ValueError("检测到带换行符的路径，无法安全解析。")
    data = "".join(f"{p}\n" for p in paths).encode("utf-8")
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        deadline = time.monotonic() + META_TIMEOUT
        try:
            while True:
                progress.check()
                try:
                    out, err = proc.communicate(data, timeout=0.5)
                    break
                except subprocess.TimeoutExpired:
                    data = None
                    if time.monotonic() >= deadline:
                        raise TimeoutError("读取拍摄信息超时，请检查本地文件或分批导入。")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
    try:
        records = json.loads(out.decode("utf-8-sig"))
    except (ValueError, UnicodeError) as exc:
        detail = err.decode("utf-8", "replace").strip()[:220]
        raise RuntimeError(f"ExifTool 无法返回有效结果。{detail}") from exc
    if not isinstance(records, list) or not records:
        raise RuntimeError("ExifTool 没有读到任何素材，请检查文件权限。")
    return {os.path.normcase(os.path.normpath(row["SourceFile"])): row for row in records}


def read_file(path: Path, info: os.stat_result, meta: dict) -> File:
    """优先原始拍摄时间，再使用带时区的媒体创建时间，最后保留可见的回退提示。"""
    taken = datetime.fromtimestamp(info.st_mtime).isoformat(sep=" ", timespec="seconds")
    day, origin = taken[:10], "文件修改时间"
    for tag in DATE_TAGS:
        match = re.match(r"^(\d{4})[:\-](\d\d)[:\-](\d\d)", str(meta.get(tag, "")))
        if match:
            try:
                value = date(*map(int, match.groups()))
            except ValueError:
                continue
            if value.year > 1904:
                day, origin = value.isoformat(), tag
                clock = re.match(r"[T ]([01]\d|2[0-3]):([0-5]\d):([0-5]\d)", str(meta[tag])[10:])
                taken = day + (" " + ":".join(clock.groups()) if clock else "")
                break
    raw = meta.get("ContentIdentifier") or meta.get("MediaGroupUUID")
    try:
        identifier = UUID(str(raw).strip()) if raw else None
    except ValueError:
        identifier = None
    seconds = meta.get("Duration")
    if not isinstance(seconds, (int, float)) or not math.isfinite(seconds) or seconds <= 0:
        seconds = None
    error = ""
    if info.st_size == 0:
        error = "文件为空"
    elif path.suffix.lower() not in SIDECARS:
        if not meta or meta.get("Error") or not meta.get("FileType"):
            error = "无法确认媒体信息"
    return File(path, info.st_size, info.st_mtime_ns, day, origin,
                str(identifier) if identifier and identifier.int else "",
                bool(raw) or any(tag in meta for tag in LIVE_TAGS), seconds, error, taken, info.st_ino)


def collect(source: Path, progress: Progress, warnings: list[str]) -> list[File]:
    paths = []
    for path in walk(source, progress, warnings):
        if path.suffix.lower() in SUPPORTED:
            paths.append(path)
        progress.show(f"正在查找素材  ·  {len(paths):,} 个文件")
    result = []
    for start in range(0, len(paths), BATCH):
        batch = paths[start:start+BATCH]
        progress.show("读取拍摄日期和配对信息", start, len(paths))
        info = {}
        for path in batch:
            try:
                info[path] = path.stat()
            except OSError as exc:
                warnings.append(f"不能读取 {path} · {exc}")
        media = [p for p in info if p.suffix.lower() not in SIDECARS]
        rows = metadata(media, progress) if media else {}
        for path, stat_info in info.items():
            try:
                result.append(read_file(path, stat_info, rows.get(os.path.normcase(str(path)), {})))
            except (OSError, OverflowError, ValueError) as exc:
                warnings.append(f"文件时间不可用 {path} · {exc}")
    progress.show("拍摄信息已读取", len(paths), len(paths))
    return result


def classify(files: list[File]) -> list[Item]:
    """先在同目录、再在整个来源中找一对一的标识。冲突和弱证据留给人判断。"""
    output, used = [], set()
    media = [f for f in files if f.ext not in SIDECARS]
    by_name = defaultdict(list)
    for f in media:
        by_name[f.key].append(f)

    def accept(still: File, clip: File):
        output.append(Item((still, clip), LIVE, "照片与视频的 Apple 关联标识相同"))
        used.update((still, clip))

    for local in (True, False):
        groups = defaultdict(list)
        for f in media:
            if f.identifier and f not in used and (f.image or f.ext == ".mov"):
                key = (f.identifier, f.path.parent if local else None)
                groups[key].append(f)
        for members in groups.values():
            if len(members) == 2 and not any(f.error for f in members):
                still, clip = sorted(members, key=lambda f: not f.image)
                if still.image and clip.ext == ".mov":
                    accept(still, clip)

    for siblings in by_name.values():
        stills = [f for f in siblings if f not in used and f.image]
        clips = [f for f in siblings if f not in used and f.ext == ".mov"]
        if len(stills) == len(clips) == 1:
            a, b = stills[0], clips[0]
            if not (a.identifier and b.identifier) and not (a.error or b.error):
                output.append(Item((a, b), CHECK, "同目录同名，关联标识不完整。请预览后确认或拆开。", candidate=True))
                used.update((a, b))

    for f in files:
        if f in used:
            continue
        siblings = by_name[f.key]
        if f.error:
            output.append(Item((f,), CHECK, f.error))
        elif f.ext in SIDECARS:
            companion = next((s for s in siblings if s.image), None)
            if not companion and len(siblings) == 1:
                companion = siblings[0]
            output.append(Item((f,), EDIT, "保留原始编辑记录",
                               companion.day if companion else "",
                               "同名素材" if companion else ""))
        elif any((f.image and s.ext == ".mov") or (s.image and f.ext == ".mov") for s in siblings):
            output.append(Item((f,), CHECK, "同名素材的标识冲突或存在多个候选"))
        elif f.live_hint:
            output.append(Item((f,), CHECK, "含关联信息，未能唯一匹配另一半"))
        elif f.image:
            output.append(Item((f,), PHOTO, "未发现配套视频"))
        elif f.ext == ".mov" and (not f.seconds or f.seconds <= SHORT_MOV_SECONDS):
            output.append(Item((f,), CHECK, "短 MOV 或时长未知，请确认是否为独立视频"))
        else:
            output.append(Item((f,), VIDEO, "未发现实况配对信息"))
    return sorted(output, key=lambda item: (item.day, item.title.casefold()), reverse=True)
