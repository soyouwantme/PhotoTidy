"""
照片相似检测：基于感知哈希（phash）找出近重复图片，支持缓存。
精确重复检测：将图片解码为像素后计算 SHA256，忽略 EXIF 等元数据。
"""
import hashlib
import json
from pathlib import Path
from typing import Dict, List, Optional, Union

import imagehash
from PIL import Image

from .common import get_image_paths

_CACHE_DIR = Path(__file__).resolve().parent.parent / "cache"
_CACHE_FILE = _CACHE_DIR / "similar_hash_cache.json"
_HASH_INDEX_FILE = _CACHE_DIR / "hash_to_paths_index.json"
_EXACT_CACHE_FILE = _CACHE_DIR / "exact_hash_cache.json"
_EXACT_INDEX_FILE = _CACHE_DIR / "exact_hash_index.json"


def _load_cache_with_meta() -> (int, Dict):
    """
    加载哈希缓存以及版本：
    返回 (version, data)，其中 data 为 { 绝对路径: { "hash": str, "mtime": float } }。
    兼容旧格式（无 version 字段）。
    """
    if not _CACHE_FILE.is_file():
        return 0, {}
    try:
        with open(_CACHE_FILE, "r", encoding="utf-8") as f:
            obj = json.load(f)
    except (json.JSONDecodeError, OSError):
        return 0, {}
    if isinstance(obj, dict) and "version" in obj and "data" in obj and isinstance(obj["data"], dict):
        return int(obj.get("version", 0) or 0), obj["data"]
    # 兼容旧格式：整个对象就是数据本身
    if isinstance(obj, dict):
        return 0, obj
    return 0, {}


def _save_cache_with_meta(cache: Dict) -> None:
    """
    保存哈希缓存，并自增版本号；同时更新 hash->paths 索引文件，使二者版本一致。
    """
    # 读取旧版本号（兼容无 version 的旧文件）
    old_version, _ = _load_cache_with_meta()
    new_version = old_version + 1

    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"version": new_version, "data": cache}
    try:
        with open(_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=0)
    except OSError:
        return

    # 同步构建并写入 hash_to_paths 索引
    hash_to_paths: Dict[str, List[str]] = {}
    for path_str, entry in cache.items():
        h = entry.get("hash")
        if not h:
            continue
        if h not in hash_to_paths:
            hash_to_paths[h] = []
        hash_to_paths[h].append(path_str)

    index_payload = {"version": new_version, "data": hash_to_paths}
    try:
        with open(_HASH_INDEX_FILE, "w", encoding="utf-8") as f:
            json.dump(index_payload, f, ensure_ascii=False, indent=0)
    except OSError:
        # 索引写入失败不影响主缓存
        pass


def _load_cache() -> Dict:
    """保留原有接口：仅返回缓存数据 dict。"""
    _, data = _load_cache_with_meta()
    return data


def save_cache(cache: Dict) -> None:
    """公开接口：保存缓存（供 server 层在写入元数据后调用）。"""
    _save_cache_with_meta(cache)


def _load_hash_index() -> (int, Dict[str, List[str]]):
    """
    加载 hash->paths 索引，返回 (version, data)。
    data 形如 { hash_str: [path1, path2, ...], ... }。
    """
    if not _HASH_INDEX_FILE.is_file():
        return 0, {}
    try:
        with open(_HASH_INDEX_FILE, "r", encoding="utf-8") as f:
            obj = json.load(f)
    except (json.JSONDecodeError, OSError):
        return 0, {}
    if isinstance(obj, dict) and "version" in obj and "data" in obj and isinstance(obj["data"], dict):
        return int(obj.get("version", 0) or 0), obj["data"]
    if isinstance(obj, dict):
        # 极端情况下，旧格式也直接作为 data 使用
        return 0, obj  # type: ignore[return-value]
    return 0, {}


def compute_hash(path: Union[str, Path]) -> Optional[str]:
    """
    计算单张图片的 phash（十六进制字符串）。
    失败返回 None。
    """
    path = Path(path)
    if not path.is_file():
        return None
    try:
        with Image.open(path) as img:
            h = imagehash.phash(img)
        return str(h)
    except Exception:
        return None


def compute_hashes(
    paths: Union[str, Path, List[Union[str, Path]]],
    ignore_cache: bool = False,
) -> List[dict]:
    """
    批量计算 phash，支持缓存。
    返回 [{"path": str, "hash": str | None}, ...]。
    """
    image_paths = get_image_paths(paths)
    # 忽略缓存时不读不写；否则读带版本的缓存，但这里只关心数据本身
    if ignore_cache:
        cache = {}
        cache_modified = False
    else:
        _, cache = _load_cache_with_meta()
        cache_modified = False
    result: List[dict] = []
    for p in image_paths:
        key = str(p.resolve())
        try:
            mtime = p.stat().st_mtime
        except OSError:
            mtime = None
        if not ignore_cache and key in cache and cache[key].get("mtime") == mtime:
            h = cache[key].get("hash")
        else:
            h = compute_hash(p)
            if not ignore_cache:
                cache[key] = {"hash": h, "mtime": mtime}
                cache_modified = True
        result.append({"path": key, "hash": h})
    # 仅当启用缓存且确实有变更时才写回，并同步更新索引
    if not ignore_cache and cache_modified:
        _save_cache_with_meta(cache)
    return result


def compute_hashes_stream(
    paths: Union[str, Path, List[Union[str, Path]]],
    ignore_cache: bool = False,
):
    """
    批量计算 phash 并流式产出进度，支持缓存。
    先 yield ("progress", current, total)，最后 yield ("result", path_hashes_list)。
    """
    import time
    import logging
    _log = logging.getLogger(__name__)
    t0 = time.monotonic()
    image_paths = get_image_paths(paths)
    t_scan = time.monotonic()
    _log.info("compute_hashes_stream scan_done count=%s elapsed=%.3fs", len(image_paths), t_scan - t0)
    total = len(image_paths)
    if ignore_cache:
        cache = {}
        cache_modified = False
    else:
        _, cache = _load_cache_with_meta()
        t_cache = time.monotonic()
        _log.info("compute_hashes_stream cache_loaded entries=%s elapsed=%.3fs", len(cache), t_cache - t_scan)
        cache_modified = False
    result: List[dict] = []
    cache_hits = 0
    last_yield_time = time.monotonic()
    for i, p in enumerate(image_paths):
        key = str(p.resolve())
        try:
            mtime = p.stat().st_mtime
        except OSError:
            mtime = None
        if not ignore_cache and key in cache and cache[key].get("mtime") == mtime:
            h = cache[key].get("hash")
            cache_hits += 1
        else:
            h = compute_hash(p)
            if not ignore_cache:
                cache[key] = {"hash": h, "mtime": mtime}
                cache_modified = True
        result.append({"path": key, "hash": h})
        now = time.monotonic()
        if i == total - 1 or now - last_yield_time >= 0.1:
            yield ("progress", i + 1, total)
            last_yield_time = now
    t_hashes = time.monotonic()
    _log.info(
        "compute_hashes_stream hashes_done total=%s hits=%s misses=%s elapsed=%.3fs",
        total, cache_hits, total - cache_hits, t_hashes - (t_cache if not ignore_cache else t0),
    )
    if not ignore_cache and cache_modified:
        _save_cache_with_meta(cache)
        _log.info("compute_hashes_stream cache_saved elapsed=%.3fs", time.monotonic() - t_hashes)
    yield ("result", result, cache if not ignore_cache else None)


def _load_exact_cache_with_meta() -> (int, Dict):
    if not _EXACT_CACHE_FILE.is_file():
        return 0, {}
    try:
        with open(_EXACT_CACHE_FILE, "r", encoding="utf-8") as f:
            obj = json.load(f)
    except (json.JSONDecodeError, OSError):
        return 0, {}
    if isinstance(obj, dict) and "version" in obj and "data" in obj and isinstance(obj["data"], dict):
        return int(obj.get("version", 0) or 0), obj["data"]
    if isinstance(obj, dict):
        return 0, obj
    return 0, {}


def _save_exact_cache_with_meta(cache: Dict) -> None:
    old_version, _ = _load_exact_cache_with_meta()
    new_version = old_version + 1
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"version": new_version, "data": cache}
    try:
        with open(_EXACT_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=0)
    except OSError:
        return
    hash_to_paths: Dict[str, List[str]] = {}
    for path_str, entry in cache.items():
        h = entry.get("hash")
        if not h:
            continue
        if h not in hash_to_paths:
            hash_to_paths[h] = []
        hash_to_paths[h].append(path_str)
    try:
        with open(_EXACT_INDEX_FILE, "w", encoding="utf-8") as f:
            json.dump({"version": new_version, "data": hash_to_paths}, f, ensure_ascii=False, indent=0)
    except OSError:
        pass


def _load_exact_hash_index() -> (int, Dict[str, List[str]]):
    if not _EXACT_INDEX_FILE.is_file():
        return 0, {}
    try:
        with open(_EXACT_INDEX_FILE, "r", encoding="utf-8") as f:
            obj = json.load(f)
    except (json.JSONDecodeError, OSError):
        return 0, {}
    if isinstance(obj, dict) and "version" in obj and "data" in obj and isinstance(obj["data"], dict):
        return int(obj.get("version", 0) or 0), obj["data"]
    if isinstance(obj, dict):
        return 0, obj
    return 0, {}


def save_exact_cache(cache: Dict) -> None:
    """公开接口：保存精确哈希缓存（供 server 层在写入元数据后调用）。"""
    _save_exact_cache_with_meta(cache)


def compute_exact_hash(path: Union[str, Path]) -> Optional[str]:
    """
    将图片解码为 RGB 像素后计算 SHA256，忽略 EXIF 等元数据。
    相同内容（像素完全一致）的图片返回相同哈希；失败返回 None。
    """
    path = Path(path)
    if not path.is_file():
        return None
    try:
        with Image.open(path) as img:
            raw = img.convert("RGB").tobytes()
        return hashlib.sha256(raw).hexdigest()
    except Exception:
        return None


def compute_exact_hashes_stream(
    paths: Union[str, Path, List[Union[str, Path]]],
    ignore_cache: bool = False,
):
    """
    批量计算像素 SHA256 哈希并流式产出进度，支持缓存。
    先 yield ("progress", current, total)，最后 yield ("result", path_hashes_list, cache_or_None)。
    """
    import time
    import logging
    _log = logging.getLogger(__name__)
    t0 = time.monotonic()
    image_paths = get_image_paths(paths)
    t_scan = time.monotonic()
    _log.info("compute_exact_hashes_stream scan_done count=%s elapsed=%.3fs", len(image_paths), t_scan - t0)
    total = len(image_paths)
    if ignore_cache:
        cache = {}
        cache_modified = False
    else:
        _, cache = _load_exact_cache_with_meta()
        t_cache = time.monotonic()
        _log.info("compute_exact_hashes_stream cache_loaded entries=%s elapsed=%.3fs", len(cache), t_cache - t_scan)
        cache_modified = False
    result: List[dict] = []
    cache_hits = 0
    last_yield_time = time.monotonic()
    for i, p in enumerate(image_paths):
        key = str(p.resolve())
        try:
            mtime = p.stat().st_mtime
        except OSError:
            mtime = None
        if not ignore_cache and key in cache and cache[key].get("mtime") == mtime:
            h = cache[key].get("hash")
            cache_hits += 1
        else:
            h = compute_exact_hash(p)
            if not ignore_cache:
                cache[key] = {"hash": h, "mtime": mtime}
                cache_modified = True
        result.append({"path": key, "hash": h})
        now = time.monotonic()
        if i == total - 1 or now - last_yield_time >= 0.1:
            yield ("progress", i + 1, total)
            last_yield_time = now
    t_hashes = time.monotonic()
    _log.info(
        "compute_exact_hashes_stream hashes_done total=%s hits=%s misses=%s elapsed=%.3fs",
        total, cache_hits, total - cache_hits, t_hashes - (t_cache if not ignore_cache else t0),
    )
    if not ignore_cache and cache_modified:
        _save_exact_cache_with_meta(cache)
        _log.info("compute_exact_hashes_stream cache_saved elapsed=%.3fs", time.monotonic() - t_hashes)
    yield ("result", result, cache if not ignore_cache else None)


def find_duplicate_groups_using_exact_cache(
    path_hashes: List[dict],
    in_memory_cache: Optional[Dict] = None,
) -> List[List[str]]:
    """
    精确重复检测（像素 SHA256）：用全量 exact cache 按哈希分组。
    仅返回「至少有一个路径在本次扫描中」的重复组。
    """
    scan_hashes = {r["hash"] for r in path_hashes if r.get("hash")}
    if not scan_hashes:
        return []

    if in_memory_cache is not None:
        cache = in_memory_cache
        hash_to_paths: Dict[str, List[str]] = {}
        for path_str, entry in cache.items():
            h = entry.get("hash")
            if not h:
                continue
            if h not in hash_to_paths:
                hash_to_paths[h] = []
            hash_to_paths[h].append(path_str)
    else:
        cache_version, cache = _load_exact_cache_with_meta()
        index_version, hash_index = _load_exact_hash_index()
        if cache_version == index_version and isinstance(hash_index, dict) and hash_index:
            hash_to_paths = hash_index
        else:
            hash_to_paths = {}
            for path_str, entry in cache.items():
                h = entry.get("hash")
                if not h:
                    continue
                if h not in hash_to_paths:
                    hash_to_paths[h] = []
                hash_to_paths[h].append(path_str)
            _CACHE_DIR.mkdir(parents=True, exist_ok=True)
            try:
                with open(_EXACT_INDEX_FILE, "w", encoding="utf-8") as f:
                    json.dump({"version": cache_version, "data": hash_to_paths}, f, ensure_ascii=False, indent=0)
            except OSError:
                pass

    scan_path_set = {r["path"] for r in path_hashes if r.get("hash")}
    groups: List[List[str]] = []
    for h in scan_hashes:
        paths = hash_to_paths.get(h, [])
        filtered = [p for p in paths if p in scan_path_set]
        if len(filtered) > 1:
            groups.append(sorted(filtered))
    return groups


def _union_find_parent(parent: Dict[str, str], x: str) -> str:
    if parent[x] != x:
        parent[x] = _union_find_parent(parent, parent[x])
    return parent[x]


def _union_find_merge(parent: Dict[str, str], a: str, b: str) -> None:
    pa = _union_find_parent(parent, a)
    pb = _union_find_parent(parent, b)
    if pa != pb:
        parent[pa] = pb


def find_similar_groups(path_hashes: List[dict], threshold: int = 10) -> List[List[str]]:
    """
    根据汉明距离将相似图片合并成组。
    path_hashes: [{"path": str, "hash": str | None}, ...]，仅 hash 非 None 的参与比较。
    返回 [[path1, path2, ...], ...]，每组内路径列表。
    """
    valid = [(r["path"], r["hash"]) for r in path_hashes if r.get("hash")]
    if not valid:
        return []
    paths = [p for p, _ in valid]
    hashes = [imagehash.hex_to_hash(h) for _, h in valid]
    n = len(paths)
    parent = {p: p for p in paths}
    for i in range(n):
        for j in range(i + 1, n):
            if hashes[i] - hashes[j] <= threshold:
                _union_find_merge(parent, paths[i], paths[j])
    groups_map: Dict[str, List[str]] = {}
    for p in paths:
        root = _union_find_parent(parent, p)
        if root not in groups_map:
            groups_map[root] = []
        groups_map[root].append(p)
    return [g for g in groups_map.values() if len(g) > 1]


def find_duplicate_groups_using_full_cache(
    path_hashes: List[dict],
    in_memory_cache: Optional[Dict] = None,
) -> List[List[str]]:
    """
    重复检测（threshold=0）时使用：用全量 cache 按 hash 分组，可找出跨目录的重复。
    仅返回「至少有一个路径在本次扫描中」的 hash 对应的重复组。
    in_memory_cache: 若传入，直接使用而不再读磁盘。
    """
    scan_hashes = {r["hash"] for r in path_hashes if r.get("hash")}
    if not scan_hashes:
        return []

    if in_memory_cache is not None:
        cache = in_memory_cache
        hash_to_paths: Dict[str, List[str]] = {}
        for path_str, entry in cache.items():
            h = entry.get("hash")
            if not h:
                continue
            if h not in hash_to_paths:
                hash_to_paths[h] = []
            hash_to_paths[h].append(path_str)
    else:
        # 读取缓存与索引的版本，优先使用与缓存版本一致的 hash->paths 索引。
        cache_version, cache = _load_cache_with_meta()
        index_version, hash_index = _load_hash_index()

        if cache_version == index_version and isinstance(hash_index, dict) and hash_index:
            hash_to_paths = hash_index
        else:
            hash_to_paths = {}
            for path_str, entry in cache.items():
                h = entry.get("hash")
                if not h:
                    continue
                if h not in hash_to_paths:
                    hash_to_paths[h] = []
                hash_to_paths[h].append(path_str)

            _CACHE_DIR.mkdir(parents=True, exist_ok=True)
            index_payload = {"version": cache_version, "data": hash_to_paths}
            try:
                with open(_HASH_INDEX_FILE, "w", encoding="utf-8") as f:
                    json.dump(index_payload, f, ensure_ascii=False, indent=0)
            except OSError:
                pass

    scan_path_set = {r["path"] for r in path_hashes if r.get("hash")}

    groups: List[List[str]] = []
    for h in scan_hashes:
        paths = hash_to_paths.get(h, [])
        filtered = [p for p in paths if p in scan_path_set]
        if len(filtered) > 1:
            groups.append(sorted(filtered))
    return groups
