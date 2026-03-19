"""
按拍摄时间批量重命名照片。
优先 EXIF DateTimeOriginal，无则回退 DateTime；可选使用文件 mtime 作为 fallback。
支持原地重命名或复制到新目录后重命名。
"""
import shutil
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Union

from .common import get_image_paths
from .exif import get_datetime_original

# 默认命名格式：YYYY-MM-DD_HH-MM-SS
RENAME_DATETIME_FORMAT = "%Y-%m-%d_%H-%M-%S"

# 用户友好格式 -> Python strftime 映射（长串优先，避免 YY 先于 YYYY 匹配）
_FORMAT_MAP = [
    ("YYYY", "%Y"),
    ("YY",   "%y"),
    ("MM",   "%m"),
    ("DD",   "%d"),
    ("HH",   "%H"),
    ("mm",   "%M"),
    ("ss",   "%S"),
]


def user_format_to_strftime(fmt: str) -> str:
    """将用户输入的格式（如 YYYY-MM-DD HH:mm:ss）转换为 Python strftime 格式。"""
    result = fmt
    for token, code in _FORMAT_MAP:
        result = result.replace(token, code)
    return result


def _get_capture_time(path: Path, fallback_mtime: bool) -> Optional[datetime]:
    """获取拍摄时间：优先 EXIF，fallback_mtime 时用文件 mtime。"""
    dt = get_datetime_original(path)
    if dt is not None:
        return dt
    if fallback_mtime:
        try:
            mtime = path.stat().st_mtime
            return datetime.fromtimestamp(mtime)
        except OSError:
            pass
    return None


def _build_new_name(
    path: Path,
    dt: datetime,
    keep_original_name: bool,
    used_base_names: dict,
    dest_dir: Optional[Path] = None,
    strftime_fmt: str = RENAME_DATETIME_FORMAT,
) -> str:
    """
    生成新文件名。同一秒多张用 _2, _3 后缀。
    used_base_names: 目标目录下已用的 base_name -> count，用于生成 _2, _3...
    dest_dir: 若指定，则以 dest_dir 作为冲突检测的目录键。
    """
    base = dt.strftime(strftime_fmt)
    if keep_original_name:
        base = f"{base}_{path.stem}"
    ext = path.suffix.lower()
    dir_key = dest_dir if dest_dir is not None else path.parent
    key = (dir_key, base)
    count = used_base_names.get(key, 0)
    used_base_names[key] = count + 1
    if count == 0:
        return f"{base}{ext}"
    return f"{base}_{count + 1}{ext}"


def rename_preview_stream(
    paths: Union[str, Path, List[Union[str, Path]]],
    *,
    keep_original_name: bool = False,
    fallback_mtime: bool = False,
    copy_to_dir: Optional[Union[str, Path]] = None,
    name_format: Optional[str] = None,
    limit: int = 50,
):
    """
    流式预览，每处理一张 yield：
      {"done": int, "total": int, "path": str, "new_path": str|null, "error": str|null}
    最多处理 limit 张，最后 yield {"done": total, "total": total, "finished": True}
    """
    image_paths = get_image_paths(paths)
    total = len(image_paths)
    if total == 0:
        yield {"done": 0, "total": 0, "finished": True}
        return

    strftime_fmt = user_format_to_strftime(name_format) if name_format else RENAME_DATETIME_FORMAT
    dest_dir = Path(copy_to_dir) if copy_to_dir else None
    used_base_names: dict = {}

    for i, p in enumerate(image_paths[:limit]):
        dt = _get_capture_time(p, fallback_mtime)
        if dt is None:
            yield {"done": i + 1, "total": total, "path": str(p), "new_path": None, "error": "无 EXIF 时间且未启用文件时间回退"}
            continue
        new_name = _build_new_name(p, dt, keep_original_name, used_base_names, dest_dir, strftime_fmt)
        new_path = (dest_dir / new_name) if dest_dir else (p.parent / new_name)
        if dest_dir is None and new_path.resolve() == p.resolve():
            yield {"done": i + 1, "total": total, "path": str(p), "new_path": str(p), "error": None}
        else:
            yield {"done": i + 1, "total": total, "path": str(p), "new_path": str(new_path), "error": None}

    yield {"done": min(limit, total), "total": total, "finished": True}


def rename_preview(
    paths: Union[str, Path, List[Union[str, Path]]],
    *,
    keep_original_name: bool = False,
    fallback_mtime: bool = False,
    copy_to_dir: Optional[Union[str, Path]] = None,
    name_format: Optional[str] = None,
) -> List[dict]:
    """
    预览重命名结果，不执行。
    name_format: 用户友好格式字符串（如 YYYY-MM-DD HH:mm:ss），为空则用默认格式。
    copy_to_dir: 若指定，则预览复制到该目录后的新路径（不修改原文件）。
    返回 [{"path": str, "new_path": str|null, "error": str|null}, ...]
    """
    image_paths = get_image_paths(paths)
    if not image_paths:
        return []

    strftime_fmt = user_format_to_strftime(name_format) if name_format else RENAME_DATETIME_FORMAT
    dest_dir = Path(copy_to_dir) if copy_to_dir else None
    used_base_names: dict = {}
    result: List[dict] = []
    for p in image_paths:
        row: dict = {"path": str(p), "new_path": None, "error": None}
        dt = _get_capture_time(p, fallback_mtime)
        if dt is None:
            row["error"] = "无 EXIF 时间且未启用文件时间回退"
            result.append(row)
            continue
        new_name = _build_new_name(p, dt, keep_original_name, used_base_names, dest_dir, strftime_fmt)
        new_path = (dest_dir / new_name) if dest_dir else (p.parent / new_name)
        if dest_dir is None and new_path.resolve() == p.resolve():
            row["new_path"] = str(p)
        else:
            row["new_path"] = str(new_path)
        result.append(row)
    return result


def _resolve_conflicts(preview: List[dict]) -> None:
    """
    处理冲突：若 new_path 已存在或已被其他行占用，则改为 base_2, base_3...
    原地修改 preview 中的 new_path，保证每个目标唯一。
    """
    assigned: set = set()
    for row in preview:
        if row.get("error") or not row.get("new_path"):
            continue
        path = Path(row["path"])
        new_path = Path(row["new_path"])
        parent = new_path.parent
        base = new_path.stem
        ext = new_path.suffix
        n = 2
        while (
            (new_path.exists() and new_path.resolve() != path.resolve())
            or (str(new_path) in assigned and new_path.resolve() != path.resolve())
        ):
            new_path = parent / f"{base}_{n}{ext}"
            n += 1
        assigned.add(str(new_path))
        row["new_path"] = str(new_path)


def rename_execute_stream(
    paths: Union[str, Path, List[Union[str, Path]]],
    *,
    keep_original_name: bool = False,
    fallback_mtime: bool = False,
    copy_to_dir: Optional[Union[str, Path]] = None,
    name_format: Optional[str] = None,
    copy_cache: Optional[dict] = None,
):
    """
    流式执行，分三个阶段 yield 进度：

    阶段1 扫描 EXIF：
      {"stage": "scan", "done": int, "total": int}
    阶段2 冲突检测：
      {"stage": "conflict", "done": int, "total": int}
    阶段3 执行：
      {"stage": "execute", "done": int, "total": int,
       "path": str, "new_path": str|null, "success": bool, "error": str|null, "cached": bool}

    每阶段开始前 yield {"stage": X, "phase": "start", "total": int}
    每阶段结束后 yield {"stage": X, "phase": "done"}
    最终 yield {"finished": True}
    """
    # ── 阶段1：扫描 EXIF ──────────────────────────────────────────
    image_paths = get_image_paths(paths)
    total = len(image_paths)
    yield {"stage": "scan", "phase": "start", "total": total}

    strftime_fmt = user_format_to_strftime(name_format) if name_format else RENAME_DATETIME_FORMAT
    dest_dir = Path(copy_to_dir) if copy_to_dir else None
    used_base_names: dict = {}
    preview: List[dict] = []

    for i, p in enumerate(image_paths):
        row: dict = {"path": str(p), "new_path": None, "error": None, "no_exif": False}
        dt = _get_capture_time(p, fallback_mtime)
        if dt is None:
            if dest_dir is not None:
                # copy 模式：无 EXIF 文件放到 no_exif 子目录，保留原文件名
                row["new_path"] = str(dest_dir / "no_exif" / p.name)
                row["no_exif"] = True
            else:
                row["error"] = "无 EXIF 时间且未启用文件时间回退"
        else:
            new_name = _build_new_name(p, dt, keep_original_name, used_base_names, dest_dir, strftime_fmt)
            new_path = (dest_dir / new_name) if dest_dir else (p.parent / new_name)
            if dest_dir is None and new_path.resolve() == p.resolve():
                row["new_path"] = str(p)
            else:
                row["new_path"] = str(new_path)
        preview.append(row)
        yield {"stage": "scan", "done": i + 1, "total": total}

    yield {"stage": "scan", "phase": "done"}

    # ── 阶段2：冲突检测 ───────────────────────────────────────────
    yield {"stage": "conflict", "phase": "start", "total": total}
    assigned: set = set()
    for i, row in enumerate(preview):
        if not row.get("error") and row.get("new_path"):
            path = Path(row["path"])
            new_path = Path(row["new_path"])
            parent = new_path.parent
            base = new_path.stem
            ext = new_path.suffix
            n = 2
            while (
                (new_path.exists() and new_path.resolve() != path.resolve())
                or (str(new_path) in assigned and new_path.resolve() != path.resolve())
            ):
                new_path = parent / f"{base}_{n}{ext}"
                n += 1
            assigned.add(str(new_path))
            row["new_path"] = str(new_path)
        yield {"stage": "conflict", "done": i + 1, "total": total}

    yield {"stage": "conflict", "phase": "done"}

    # ── 阶段3：执行 ───────────────────────────────────────────────
    if copy_to_dir:
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
            (dest_dir / "no_exif").mkdir(parents=True, exist_ok=True)
        except OSError as e:
            yield {"stage": "execute", "phase": "start", "total": total}
            for i, row in enumerate(preview):
                yield {"stage": "execute", "done": i + 1, "total": total, "path": row["path"], "new_path": None, "success": False, "error": str(e), "cached": False}
            yield {"stage": "execute", "phase": "done"}
            yield {"finished": True}
            return

    yield {"stage": "execute", "phase": "start", "total": total}
    for i, row in enumerate(preview):
        if row.get("error"):
            yield {"stage": "execute", "done": i + 1, "total": total, "path": row["path"], "new_path": None, "success": False, "error": row["error"], "cached": False}
            continue
        src = Path(row["path"])
        new_p = row["new_path"]
        if not new_p:
            yield {"stage": "execute", "done": i + 1, "total": total, "path": row["path"], "new_path": None, "success": False, "error": "无目标路径", "cached": False}
            continue
        if not copy_to_dir and Path(new_p).resolve() == src.resolve():
            yield {"stage": "execute", "done": i + 1, "total": total, "path": row["path"], "new_path": row["path"], "success": True, "error": None, "cached": False}
            continue
        if copy_to_dir and copy_cache is not None:
            key = str(src.resolve())
            cached = copy_cache.get(key)
            if cached:
                try:
                    mtime = src.stat().st_mtime
                except OSError:
                    mtime = None
                dest_exists = cached.get("dest_path") and Path(cached["dest_path"]).exists()
                if mtime is not None and cached.get("mtime") == mtime and dest_exists:
                    yield {"stage": "execute", "done": i + 1, "total": total, "path": row["path"], "new_path": cached["dest_path"], "success": True, "error": None, "cached": True}
                    continue
        try:
            if copy_to_dir:
                shutil.copy2(str(src), new_p)
            else:
                src.rename(new_p)
            yield {"stage": "execute", "done": i + 1, "total": total, "path": row["path"], "new_path": new_p, "success": True, "error": None, "cached": False, "no_exif": row.get("no_exif", False)}
        except OSError as e:
            yield {"stage": "execute", "done": i + 1, "total": total, "path": row["path"], "new_path": new_p, "success": False, "error": str(e), "cached": False}

    yield {"stage": "execute", "phase": "done"}
    yield {"finished": True}
