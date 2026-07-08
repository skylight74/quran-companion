from pathlib import Path

import pytest

from fetch_fonts import FontVerifyError, verify_font

FIXTURE = Path(__file__).parent / "data" / "QCF4001_COLOR.ttf"


def test_verify_accepts_real_page1_font():
    verify_font(FIXTURE, page=1)  # must not raise


def test_verify_rejects_wrong_page_number():
    with pytest.raises(FontVerifyError, match="family"):
        verify_font(FIXTURE, page=2)  # family says 001, we asked for 002


def test_verify_rejects_non_font(tmp_path):
    bad = tmp_path / "QCF4001_COLOR.ttf"
    bad.write_bytes(b"<!doctype html>not a font")
    with pytest.raises(FontVerifyError):
        verify_font(bad, page=1)
