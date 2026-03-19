"""
修正照片 EXIF 拍摄时间。
支持三种模式：偏移量、从文件名解析、手动指定。
"""
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Union

from .common import get_image_paths
from .exif import (
    EXIF_TIME_FORMAT,
    format_exif_datetime,
    get_datetime_original,
    parse_exif_datetime,
    set_exif_datetime,
)


def _parse_offset(offset_str: str) -> Optional[timedelta]:
    """解析偏移字符串，如 +2h, -30m, +1d。"""
    offset_str = offset_str.strip()
    if not offset_str:
        return None
    sign = 1
    if offset_str.startswith("+"):
        offset_str = offset_str[1:]
    elif offset_str.startswith("-"):
        sign = -1
        offset_str = offset_str[1:]
    match = re.match(r"^(\d+)([hdms])?$", offset_str.lower())
    if not match:
        return None
    num = int(match.group(1))
    unit = (match.group(2) or "h").lower()
    if unit == "h":
        delta = timedelta(hours=num)
    elif unit == "d":
        delta = timedelta(days=num)
    elif unit == "m":
        delta = timedelta(minutes=num)
    elif unit == "s":
        delta = timedelta(seconds=num)
    else:
        return None
    return delta if sign == 1 else -delta


def _parse_datetime_from_filename(path: Path, pattern: str) -> Optional[datetime]:
    """
    用正则从文件名解析日期时间。
    正则应包含至少两组捕获：日期(8位) 和 时间(6位)，如 (\\d{8})_(\\d{6})
    或一组 14 位数字 (\\d{14})。
    """
    name = path.stem
    m = re.search(pattern, name)
    if not m:
        return None
    groups = m.groups()
    if len(groups) >= 2:
        date_part = groups[0]  # YYYYMMDD
        time_part = groups[1]  # HHMMSS
        if len(date_part) == 8 and len(time_part) == 6:
            try:
                return datetime(
                    int(date_part[:4]),
                    int(date_part[4:6]),
                    int(date_part[6:8]),
                    int(time_part[:2]),
                    int(time_part[2:4]),
                    int(time_part[4:6]),
                )
            except ValueError:
                pass
    if len(groups) >= 1 and len(groups[0]) == 14:
        s = groups[0]
        try:
            return datetime(
                int(s[:4]),
                int(s[4:6]),
                int(s[6:8]),
                int(s[8:10]),
                int(s[10:12]),
                int(s[12:14]),
            )
        except ValueError:
            pass
    return None


def fix_time_preview(
    paths: List[Union[str, Path]],
    mode: str,
    *,
    offset: Optional[str] = None,
    pattern: Optional[str] = None,
    set_datetime_str: Optional[str] = None,
) -> List[dict]:
    """
    预览修正结果，不写文件。
    mode: "offset" | "from_filename" | "manual"
    返回 [{"path": str, "old_time": str|null, "new_time": str, "error": str|null}, ...]
    """
    image_paths = get_image_paths(paths)
    if not image_paths:
        return []

    if mode == "offset":
        delta = _parse_offset(offset or "") if offset else None
        if delta is None:
            return [{"path": str(p), "error": "无效的偏移量", "old_time": None, "new_time": None} for p in image_paths]
    elif mode == "from_filename":
        if not pattern:
            return [{"path": str(p), "error": "未提供正则", "old_time": None, "new_time": None} for p in image_paths]
    elif mode == "manual":
        if not set_datetime_str:
            return [{"path": str(p), "error": "未指定时间", "old_time": None, "new_time": None} for p in image_paths]
        try:
            manual_dt = datetime.strptime(set_datetime_str.strip(), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            try:
                manual_dt = datetime.strptime(set_datetime_str.strip(), "%Y:%m:%d %H:%M:%S")
            except ValueError:
                return [{"path": str(p), "error": "时间格式错误", "old_time": None, "new_time": None} for p in image_paths]
    else:
        return [{"path": str(p), "error": f"未知模式 {mode}", "old_time": None, "new_time": None} for p in image_paths]

    result: List[dict] = []
    for p in image_paths:
        row: dict = {"path": str(p), "old_time": None, "new_time": None, "error": None}
        old_dt = get_datetime_original(p)
        if old_dt:
            row["old_time"] = format_exif_datetime(old_dt)

        if mode == "offset":
            if old_dt is None:
                row["error"] = "无 EXIF 时间，无法偏移"
            else:
                new_dt = old_dt + delta
                row["new_time"] = format_exif_datetime(new_dt)
        elif mode == "from_filename":
            new_dt = _parse_datetime_from_filename(p, pattern)
            if new_dt is None:
                row["error"] = "文件名无法解析出时间"
            else:
                row["new_time"] = format_exif_datetime(new_dt)
        elif mode == "manual":
            row["new_time"] = format_exif_datetime(manual_dt)

        result.append(row)
    return result


def fix_time_execute(
    paths: List[Union[str, Path]],
    mode: str,
    *,
    offset: Optional[str] = None,
    pattern: Optional[str] = None,
    set_datetime_str: Optional[str] = None,
) -> List[dict]:
    """
    执行修正并写回文件。
    返回 [{"path": str, "success": bool, "error": str|null}, ...]
    """
    preview = fix_time_preview(paths, mode, offset=offset, pattern=pattern, set_datetime_str=set_datetime_str)
    result: List[dict] = []
    for row in preview:
        if row.get("error") or not row.get("new_time"):
            result.append({"path": row["path"], "success": False, "error": row.get("error") or "无新时间"})
            continue
        # 解析 new_time (EXIF 格式 YYYY:MM:DD HH:MM:SS)
        new_time_str = row["new_time"]
        raw = new_time_str.encode("utf-8") if isinstance(new_time_str, str) else new_time_str
        dt = parse_exif_datetime(raw)
        if not dt:
            result.append({"path": row["path"], "success": False, "error": "时间解析失败"})
            continue
        ok = set_exif_datetime(row["path"], dt)
        result.append({"path": row["path"], "success": ok, "error": None if ok else "写入失败"})
    return result
