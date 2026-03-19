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
from photo_tool.exif import get_datetime_original
from photo_tool.logger import get_logger

log = get_logger("server")
from photo_tool.fix_time import fix_time_execute, fix_time_preview
from photo_tool.rename import rename_execute_stream, rename_preview, rename_preview_stream
from photo_tool.blur import compute_blur_score, detect_blurry_stream
from photo_tool.similar import (
    compute_hashes,
    compute_hashes_stream,
    find_duplicate_groups_using_full_cache,
    find_similar_groups,
)
from photo_tool.verify import delete_paths, verify_one, verify_images
from photo_tool.exif_check import check_exif_stream, FIELD_LIST

_GUI_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _GUI_DIR.parent.parent  # clean-invalid-photo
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
    log.info("similar_stream start paths=%s threshold=%s ignore_cache=%s", paths, threshold, ignore_cache)
    for event in compute_hashes_stream(paths, ignore_cache=ignore_cache):
        if event[0] == "progress":
            current, total = event[1], event[2]
            log.debug("similar_stream progress %s/%s", current, total)
            yield json.dumps({"type": "progress", "current": current, "total": total}) + "\n"
        else:
            path_hashes = event[1]
            in_memory_cache = event[2] if len(event) > 2 else None
            log.info("similar_stream hashes_done count=%s", len(path_hashes))
            yield json.dumps({"type": "comparing"}) + "\n"
            if threshold == 0:
                raw_groups = find_duplicate_groups_using_full_cache(path_hashes, in_memory_cache=in_memory_cache)
                log.info("similar_stream duplicate_groups_computed groups=%s", len(raw_groups))
            else:
                raw_groups = find_similar_groups(path_hashes, threshold=threshold)
                log.info("similar_stream similar_groups_computed groups=%s", len(raw_groups))
            groups = []
            for g in raw_groups:
                groups.append([
                    {"path": p, "datetime": _file_datetime_display(p) or None, "file_size": _file_size_bytes(p)}
                    for p in g
                ])
            log.info("similar_stream result_yield groups=%s", len(groups))
            yield json.dumps({"type": "result", "groups": groups}) + "\n"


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
