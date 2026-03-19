"""验证损坏：对非图片内容应判定为损坏。"""
import tempfile
from pathlib import Path
from photo_tool.verify import verify_images, get_corrupted_paths


def test_verify_invalid_file(tmp_path):
    # 写一个非图片内容、后缀为 .jpg 的文件
    bad = tmp_path / "bad.jpg"
    bad.write_text("not an image")
    result = verify_images([tmp_path])
    assert len(result) == 1
    assert result[0]["ok"] is False
    assert "path" in result[0] and "error" in result[0]
    corrupted = get_corrupted_paths([tmp_path])
    assert len(corrupted) == 1
    assert corrupted[0] == str(bad)
