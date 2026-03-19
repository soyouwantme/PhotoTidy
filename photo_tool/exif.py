"""
EXIF 读写与时间格式转换。
时间格式采用 EXIF 标准：YYYY:MM:DD HH:MM:SS（冒号分隔）。
"""
from datetime import datetime
from pathlib import Path
from typing import Optional, Union

import piexif

# EXIF 时间相关 tag
EXIF_DATETIME_ORIGINAL = 36867  # DateTimeOriginal
EXIF_DATETIME_DIGITIZED = 36868  # DateTimeDigitized
IMAGE_DATETIME = 306  # DateTime (0th IFD)

EXIF_TIME_FORMAT = "%Y:%m:%d %H:%M:%S"


def _ensure_exif_dict(exif_dict: dict) -> dict:
    """确保 exif_dict 包含 Exif IFD，便于写入时间。"""
    if "Exif" not in exif_dict or exif_dict["Exif"] is None:
        exif_dict["Exif"] = {}
    if "0th" not in exif_dict or exif_dict["0th"] is None:
        exif_dict["0th"] = {}
    return exif_dict


def parse_exif_datetime(value: bytes) -> Optional[datetime]:
    """将 EXIF 时间字符串（bytes）解析为 datetime。"""
    if not value:
        return None
    try:
        s = value.decode("utf-8") if isinstance(value, bytes) else value
        return datetime.strptime(s.strip(), EXIF_TIME_FORMAT)
    except (ValueError, TypeError, AttributeError):
        return None


def format_exif_datetime(dt: datetime) -> str:
    """将 datetime 格式化为 EXIF 时间字符串。"""
    return dt.strftime(EXIF_TIME_FORMAT)


def get_datetime_original(path: Union[str, Path]) -> Optional[datetime]:
    """
    读取照片的 EXIF DateTimeOriginal。
    若不存在则尝试 DateTime (0th) 或 DateTimeDigitized。
    """
    path = Path(path)
    if not path.is_file():
        return None
    try:
        exif_dict = piexif.load(str(path))
    except Exception:
        return None

    # 优先 DateTimeOriginal
    exif_ifd = exif_dict.get("Exif") or {}
    raw = exif_ifd.get(EXIF_DATETIME_ORIGINAL)
    if raw:
        dt = parse_exif_datetime(raw)
        if dt:
            return dt
    raw = exif_ifd.get(EXIF_DATETIME_DIGITIZED)
    if raw:
        dt = parse_exif_datetime(raw)
        if dt:
            return dt
    # 0th IFD DateTime
    zeroth = exif_dict.get("0th") or {}
    raw = zeroth.get(IMAGE_DATETIME)
    if raw:
        dt = parse_exif_datetime(raw)
        if dt:
            return dt
    return None


def set_exif_datetime(
    path: Union[str, Path],
    dt: datetime,
    *,
    update_datetime: bool = True,
    update_datetime_digitized: bool = True,
    update_image_datetime: bool = True,
) -> bool:
    """
    将指定时间写入照片的 EXIF 时间字段。
    默认同时更新 DateTimeOriginal、DateTimeDigitized、DateTime(0th)。
    """
    path = Path(path)
    if not path.is_file():
        return False
    value = format_exif_datetime(dt)
    value_bytes = value.encode("utf-8")

    try:
        exif_dict = piexif.load(str(path))
    except Exception:
        exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}, "thumbnail": None}

    exif_dict = _ensure_exif_dict(exif_dict)

    if update_datetime:
        exif_dict["Exif"][EXIF_DATETIME_ORIGINAL] = value_bytes
    if update_datetime_digitized:
        exif_dict["Exif"][EXIF_DATETIME_DIGITIZED] = value_bytes
    if update_image_datetime:
        exif_dict["0th"][IMAGE_DATETIME] = value_bytes

    try:
        exif_bytes = piexif.dump(exif_dict)
        piexif.insert(exif_bytes, str(path))
        return True
    except Exception:
        return False


def load_exif(path: Union[str, Path]) -> Optional[dict]:
    """加载照片的完整 EXIF 数据，失败返回 None。"""
    path = Path(path)
    if not path.is_file():
        return None
    try:
        return piexif.load(str(path))
    except Exception:
        return None


def has_exif(path: Union[str, Path]) -> bool:
    """判断文件是否包含可读 EXIF。"""
    return load_exif(path) is not None
