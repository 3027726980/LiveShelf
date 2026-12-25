"""LHF · 2026-12-25 · 跨批次查重、复制或移动归档及按组撤销。"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from catalog import (CATEGORIES, LIVE, STATE_DIR, SUPPORTED, File, Item, Progress,
                     Stopped, classify, collect, linked, roots, walk)

CHUNK = 2 * 1024 * 1024
RECOVERY = "撤销暂存"
ORIGINALS, MOTIONS = "原片", "MOV"
COPY, MOVE = "copy", "move"
LOG_NAME = re.compile(r"\d{8}-\d{6}-\d{6}-[a-f0-9]{8}\.jsonl")


@dataclass(frozen=True)
class ArchiveOptions:
    """开始归档时冻结选项，避免操作过程中切换行为。"""
    move: bool = False
    split_live: bool = False

    @property
    def verb(self):
        return "移动" if self.move else "复制"

    def directories(self, item: Item) -> list[Path]:
        if self.split_live and item.category == LIVE and len(item.files) == 2:
            return [item.relative / (ORIGINALS if f.image else MOTIONS) for f in item.files]
        return [item.relative] * len(item.files)


@dataclass
class Plan:
    source: Path
    destination: Path
    items: list[Item]
    warnings: list[str]


@dataclass
class Result:
    title: str
    message: str
    issues: list[str]


def fingerprint(path: Path) -> tuple[int, int, int]:
    info = path.stat()
    if linked(path) or not stat.S_ISREG(info.st_mode):
        raise ValueError(f"跳过链接或非普通文件 · {path}")
    return info.st_size, info.st_mtime_ns, info.st_ino


def digest(path: Path, progress: Progress | None = None) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(CHUNK):
            if progress:
                progress.check()
            h.update(chunk)
    return h.hexdigest()


def unchanged(f: File):
    if fingerprint(f.path) != (f.size, f.modified, f.node):
        raise ValueError(f"文件自扫描后发生变化，请重新扫描 · {f.path.name}")


def duplicates(plan: Plan, progress: Progress):
    """仅对大小相同的候选读取完整内容。两件套必须同时存在于同一组才跳过。"""
    sizes = Counter(f.size for item in plan.items for f in item.files)
    existing = defaultdict(list)
    for path in walk(plan.destination, progress, plan.warnings):
        progress.show("检查归档中的已有素材")
        if path.suffix.lower() in SUPPORTED:
            try:
                size = path.stat().st_size
                if size in sizes:
                    existing[size].append(path)
            except OSError as exc:
                plan.warnings.append(f"无法检查已有文件 · {exc}")

    matches = defaultdict(set)
    for size, paths in existing.items():
        for path in paths:
            progress.show(f"校验已有素材  ·  {path.name}")
            try:
                # 将分目录的一对映射回共同的「日期 / 实况照片」，跨设置重复导入也能识别。
                parent = path.parent
                if parent.name in {ORIGINALS, MOTIONS} and parent.parent.name == LIVE:
                    parent = parent.parent
                matches[(size, digest(path, progress))].add((parent, path.stem.casefold()))
            except OSError as exc:
                plan.warnings.append(f"跳过无法读取的归档文件 · {exc}")

    seen = set()
    # 优先让确定分类的素材成为本批保留项，避免待确认项抢占唯一副本。
    for index, item in enumerate(sorted(plan.items, key=lambda i: not i.checked), 1):
        progress.show("比对重复内容", index, len(plan.items))
        if not all(sizes[f.size] > 1 or f.size in existing for f in item.files):
            continue
        try:
            keys = []
            for f in item.files:
                unchanged(f)
                keys.append((f.size, digest(f.path, progress)))
        except (OSError, ValueError) as exc:
            item.checked = False
            plan.warnings.append(f"跳过查重失败项 · {exc}")
            continue
        signature = tuple(keys)
        if set.intersection(*(matches[k] for k in keys)):
            item.duplicate = "归档中已有相同内容"
        elif signature in seen:
            item.duplicate = "本批次中另有相同素材"
        else:
            seen.add(signature)
        if item.duplicate:
            item.checked = False


def scan(source: Path, destination: Path, progress: Progress) -> Plan:
    source, destination = roots(source, destination)
    warnings = []
    files = collect(source, progress, warnings)
    progress.show("按 Apple 关联标识配对")
    plan = Plan(source, destination, classify(files), warnings)
    if plan.items:
        duplicates(plan, progress)
    return plan


def safe_dir(root: Path, relative: Path, create=False) -> Path:
    """只访问根目录内的真实子目录，不跟随整理后被替换的目录链接。"""
    if relative.is_absolute() or relative.drive or relative.root or ".." in relative.parts:
        raise ValueError("目录越界")
    if linked(root) or not root.is_dir() or root.resolve(strict=True) != root:
        raise ValueError(f"目录已改变 · {root}")
    current = root
    for component in relative.parts:
        if ":" in component or component.rstrip(" .") != component or Path(component).is_reserved():
            raise ValueError("目录名无效")
        current = current / component
        if create:
            current.mkdir(exist_ok=True)
        if linked(current) or not current.is_dir():
            raise ValueError(f"拒绝通过链接写入 · {current}")
    return current


def targets(dest: Path, item: Item, options: ArchiveOptions) -> list[Path]:
    """一组统一加序号，跨文件名配对时以照片名称为准。"""
    folders = [safe_dir(dest, sub, create=True) for sub in options.directories(item)]
    base = item.files[0].path.stem
    for number in range(1, 100001):
        stem = base if number == 1 else f"{base} ({number})"
        paths = [folder / (stem + f.path.suffix) for folder, f in zip(folders, item.files, strict=True)]
        if len(set(paths)) != len(paths):
            raise ValueError("分组中出现重复扩展名")
        if not any(os.path.lexists(path) for path in paths):
            return paths
    raise FileExistsError(f"同名文件过多 · {base}")


def stage(source: Path, f: File, output: Path, progress: Progress) -> tuple[Path, str]:
    """在目标盘独占创建临时副本，写入后回读。只在成功后交给发布步骤。"""
    safe_dir(source, f.path.parent.relative_to(source))
    unchanged(f)
    temp = output.parent / f".liveshelf-{uuid4().hex}.part"
    copied = hashlib.sha256()
    created = False
    try:
        with f.path.open("rb") as src, temp.open("xb") as dst:
            created = True
            while block := src.read(CHUNK):
                progress.check()
                dst.write(block)
                copied.update(block)
            dst.flush()
            os.fsync(dst.fileno())
        unchanged(f)
        if temp.stat().st_size != f.size or digest(temp, progress) != copied.hexdigest():
            raise OSError(f"副本校验失败 · {f.path.name}")
        os.utime(temp, ns=(temp.stat().st_atime_ns, f.modified))
        return temp, copied.hexdigest()
    except BaseException:
        if created:
            temp.unlink(missing_ok=True)
        raise


def check_saved(path: Path, record: dict, progress: Progress):
    """归档和撤销都要求路径仍指向同一份、内容未改变的文件。"""
    expected = record["size"], record["mtime"], record["node"]
    if (fingerprint(path) != expected or digest(path, progress) != record["sha256"]
            or fingerprint(path) != expected):
        raise ValueError(f"文件已改变，保留原位 · {path}")


def move_group(pairs: list[tuple[Path, Path]]):
    """Windows 同卷重命名不会覆盖现有目标。若中途失败，将已经完成的部分还原。"""
    moved = []
    try:
        for original, new in pairs:
            os.rename(original, new)
            moved.append((original, new))
    except OSError as exc:
        failures = []
        for original, new in reversed(moved):
            try:
                os.rename(new, original)
            except OSError as rollback:
                failures.append(f"{new} 无法退回 {original}，{rollback}")
        if failures:
            raise OSError("部分文件未能回退，请保留两边文件并核对。\n" + "\n".join(failures)) from exc
        raise


def store_record(history, mode: str, source: Path, records: list[dict]):
    """组内所有文件的原始位置和指纹落盘后，才能执行移动。"""
    entry = {"mode": mode, "files": records}
    if mode == MOVE:
        entry["source"] = str(source)
    history.write(json.dumps(entry, ensure_ascii=False) + "\n")
    history.flush()
    os.fsync(history.fileno())


def archive(plan: Plan, items: list[Item], options: ArchiveOptions, progress: Progress) -> Result:
    if not items or any(i.duplicate for i in items):
        raise ValueError("请先选取可归档的非重复素材。")
    source, dest = roots(plan.source, plan.destination)
    if (source, dest) != (plan.source, plan.destination):
        raise ValueError("目录位置已经改变，请重新扫描。")
    direct = options.move and source.stat().st_dev == dest.stat().st_dev
    if not direct and shutil.disk_usage(dest).free < sum(item.size for item in items):
        raise OSError("归档盘剩余空间不足，请减少勾选或更换目录。")
    state = safe_dir(dest, Path(STATE_DIR), create=True)
    name = datetime.now().strftime("%Y%m%d-%H%M%S-%f-") + uuid4().hex[:8] + ".jsonl"
    written, completed, cancelled, issues = 0, 0, False, []
    with (state / name).open("x", encoding="utf-8") as history:
        for index, item in enumerate(items):
            temps, pairs, records = [], [], []
            try:
                progress.show(f"正在{options.verb}  ·  {item.title}", index, len(items))
                paths = targets(dest, item, options)
                for f, target in zip(item.files, paths, strict=True):
                    relative = f.path.relative_to(source)
                    if direct:
                        safe_dir(source, relative.parent)
                        unchanged(f)
                        ready, sha = f.path, digest(f.path, progress)
                        unchanged(f)
                    else:
                        ready, sha = stage(source, f, target, progress)
                        temps.append(ready)
                    size, modified, node = fingerprint(ready)
                    record = {"path": target.relative_to(dest).as_posix(), "sha256": sha,
                              "size": size, "mtime": modified, "node": node}
                    if options.move:
                        record["origin"] = relative.as_posix()
                    pairs.append((ready, target))
                    records.append(record)

                for f in item.files:
                    unchanged(f)
                progress.check()
                # 同卷移动先记账。复制及跨卷移动先发布已校验的临时副本。
                if direct:
                    store_record(history, MOVE, source, records)
                move_group(pairs)
                written += len(paths)
                if not direct:
                    store_record(history, MOVE if options.move else COPY, source, records)
                if options.move and not direct:
                    # 跨盘先核实整组目标和来源，停止或校验失败时宁可保留两份。
                    for f, target, record in zip(item.files, paths, records, strict=True):
                        check_saved(target, record, progress)
                        unchanged(f)
                        if digest(f.path, progress) != record["sha256"]:
                            raise ValueError(f"源文件已变化，未移除 · {f.path}")
                    progress.check()
                    for f, target, record in zip(item.files, paths, records, strict=True):
                        safe_dir(source, f.path.parent.relative_to(source))
                        safe_dir(dest, target.parent.relative_to(dest))
                        unchanged(f)
                        if fingerprint(target) != (record["size"], record["mtime"], record["node"]):
                            raise ValueError(f"目标已改变，保留来源 · {f.path}")
                        f.path.unlink()
                completed += 1
            except Stopped:
                cancelled = True
                break
            except (OSError, ValueError) as exc:
                issues.append(f"{item.title} · {exc}")
                break
            finally:
                for temp in temps:
                    try:
                        temp.unlink(missing_ok=True)
                    except OSError as exc:
                        issues.append(f"未能清理临时副本 · {exc}")
    title = "归档已停止" if cancelled or issues else "归档完成"
    note = "已完成的移动可通过「撤销上次归档」恢复。" if options.move else "源文件已保留。"
    if options.move and written > sum(len(i.files) for i in items[:completed]):
        note += "\n最后一组可能仍保留部分来源，请核对两边的文件。"
    return Result(title, f"{options.verb}完成 {completed} / {len(items)} 组，归档写入 {written} 个文件。\n"
                         f"{note}\n归档位置为 {dest}", issues)


def last_batch(destination: Path) -> Path | None:
    if not destination.is_absolute() or not destination.is_dir():
        raise ValueError("请先选择归档目录。")
    root = destination.resolve(strict=True)
    if not (root / STATE_DIR).is_dir():
        return None
    state = safe_dir(root, Path(STATE_DIR))
    return next((p for p in sorted(state.glob("*.jsonl"), reverse=True)
                 if LOG_NAME.fullmatch(p.name) and not linked(p) and p.is_file() and p.stat().st_size), None)


def parse_entry(line: str) -> tuple[Path | None, list[dict]]:
    """识别旧版单文件复制记录，拒绝未知模式和非法来源路径。"""
    data = json.loads(line)
    if not isinstance(data, dict):
        raise ValueError("批次记录格式有误")
    if "files" not in data and "mode" not in data:
        return None, [data]
    group = data.get("files")
    if not isinstance(group, list) or len(group) not in (1, 2) or not all(isinstance(r, dict) for r in group):
        raise ValueError("归档组格式不正确")
    if data.get("mode") == COPY:
        return None, group
    if data.get("mode") != MOVE or not isinstance(data.get("source"), str):
        raise ValueError("无法识别归档方式")
    source = Path(data["source"])
    if not source.is_absolute() or ".." in source.parts:
        raise ValueError("记录中的来源目录不合法")
    return source, group


def batch_source(batch: Path) -> Path | None:
    with batch.open(encoding="utf-8") as records:
        return parse_entry(records.readline())[0]


def file_in(root: Path, rel: Path, *, archived=False, create=False) -> Path:
    """只还原归档支持的文件，拒绝路径回退、链接和 Windows 备用数据流。"""
    if (rel.drive or rel.root or ".." in rel.parts or rel.suffix.lower() not in SUPPORTED
            or ":" in rel.name or rel.is_reserved() or rel.name != rel.name.rstrip(" .")):
        raise ValueError("记录中的路径不合法")
    if archived:
        split = len(rel.parts) == 4 and rel.parts[1] == LIVE and rel.parts[2] in {ORIGINALS, MOTIONS}
        if ((len(rel.parts) != 3 and not split) or rel.parts[1] not in CATEGORIES
                or not re.fullmatch(r"\d{4}-\d\d-\d\d", rel.parts[0])):
            raise ValueError("记录中的分类目录不合法")
    return safe_dir(root, rel.parent, create=create) / rel.name


def restore_group(root: Path, source: Path | None, recovery: Path, records: list[dict],
                  progress: Progress) -> tuple[int, int]:
    """组内先核对所有成员。跨盘撤销先恢复并校验原件，再把归档副本移入暂存。"""
    restore, retire, temps = [], [], []
    try:
        for record in records:
            relative = Path(record["path"])
            current = file_in(root, relative, archived=True)
            saved = file_in(recovery, relative, archived=True, create=True)
            origin = None
            if source:
                origin = file_in(source, Path(record["origin"]), create=True)
                if origin.suffix.lower() != current.suffix.lower():
                    raise ValueError("原始文件类型与归档不符")
            exists = os.path.lexists(current)
            if not exists and saved.exists():
                continue
            if origin and os.path.lexists(origin):
                # 中断后可能两边都有文件，只有确认是同一份内容才允许暂存多余副本。
                if (fingerprint(origin)[0] != record["size"] or
                        digest(origin, progress) != record["sha256"]):
                    raise ValueError(f"原位置已被占用，整组保持原位 · {origin}")
                if not exists:
                    continue
                origin = None
            check_saved(current, record, progress)
            if origin and root.stat().st_dev == source.stat().st_dev:
                restore.append((current, origin))
                continue
            if os.path.lexists(saved):
                raise FileExistsError(f"暂存区已有同名文件 · {saved}")
            if origin:
                file = File(current, record["size"], record["mtime"], "", "", node=record["node"])
                temp, sha = stage(root, file, origin, progress)
                temps.append(temp)
                if sha != record["sha256"]:
                    raise ValueError(f"恢复校验失败 · {current}")
                restore.append((temp, origin))
            retire.append((current, saved))
        progress.check()
        move_group(restore + retire)
        return len(restore), len(retire)
    finally:
        for temp in temps:
            temp.unlink(missing_ok=True)


def undo(destination: Path, batch: Path, source: Path | None, progress: Progress) -> Result:
    """只处理确认窗口所示的最近批次，旧版复制记录继续采用暂存撤销。"""
    root = destination.resolve(strict=True)
    if (not LOG_NAME.fullmatch(batch.name) or batch != last_batch(root)
            or batch_source(batch) != source):
        raise ValueError("归档记录已更改，请重新确认。")
    if source and roots(source, root) != (source, root):
        raise ValueError("来源目录发生变化，不能自动恢复。")
    state = safe_dir(root, Path(STATE_DIR))
    recovery = safe_dir(state, Path(RECOVERY, batch.stem), create=True)
    restored, retained, issues = 0, 0, []
    lines = batch.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines, 1):
        progress.show("核对并撤销归档", index, len(lines))
        try:
            original, members = parse_entry(line)
            if original != source:
                raise ValueError("来源目录与已确认的批次不符")
            count, parked = restore_group(root, source, recovery, members, progress)
            restored += count
            retained += parked
        except (OSError, ValueError, KeyError, TypeError) as exc:
            issues.append(f"第 {index} 组 · {exc}")
    message = f"恢复原位 {restored} 个文件，暂存 {retained} 个文件，跳过 {len(issues)} 组。"
    if retained:
        message += f"\n暂存目录仍占磁盘空间，位置为 {recovery}"
    if not issues:
        os.rename(batch, batch.with_suffix(".undone"))
    else:
        message += "\n记录已保留，处理冲突后可重试撤销。"
    return Result("撤销完成" if not issues else "部分素材未撤销", message, issues)
