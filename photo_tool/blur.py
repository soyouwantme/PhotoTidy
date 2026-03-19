"""
模糊照片检测：基于 Laplacian 方差，数值越低越模糊。
"""
from pathlib import Path
from typing import List, Union

import numpy as np
from PIL import Image
from scipy.ndimage import laplace

from .common import IMAGE_EXTENSIONS, get_image_paths

# 计算时缩小到的最大边长，兼顾速度与稳定性
_MAX_SIZE = 800


def compute_blur_score(path: Union[str, Path]) -> Union[float, None]:
    """
    计算单张图片的模糊度得分（Laplacian 方差）。
    返回值越大越清晰，越小越模糊；无法计算时返回 None。
    """
    p = Path(path)
    if not p.is_file() or p.suffix.lower() not in IMAGE_EXTENSIONS:
        return None
    try:
        with Image.open(p) as img:
            img = img.convert("L")
            arr = np.array(img, dtype=np.float64)
        h, w = arr.shape
        if max(h, w) > _MAX_SIZE:
            scale = _MAX_SIZE / max(h, w)
            new_w, new_h = int(w * scale), int(h * scale)
            img = Image.fromarray(arr.astype(np.uint8)).resize((new_w, new_h), Image.Resampling.LANCZOS)
            arr = np.array(img, dtype=np.float64)
        lap = laplace(arr)
        return float(lap.var())
    except Exception:
        return None


def detect_blurry_stream(
    paths: Union[str, Path, List[Union[str, Path]]],
    threshold: float = 100.0,
):
    """
    批量检测模糊照片，流式产出进度与结果。
    threshold: 得分低于此值的视为模糊。
    yield ("progress", current, total)，最后 yield ("result", list of {"path": str, "score": float})。
    """
    image_paths = get_image_paths(paths)
    total = len(image_paths)
    result: List[dict] = []
    for i, p in enumerate(image_paths):
        key = str(p.resolve())
        score = compute_blur_score(p)
        if score is not None and score < threshold:
            result.append({"path": key, "score": round(score, 2)})
        yield ("progress", i + 1, total)
    yield ("result", result)
