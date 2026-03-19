"""EXIF 时间格式与解析测试。"""
from datetime import datetime
import pytest
from photo_tool.exif import (
    EXIF_TIME_FORMAT,
    format_exif_datetime,
    parse_exif_datetime,
)


def test_format_exif_datetime():
    dt = datetime(2024, 3, 15, 14, 30, 22)
    assert format_exif_datetime(dt) == "2024:03:15 14:30:22"


def test_parse_exif_datetime():
    assert parse_exif_datetime(b"2024:03:15 14:30:22") == datetime(2024, 3, 15, 14, 30, 22)
    assert parse_exif_datetime(b"2020:01:01 00:00:00") == datetime(2020, 1, 1, 0, 0, 0)
    assert parse_exif_datetime(b"") is None
    assert parse_exif_datetime(b"invalid") is None
