"""公共常量与路径收集。"""
from pathlib import Path
from typing import List, Union

# 支持的图片扩展名（小写）
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tiff", ".tif"}


def get_image_paths(paths: Union[str, Path, List[Union[str, Path]]]) -> List[Path]:
    """
    从路径（文件或目录）收集所有支持的图片文件。
    paths: 单个路径或路径列表；若为目录则递归其下所有图片。
    """
    if isinstance(paths, (str, Path)):
        paths = [paths]
    result: List[Path] = []
    for p in paths:
        path = Path(p).resolve()
        if path.is_file():
            if path.suffix.lower() in IMAGE_EXTENSIONS:
                result.append(path)
        elif path.is_dir():
            for f in path.rglob("*"):
                if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS:
                    result.append(f)
    return sorted(set(result))
