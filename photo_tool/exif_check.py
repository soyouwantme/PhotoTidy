"""
EXIF 信息缺失检测：扫描指定目录下所有照片，报告缺失特定 EXIF 字段的文件。
"""
from pathlib import Path
from typing import Optional

import piexif

from photo_tool.common import get_image_paths

# 我们关心的 EXIF 字段定义：(ifd, tag_id, 显示名)
EXIF_FIELDS = [
    ("Exif", 36867, "拍摄时间"),       # DateTimeOriginal
    ("Exif", 37386, "焦距"),           # FocalLength
    ("Exif", 33434, "曝光时间"),       # ExposureTime
    ("Exif", 33437, "光圈"),           # FNumber
    ("Exif", 34855, "ISO"),            # ISOSpeedRatings
    ("0th",  271,   "相机品牌"),       # Make
    ("0th",  272,   "相机型号"),       # Model
    ("0th",  305,   "软件"),           # Software
    ("GPS",  1,     "GPS 纬度"),       # GPSLatitudeRef
    ("GPS",  2,     "GPS 经度"),       # GPSLongitudeRef (use lat as proxy)
    ("Exif", 37500, "MakerNote"),      # MakerNote
]

# field_key -> (ifd, tag_id, label)
FIELD_MAP = {f"{ifd}:{tag}": (ifd, tag, label) for ifd, tag, label in EXIF_FIELDS}

# 对外暴露的字段列表（供前端展示）
FIELD_LIST = [{"key": f"{ifd}:{tag}", "label": label} for ifd, tag, label in EXIF_FIELDS]


def _check_one(path: Path) -> dict:
    """检测单张照片缺失哪些 EXIF 字段，返回 {path, missing: [key, ...], no_exif: bool}"""
    try:
        exif_dict = piexif.load(str(path))
    except Exception:
        return {"path": str(path), "missing": [f[0] + ":" + str(f[1]) for f in [(ifd, tag) for ifd, tag, _ in EXIF_FIELDS]], "no_exif": True}

    missing = []
    for ifd, tag, _label in EXIF_FIELDS:
        ifd_data = exif_dict.get(ifd) or {}
        val = ifd_data.get(tag)
        if val is None or val == b"" or val == "":
            missing.append(f"{ifd}:{tag}")

    return {"path": str(path), "missing": missing, "no_exif": False}


def check_exif_stream(paths: list):
    """流式检测，yield dict（progress 或 result）。"""
    image_paths = get_image_paths(paths)
    total = len(image_paths)
    results = []
    for i, p in enumerate(image_paths):
        info = _check_one(p)
        if info["missing"]:
            results.append(info)
        yield {"type": "progress", "current": i + 1, "total": total}
    yield {"type": "result", "result": results, "fields": FIELD_LIST}
