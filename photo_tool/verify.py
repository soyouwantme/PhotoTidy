"""
验证照片是否损坏（能否完整解码），并支持按路径列表移动到回收站。
"""
from pathlib import Path
from typing import List, Union

from PIL import Image
from send2trash import send2trash

from .common import get_image_paths


def verify_one(path: Union[str, Path]) -> dict:
    """验证单张照片，返回 {"path": str, "ok": bool, "error": str|null}。"""
    p = Path(path)
    row: dict = {"path": str(p), "ok": True, "error": None}
    try:
        with Image.open(p) as img:
            img.load()
    except Exception as e:
        row["ok"] = False
        row["error"] = str(e)
    return row


def verify_images(paths: Union[str, Path, List[Union[str, Path]]]) -> List[dict]:
    """
    验证照片能否被 Pillow 完整解码。
    返回 [{"path": str, "ok": bool, "error": str|null}, ...]
    """
    image_paths = get_image_paths(paths)
    return [verify_one(p) for p in image_paths]


def get_corrupted_paths(paths: Union[str, Path, List[Union[str, Path]]]) -> List[str]:
    """返回损坏照片的路径列表。"""
    rows = verify_images(paths)
    return [r["path"] for r in rows if not r["ok"]]


def delete_paths(path_list: List[Union[str, Path]]) -> List[dict]:
    """
    将指定路径的文件移动到系统回收站（非永久删除）。
    返回 [{"path": str, "success": bool, "error": str|null}, ...]
    """
    result: List[dict] = []
    for p in path_list:
        path = Path(p)
        if not path.is_file():
            result.append({"path": str(p), "success": False, "error": "不是文件或不存在"})
            continue
        try:
            send2trash(str(path.resolve()))
            result.append({"path": str(p), "success": True, "error": None})
        except Exception as e:
            result.append({"path": str(p), "success": False, "error": str(e)})
    return result
