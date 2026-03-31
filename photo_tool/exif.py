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


# ---------- EXIF 数据类型转换（用于 JSON 序列化） ----------


def exif_value_to_json(value):
    """将 EXIF 值转换为 JSON 友好的格式。"""
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8").rstrip("\x00")
        except UnicodeDecodeError:
            import base64

            return base64.b64encode(value).decode("ascii")
    if isinstance(value, tuple) and len(value) == 2:
        # RATIONAL 或 SRATIONAL
        return [int(value[0]), int(value[1])]
    if isinstance(value, int):
        return value
    return str(value)


def json_value_to_exif(value, tag_id: int, ifd_name: str):
    """将 JSON 值转换回 EXIF 格式。"""
    if isinstance(value, list) and len(value) == 2:
        # RATIONAL 或 SRATIONAL
        return (int(value[0]), int(value[1]))
    if isinstance(value, str):
        return value.encode("utf-8")
    return value


# ---------- 完整 EXIF 读写 ----------


def load_exif_for_json(path: Union[str, Path]) -> Optional[dict]:
    """
    加载 EXIF 数据并转换为 JSON 友好格式。
    返回结构: {"0th": {...}, "Exif": {...}, "GPS": {...}, "1st": {...}}
    """
    exif_dict = load_exif(path)
    if exif_dict is None:
        return None

    result = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}}

    for ifd_name in ["0th", "Exif", "GPS", "1st"]:
        ifd = exif_dict.get(ifd_name) or {}
        for tag_id, value in ifd.items():
            # 将 tag_id 转换为可读名称（如果可能）
            tag_name = _get_tag_name(ifd_name, tag_id)
            result[ifd_name][tag_name] = exif_value_to_json(value)

    return result


def _get_tag_name(ifd_name: str, tag_id: int) -> str:
    """获取 EXIF 标签名称。"""
    try:
        if ifd_name == "0th":
            return piexif.TAGS["Image"].get(tag_id, {}).get("name", str(tag_id))
        elif ifd_name == "Exif":
            return piexif.TAGS["Exif"].get(tag_id, {}).get("name", str(tag_id))
        elif ifd_name == "GPS":
            return piexif.TAGS["GPSInfo"].get(tag_id, {}).get("name", str(tag_id))
        elif ifd_name == "1st":
            return piexif.TAGS["Thumbnail"].get(tag_id, {}).get("name", str(tag_id))
    except Exception:
        pass
    return str(tag_id)


def _get_tag_id(ifd_name: str, tag_name: str) -> Optional[int]:
    """根据标签名称获取 tag_id。"""
    try:
        if ifd_name == "0th":
            tags = piexif.TAGS["Image"]
        elif ifd_name == "Exif":
            tags = piexif.TAGS["Exif"]
        elif ifd_name == "GPS":
            tags = piexif.TAGS["GPSInfo"]
        elif ifd_name == "1st":
            tags = piexif.TAGS["Thumbnail"]
        else:
            return None

        for tag_id, info in tags.items():
            if info.get("name") == tag_name:
                return tag_id
    except Exception:
        pass

    # 尝试直接解析为数字
    try:
        return int(tag_name)
    except ValueError:
        return None


def save_exif_from_json(
    path: Union[str, Path],
    exif_data: dict,
    backup: bool = True,
) -> dict:
    """
    从 JSON 格式保存 EXIF 数据到图片。

    Args:
        path: 图片路径
        exif_data: EXIF 数据对象 {"0th": {...}, "Exif": {...}, ...}
        backup: 是否创建备份

    Returns:
        {"success": bool, "message": str, "backup_path": str|None}
    """
    path = Path(path)
    if not path.is_file():
        return {"success": False, "message": "文件不存在", "backup_path": None}

    backup_path = None

    # 创建备份
    if backup:
        backup_dir = path.parent / "backup"
        try:
            backup_dir.mkdir(parents=True, exist_ok=True)
            import shutil
            from datetime import datetime

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = backup_dir / f"{path.name}.backup.{timestamp}"
            shutil.copy2(path, backup_path)
            backup_path = str(backup_path)
        except Exception as e:
            return {
                "success": False,
                "message": f"备份失败: {e}",
                "backup_path": None,
            }

    try:
        # 加载现有 EXIF 或创建新的
        exif_dict = load_exif(path)
        if exif_dict is None:
            exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}, "thumbnail": None}

        # 确保所有 IFD 存在
        for ifd_name in ["0th", "Exif", "GPS", "1st"]:
            if ifd_name not in exif_dict or exif_dict[ifd_name] is None:
                exif_dict[ifd_name] = {}

        # 更新数据
        for ifd_name, tags in exif_data.items():
            if ifd_name not in exif_dict or ifd_name == "thumbnail":
                continue
            for tag_name, value in tags.items():
                tag_id = _get_tag_id(ifd_name, tag_name)
                if tag_id is None:
                    continue

                # 转换值为 EXIF 格式
                if isinstance(value, list) and len(value) == 2:
                    # RATIONAL
                    exif_dict[ifd_name][tag_id] = (int(value[0]), int(value[1]))
                elif isinstance(value, str):
                    exif_dict[ifd_name][tag_id] = value.encode("utf-8")
                elif isinstance(value, int):
                    exif_dict[ifd_name][tag_id] = value
                elif isinstance(value, list) and len(value) == 3:
                    # GPS 坐标数组 [[d,1], [m,1], [s,1]]
                    exif_dict[ifd_name][tag_id] = [
                        (int(v[0]), int(v[1])) if isinstance(v, list) else (int(v), 1)
                        for v in value
                    ]

        # 写入文件
        exif_bytes = piexif.dump(exif_dict)
        piexif.insert(exif_bytes, str(path))

        return {
            "success": True,
            "message": "保存成功",
            "backup_path": backup_path,
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"保存失败: {e}",
            "backup_path": backup_path,
        }


# 常用 EXIF 字段名称映射（用于前端显示）
EXIF_FIELD_LABELS = {
    # 0th IFD
    "ImageWidth": "图像宽度",
    "ImageLength": "图像高度",
    "Make": "相机厂商",
    "Model": "相机型号",
    "DateTime": "修改时间",
    "ImageDescription": "图像描述",
    "Copyright": "版权",
    "Artist": "作者",
    "Software": "软件",
    # Exif IFD
    "DateTimeOriginal": "拍摄时间",
    "DateTimeDigitized": "数字化时间",
    "FNumber": "光圈值",
    "ExposureTime": "曝光时间",
    "ISOSpeedRatings": "ISO",
    "FocalLength": "焦距",
    "Flash": "闪光灯",
    "ExposureProgram": "曝光程序",
    "MeteringMode": "测光模式",
    "WhiteBalance": "白平衡",
    "ExposureBiasValue": "曝光补偿",
    "MaxApertureValue": "最大光圈",
    "SubjectDistance": "主体距离",
    # GPS IFD
    "GPSLatitude": "纬度",
    "GPSLongitude": "经度",
    "GPSAltitude": "海拔",
    "GPSLatitudeRef": "纬度参考",
    "GPSLongitudeRef": "经度参考",
}
