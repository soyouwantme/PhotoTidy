"""
Flask 后端：提供 REST API，供前端调用 fix_time / rename / verify。
"""
import json
import os
import sys
from pathlib import Path

# 确保可导入 photo_tool
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from flask import Flask, Response, jsonify, request, send_from_directory, stream_with_context

from photo_tool.common import IMAGE_EXTENSIONS, get_image_paths
from photo_tool.exif import (
    get_datetime_original,
    load_exif_for_json,
    save_exif_from_json,
    EXIF_FIELD_LABELS,
)
from photo_tool.logger import get_logger

log = get_logger("server")
from photo_tool.fix_time import fix_time_execute, fix_time_preview
from photo_tool.rename import rename_execute_stream, rename_preview, rename_preview_stream
from photo_tool.blur import compute_blur_score, detect_blurry_stream
from photo_tool.similar import (
    compute_hashes,
    compute_hashes_stream,
    compute_exact_hashes_stream,
    find_duplicate_groups_using_full_cache,
    find_duplicate_groups_using_exact_cache,
    find_similar_groups,
    save_cache,
    save_exact_cache,
)
from photo_tool.verify import delete_paths, verify_one, verify_images
from photo_tool.exif_check import check_exif_stream, FIELD_LIST

# 支持 PyInstaller 打包后的路径
if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    _BASE_DIR = Path(sys._MEIPASS)
    _GUI_DIR = _BASE_DIR / "photo_tool" / "gui"
    _PROJECT_ROOT = _BASE_DIR
else:
    _GUI_DIR = Path(__file__).resolve().parent
    _PROJECT_ROOT = _GUI_DIR.parent.parent

app = Flask(__name__, static_folder=str(_GUI_DIR / "static"), static_url_path="")


def _verify_cache_path():
    """验证结果缓存文件路径（项目下的 cache 目录）。"""
    cache_dir = _PROJECT_ROOT / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir / "verify_cache.json"


def _load_verify_cache():
    """加载验证缓存：{ 绝对路径: { "ok": bool, "error": str|null, "mtime": float } }。"""
    p = _verify_cache_path()
    if not p.is_file():
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _save_verify_cache(cache):
    """将验证缓存写入本地文件。"""
    try:
        with open(_verify_cache_path(), "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=0)
    except OSError:
        pass


def _blur_cache_path():
    """模糊检测缓存文件路径。"""
    cache_dir = _PROJECT_ROOT / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir / "blur_cache.json"


def _load_blur_cache():
    """加载模糊得分缓存：{ 绝对路径: { "score": float, "mtime": float } }。"""
    p = _blur_cache_path()
    if not p.is_file():
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _save_blur_cache(cache):
    try:
        with open(_blur_cache_path(), "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=0)
    except OSError:
        pass


def _ignored_groups_cache_path():
    """已保留（忽略）的重复组缓存文件路径。"""
    cache_dir = _PROJECT_ROOT / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir / "ignored_groups.json"


def _load_ignored_groups():
    """加载已忽略重复组：{ hash_str: ignored_count }。"""
    p = _ignored_groups_cache_path()
    if not p.is_file():
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _save_ignored_groups(ignored):
    try:
        with open(_ignored_groups_cache_path(), "w", encoding="utf-8") as f:
            json.dump(ignored, f, ensure_ascii=False, indent=0)
    except OSError:
        pass


def _rename_copy_cache_path():
    cache_dir = _PROJECT_ROOT / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir / "rename_copy_cache.json"


def _load_rename_copy_cache():
    """加载复制缓存：{ 源绝对路径: { "mtime": float, "dest_path": str } }。"""
    p = _rename_copy_cache_path()
    if not p.is_file():
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _save_rename_copy_cache(cache):
    try:
        with open(_rename_copy_cache_path(), "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=0)
    except OSError:
        pass


def _blur_stream(paths, threshold, ignore_cache):
    """流式模糊检测：支持缓存，yield NDJSON 行。"""
    image_paths = get_image_paths(paths)
    total = len(image_paths)
    result = []
    cache = _load_blur_cache() if not ignore_cache else {}
    try:
        for i, p in enumerate(image_paths):
            key = str(p.resolve())
            try:
                mtime = p.stat().st_mtime
            except OSError:
                mtime = None
            if not ignore_cache and key in cache and cache[key].get("mtime") == mtime:
                score = cache[key].get("score")
            else:
                score = compute_blur_score(p)
                cache[key] = {"score": score, "mtime": mtime}
            if score is not None and score < threshold:
                result.append({"path": key, "score": round(score, 2)})
            yield json.dumps({"type": "progress", "current": i + 1, "total": total}) + "\n"
        yield json.dumps({"type": "result", "result": result}) + "\n"
    finally:
        if cache:
            _save_blur_cache(cache)


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/<path:path>")
def static_files(path):
    return send_from_directory(app.static_folder, path)


# ---------- 修正时间 ----------


@app.route("/api/fix-time/preview", methods=["POST"])
def api_fix_time_preview():
    data = request.get_json() or {}
    paths = data.get("paths") or []
    if not paths:
        return jsonify({"error": "请选择目录或文件", "preview": []}), 400
    mode = data.get("mode", "offset")
    log.info("fix-time preview paths=%s mode=%s", paths, mode)
    preview = fix_time_preview(
        paths,
        mode,
        offset=data.get("offset"),
        pattern=data.get("pattern"),
        set_datetime_str=data.get("set_datetime"),
    )
    return jsonify({"preview": preview})


@app.route("/api/fix-time/execute", methods=["POST"])
def api_fix_time_execute():
    data = request.get_json() or {}
    paths = data.get("paths") or []
    if not paths:
        return jsonify({"error": "请选择目录或文件", "result": []}), 400
    mode = data.get("mode", "offset")
    log.info("fix-time execute paths=%s mode=%s", paths, mode)
    result = fix_time_execute(
        paths,
        mode,
        offset=data.get("offset"),
        pattern=data.get("pattern"),
        set_datetime_str=data.get("set_datetime"),
    )
    log.info("fix-time execute done count=%s", len(result))
    return jsonify({"result": result})


# ---------- 批量重命名 ----------


@app.route("/api/rename/preview", methods=["POST"])
def api_rename_preview():
    data = request.get_json() or {}
    paths = data.get("paths") or []
    if not paths:
        return jsonify({"error": "请选择目录", "preview": []}), 400
    log.info("rename preview paths=%s", paths)

    def _gen():
        for item in rename_preview_stream(
            paths,
            keep_original_name=data.get("keep_original_name", False),
            fallback_mtime=data.get("fallback_mtime", False),
            copy_to_dir=data.get("copy_to_dir") or None,
            name_format=data.get("name_format") or None,
        ):
            yield json.dumps(item, ensure_ascii=False) + "\n"

    return Response(stream_with_context(_gen()), mimetype="application/x-ndjson")


@app.route("/api/rename/execute", methods=["POST"])
def api_rename_execute():
    data = request.get_json() or {}
    paths = data.get("paths") or []
    if not paths:
        return jsonify({"error": "请选择目录", "result": []}), 400
    copy_to_dir = data.get("copy_to_dir") or None
    log.info("rename execute paths=%s", paths)

    def _gen():
        cache = _load_rename_copy_cache() if copy_to_dir else {}
        updated = False
        for item in rename_execute_stream(
            paths,
            keep_original_name=data.get("keep_original_name", False),
            fallback_mtime=data.get("fallback_mtime", False),
            copy_to_dir=copy_to_dir,
            name_format=data.get("name_format") or None,
            copy_cache=cache if copy_to_dir else None,
        ):
            if copy_to_dir and item.get("success") and not item.get("finished") and item.get("cached") is False:
                key = item["path"]
                try:
                    mtime = Path(key).stat().st_mtime
                except OSError:
                    mtime = None
                cache[key] = {"mtime": mtime, "dest_path": item["new_path"]}
                updated = True
            yield json.dumps(item, ensure_ascii=False) + "\n"
        if copy_to_dir and updated:
            _save_rename_copy_cache(cache)

    return Response(stream_with_context(_gen()), mimetype="application/x-ndjson")


# ---------- 验证损坏 ----------


def _verify_stream(paths, ignore_cache=False):
    """流式验证：支持缓存与进度；每张扫描后 yield 一行 NDJSON（progress 或 result）。"""
    image_paths = get_image_paths(paths)
    total = len(image_paths)
    result = []
    cache = _load_verify_cache() if not ignore_cache else {}
    try:
        for i, p in enumerate(image_paths):
            key = str(p.resolve())
            try:
                st = p.stat()
                mtime = st.st_mtime
            except OSError:
                mtime = None
            if not ignore_cache and key in cache and cache[key].get("mtime") == mtime:
                row = {
                    "path": key,
                    "ok": cache[key]["ok"],
                    "error": cache[key].get("error"),
                }
            else:
                row = verify_one(p)
                cache[key] = {
                    "ok": row["ok"],
                    "error": row.get("error"),
                    "mtime": mtime,
                }
            result.append(row)
            yield json.dumps({"type": "progress", "current": i + 1, "total": total}) + "\n"
        yield json.dumps({"type": "result", "result": result}) + "\n"
    finally:
        if cache:
            _save_verify_cache(cache)


@app.route("/api/verify", methods=["POST"])
def api_verify():
    data = request.get_json() or {}
    paths = data.get("paths") or []
    if not paths:
        return jsonify({"error": "请选择目录", "result": []}), 400
    result = verify_images(paths)
    return jsonify({"result": result})


@app.route("/api/verify/stream", methods=["POST"])
def api_verify_stream():
    """流式验证，返回 NDJSON 流，支持缓存与进度。"""
    data = request.get_json() or {}
    paths = data.get("paths") or []
    if not paths:
        return jsonify({"error": "请选择目录"}), 400
    ignore_cache = data.get("ignore_cache", False)
    log.info("verify stream paths=%s ignore_cache=%s", paths, ignore_cache)
    return Response(
        stream_with_context(_verify_stream(paths, ignore_cache=ignore_cache)),
        mimetype="application/x-ndjson",
    )


@app.route("/api/verify/delete", methods=["POST"])
def api_verify_delete():
    data = request.get_json() or {}
    paths = data.get("paths") or []
    if not paths:
        return jsonify({"error": "请选择要删除的文件", "result": []}), 400
    log.info("verify delete paths=%s", paths)
    result = delete_paths(paths)
    log.info("verify delete done count=%s", len(result))
    return jsonify({"result": result})


# ---------- 相似检测 ----------


def _file_datetime_display(path_str: str) -> str:
    """返回用于前端展示的时间字符串（EXIF 优先，否则 mtime）。"""
    from datetime import datetime
    p = Path(path_str)
    if not p.is_file():
        return ""
    dt = get_datetime_original(p)
    if dt is not None:
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    try:
        return datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    except OSError:
        return ""


def _file_size_bytes(path_str: str) -> int:
    """返回文件大小（字节），失败返回 0。"""
    try:
        return Path(path_str).stat().st_size
    except OSError:
        return 0


def _similar_stream(paths, threshold, ignore_cache):
    """流式相似检测：先 yield 进度，最后 yield 相似组结果。"""
    import time
    t0 = time.monotonic()
    log.info("similar_stream start paths=%s threshold=%s ignore_cache=%s", paths, threshold, ignore_cache)
    hash_stream = compute_exact_hashes_stream if threshold == 0 else compute_hashes_stream
    for event in hash_stream(paths, ignore_cache=ignore_cache):
        if event[0] == "progress":
            current, total = event[1], event[2]
            log.debug("similar_stream progress %s/%s", current, total)
            yield json.dumps({"type": "progress", "current": current, "total": total}) + "\n"
        else:
            path_hashes = event[1]
            in_memory_cache = event[2] if len(event) > 2 else None
            t_hashes_done = time.monotonic()
            log.info("similar_stream hashes_done count=%s elapsed=%.3fs", len(path_hashes), t_hashes_done - t0)
            yield json.dumps({"type": "comparing"}) + "\n"
            if threshold == 0:
                raw_groups = find_duplicate_groups_using_exact_cache(path_hashes, in_memory_cache=in_memory_cache)
                t_groups_done = time.monotonic()
                log.info("similar_stream duplicate_groups_computed groups=%s elapsed=%.3fs", len(raw_groups), t_groups_done - t_hashes_done)
            else:
                raw_groups = find_similar_groups(path_hashes, threshold=threshold)
                t_groups_done = time.monotonic()
                log.info("similar_stream similar_groups_computed groups=%s elapsed=%.3fs", len(raw_groups), t_groups_done - t_hashes_done)
            from concurrent.futures import ThreadPoolExecutor

            all_paths = [p for g in raw_groups for p in g]
            cache = in_memory_cache or {}
            meta_map = {}
            miss_paths = []

            # 优先从缓存取 datetime / file_size，mtime 已在哈希阶段验证过
            for p in all_paths:
                entry = cache.get(p, {})
                if "datetime" in entry and "file_size" in entry:
                    meta_map[p] = (entry["datetime"], entry["file_size"])
                else:
                    miss_paths.append(p)

            def _fetch_meta(p):
                return p, _file_datetime_display(p) or None, _file_size_bytes(p)

            if miss_paths:
                with ThreadPoolExecutor(max_workers=16) as ex:
                    for p, dt, sz in ex.map(_fetch_meta, miss_paths):
                        meta_map[p] = (dt, sz)
                        if p in cache:
                            cache[p]["datetime"] = dt
                            cache[p]["file_size"] = sz
                if threshold == 0:
                    save_exact_cache(cache)
                else:
                    save_cache(cache)

            t_meta_done = time.monotonic()
            log.info(
                "similar_stream meta_fetched total=%s cache_hits=%s misses=%s elapsed=%.3fs",
                len(all_paths), len(all_paths) - len(miss_paths), len(miss_paths), t_meta_done - t_groups_done,
            )

            path_to_hash = {r["path"]: r["hash"] for r in path_hashes if r.get("hash")}
            ignored = _load_ignored_groups() if threshold == 0 else {}

            groups = []
            group_hashes_list = []
            for g in raw_groups:
                group_hash = path_to_hash.get(g[0]) if g else None
                if group_hash and group_hash in ignored:
                    ignored_entry = ignored[group_hash]
                    # 兼容新旧格式
                    ignored_count = ignored_entry.get("count", ignored_entry) if isinstance(ignored_entry, dict) else ignored_entry
                    if len(g) <= ignored_count:
                        continue
                groups.append([
                    {"path": p, "datetime": meta_map[p][0], "file_size": meta_map[p][1]}
                    for p in g
                ])
                group_hashes_list.append(group_hash)
            t_total = time.monotonic()
            timing = {
                "hashing": round(t_hashes_done - t0, 3),
                "grouping": round(t_groups_done - t_hashes_done, 3),
                "meta": round(t_meta_done - t_groups_done, 3),
                "total": round(t_total - t0, 3),
            }
            log.info("similar_stream result_yield groups=%s timing=%s", len(groups), timing)
            yield json.dumps({"type": "result", "groups": groups, "group_hashes": group_hashes_list, "timing": timing}) + "\n"


@app.route("/api/similar/scan", methods=["POST"])
def api_similar_scan():
    """相似检测：返回相似组，每组内每项含 path 与 datetime。"""
    data = request.get_json() or {}
    paths = data.get("paths") or []
    if not paths:
        return jsonify({"error": "请选择目录", "groups": []}), 400
    threshold = data.get("threshold", 10)
    ignore_cache = data.get("ignore_cache", False)
    path_hashes = compute_hashes(paths, ignore_cache=ignore_cache)
    raw_groups = find_similar_groups(path_hashes, threshold=threshold)
    groups = []
    for g in raw_groups:
        groups.append([
            {"path": p, "datetime": _file_datetime_display(p) or None}
            for p in g
        ])
    return jsonify({"groups": groups})


@app.route("/api/similar/stream", methods=["POST"])
def api_similar_stream():
    """流式相似检测，返回 NDJSON 流，便于前端显示进度。"""
    data = request.get_json() or {}
    paths = data.get("paths") or []
    if not paths:
        return jsonify({"error": "请选择目录"}), 400
    threshold = data.get("threshold", 10)
    ignore_cache = data.get("ignore_cache", False)
    log.info("similar stream paths=%s threshold=%s ignore_cache=%s", paths, threshold, ignore_cache)
    return Response(
        stream_with_context(_similar_stream(paths, threshold, ignore_cache)),
        mimetype="application/x-ndjson",
    )


@app.route("/api/similar/ignore", methods=["POST"])
def api_similar_ignore():
    """将某个重复组标记为已保留（忽略），后续扫描中不再出现（除非组成员增加）。"""
    data = request.get_json() or {}
    group_hash = data.get("hash")
    count = data.get("count")
    items = data.get("items", [])  # 完整的组内图片数据
    if not group_hash or count is None:
        return jsonify({"error": "缺少 hash 或 count 参数"}), 400
    ignored = _load_ignored_groups()
    ignored[group_hash] = {
        "count": count,
        "items": items if items else [],
        "ignored_at": __import__('time').time()
    }
    _save_ignored_groups(ignored)
    log.info("similar_ignore hash=%s count=%s", group_hash, count)
    return jsonify({"ok": True})


@app.route("/api/similar/ignored", methods=["GET"])
def api_similar_ignored():
    """获取所有已保留（忽略）的重复组列表，返回格式与扫描结果一致。"""
    ignored = _load_ignored_groups()
    groups = []
    group_hashes = []
    for hash_val, entry in ignored.items():
        if isinstance(entry, dict) and entry.get("items"):
            groups.append(entry["items"])
            group_hashes.append(hash_val)
    return jsonify({"groups": groups, "group_hashes": group_hashes})


@app.route("/api/similar/unignore", methods=["POST"])
def api_similar_unignore():
    """取消保留（取消忽略）某个重复组，使其重新出现在扫描结果中。"""
    data = request.get_json() or {}
    group_hash = data.get("hash")
    if not group_hash:
        return jsonify({"error": "缺少 hash 参数"}), 400
    ignored = _load_ignored_groups()
    if group_hash in ignored:
        del ignored[group_hash]
        _save_ignored_groups(ignored)
        log.info("similar_unignore hash=%s", group_hash)
        return jsonify({"ok": True})
    return jsonify({"ok": False, "message": "该组未被保留"})


@app.route("/api/blur/stream", methods=["POST"])
def api_blur_stream():
    """流式模糊检测，返回 NDJSON 流。"""
    data = request.get_json() or {}
    paths = data.get("paths") or []
    if not paths:
        return jsonify({"error": "请选择目录"}), 400
    threshold = float(data.get("threshold", 100))
    ignore_cache = data.get("ignore_cache", False)
    return Response(
        stream_with_context(_blur_stream(paths, threshold, ignore_cache)),
        mimetype="application/x-ndjson",
    )


@app.route("/api/browse")
def api_browse():
    """列出目录下的子文件夹与图片。query: path= 绝对路径。返回 folders, images。"""
    from urllib.parse import unquote
    path_arg = request.args.get("path")
    if not path_arg:
        return jsonify({"error": "缺少 path", "folders": [], "images": []}), 400
    path_str = unquote(path_arg)
    p = Path(path_str).resolve()
    if not p.is_dir():
        return jsonify({"error": "不是目录或不存在", "folders": [], "images": []}), 400
    folders = []
    images = []
    try:
        for child in sorted(p.iterdir()):
            if child.is_dir() and not child.name.startswith("."):
                folders.append({"path": str(child.resolve()), "name": child.name})
            elif child.is_file() and child.suffix.lower() in IMAGE_EXTENSIONS:
                dt = _file_datetime_display(str(child))
                images.append({"path": str(child.resolve()), "name": child.name, "datetime": dt or None})
    except OSError as e:
        return jsonify({"error": str(e), "folders": [], "images": []}), 400
    return jsonify({"folders": folders, "images": images})


# ---------- EXIF 缺失检测 ----------


@app.route("/api/exif-check/fields")
def api_exif_check_fields():
    """返回支持检测的 EXIF 字段列表。"""
    return jsonify({"fields": FIELD_LIST})


@app.route("/api/exif-check/stream", methods=["POST"])
def api_exif_check_stream():
    """流式扫描 EXIF 缺失，返回 NDJSON 流。"""
    data = request.get_json() or {}
    paths = data.get("paths") or []
    if not paths:
        return jsonify({"error": "请选择目录"}), 400
    log.info("exif-check stream paths=%s", paths)

    def _gen():
        for item in check_exif_stream(paths):
            yield json.dumps(item, ensure_ascii=False) + "\n"

    return Response(stream_with_context(_gen()), mimetype="application/x-ndjson")


@app.route("/api/thumbnail")
def api_thumbnail():
    """根据 path 参数返回缩略图；可选 size= 指定最大边长（默认 200，放大查看建议 1200）。"""
    from io import BytesIO
    from urllib.parse import unquote
    from PIL import Image
    path_arg = request.args.get("path")
    if not path_arg:
        return jsonify({"error": "缺少 path"}), 400
    path_str = unquote(path_arg)
    p = Path(path_str).resolve()
    if not p.is_file():
        return jsonify({"error": "文件不存在"}), 404
    if p.suffix.lower() not in IMAGE_EXTENSIONS:
        return jsonify({"error": "非支持的图片格式"}), 400
    try:
        size = request.args.get("size", type=int) or 200
        size = max(100, min(2400, size))
        with Image.open(p) as img:
            img.thumbnail((size, size), Image.Resampling.LANCZOS)
            buf = BytesIO()
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            img.save(buf, format="JPEG", quality=88)
            buf.seek(0)
            from flask import send_file
            return send_file(buf, mimetype="image/jpeg")
    except Exception:
        return jsonify({"error": "无法生成缩略图"}), 500


def run_server(host: str = "127.0.0.1", port: int = 8765):
    """启动 Flask，在指定端口监听。"""
    app.run(host=host, port=port, threaded=True, use_reloader=False)


# ---------- EXIF 编辑 ----------


@app.route("/api/exif", methods=["GET"])
def api_exif_get():
    """获取图片的完整 EXIF 数据。"""
    from urllib.parse import unquote
    path_arg = request.args.get("path")
    if not path_arg:
        return jsonify({"error": "缺少 path 参数"}), 400
    path_str = unquote(path_arg)
    p = Path(path_str).resolve()
    if not p.is_file():
        return jsonify({"error": "文件不存在"}), 404
    if p.suffix.lower() not in IMAGE_EXTENSIONS:
        return jsonify({"error": "非支持的图片格式"}), 400

    try:
        exif_data = load_exif_for_json(p)
        if exif_data is None:
            # 没有 EXIF 数据，返回空结构
            exif_data = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}}
        return jsonify({
            "path": str(p),
            "exif": exif_data,
            "editable": True,
            "field_labels": EXIF_FIELD_LABELS,
        })
    except Exception as e:
        log.error("exif_get error: %s", e)
        return jsonify({"error": f"读取 EXIF 失败: {e}"}), 500


@app.route("/api/exif/save", methods=["POST"])
def api_exif_save():
    """保存 EXIF 数据到图片。"""
    data = request.get_json() or {}
    path = data.get("path")
    exif = data.get("exif")
    backup = data.get("backup", True)

    if not path:
        return jsonify({"error": "缺少 path 参数"}), 400
    if exif is None:
        return jsonify({"error": "缺少 exif 数据"}), 400

    p = Path(path).resolve()
    if not p.is_file():
        return jsonify({"error": "文件不存在"}), 404
    if p.suffix.lower() not in IMAGE_EXTENSIONS:
        return jsonify({"error": "非支持的图片格式"}), 400

    try:
        result = save_exif_from_json(p, exif, backup=backup)
        if result["success"]:
            log.info("exif_save success: %s", path)
            return jsonify(result)
        else:
            log.error("exif_save failed: %s - %s", path, result["message"])
            return jsonify(result), 500
    except Exception as e:
        log.error("exif_save error: %s", e)
        return jsonify({"success": False, "message": f"保存失败: {e}", "backup_path": None}), 500
