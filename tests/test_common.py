"""路径收集测试。"""
import tempfile
from pathlib import Path
from photo_tool.common import get_image_paths, IMAGE_EXTENSIONS


def test_get_image_paths_file():
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
        path = f.name
    try:
        assert len(get_image_paths(path)) == 1
        assert get_image_paths(path)[0].suffix.lower() == ".jpg"
    finally:
        Path(path).unlink(missing_ok=True)


def test_get_image_paths_dir(tmp_path):
    (tmp_path / "a.jpg").touch()
    (tmp_path / "b.PNG").touch()
    (tmp_path / "c.txt").touch()
    paths = get_image_paths(tmp_path)
    assert len(paths) == 2
    exts = {p.suffix.lower() for p in paths}
    assert exts == {".jpg", ".png"}
