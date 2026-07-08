import pytest

from generate_db import LayoutError, build_ayah_glyphs, build_page_lines


def w(line, glyph, surah, ayah, position, is_end=False):
    return {"line": line, "glyph": glyph, "is_end": is_end, "surah": surah, "ayah": ayah, "position": position}


def test_simple_page_with_frame_and_bsml():
    # surah 112 starts at line 3; line 1 = frame, line 2 = bsml
    words = [
        w(3, "ﭑ", 112, 1, 1),
        w(3, "ﭒ", 112, 1, 2, is_end=True),
        w(4, "ﭓ", 112, 2, 1),
        w(4, "ﭔ", 112, 2, 2, is_end=True),
    ]
    lines = build_page_lines(words, page=604)
    assert lines[0] == "frame_112"
    assert lines[1] == "bsml"
    assert lines[2] == "ﭑﭒ:"
    assert lines[3] == "ﭓﭔ:"


def test_surah_9_gets_frame_but_no_bsml():
    words = [w(2, "ﭠ", 9, 1, 1), w(2, "ﭡ", 9, 1, 2, is_end=True)]
    lines = build_page_lines(words, page=187)
    assert lines == ["frame_9", "ﭠﭡ:"]


def test_unexplained_header_line_raises():
    # gap at line 1 but no surah starts on the page
    words = [w(2, "ﭠ", 3, 5, 1, is_end=True)]
    with pytest.raises(LayoutError):
        build_page_lines(words, page=100)


def test_ayah_glyphs_space_joined():
    glyphs = build_ayah_glyphs({(1, 1): ["ﱁ", "ﱂ", "ﱅ"]})
    assert glyphs[(1, 1)] == "ﱁ ﱂ ﱅ"


def test_page_1_ornamental_frontispiece_collapses_to_blank_line():
    # real page 1 shape: mushaf-19 API places Al-Fatiha's words on lines 9-15
    # (the unwan artwork occupies the unlabeled space above); qcf_v2 collapses
    # that into a single leading blank line before frame_1 (no bsml: surah 1's
    # basmalah IS verse 1:1)
    words = [
        w(9, "ﭑ", 1, 1, 1),
        w(9, "ﭒ", 1, 1, 2, is_end=True),
    ]
    lines = build_page_lines(words, page=1)
    assert lines == ["", "frame_1", "ﭑﭒ:"]


def test_page_2_ornamental_frontispiece_with_bsml():
    # real page 2 shape: Al-Baqarah's words start on line 10; frame_2 and
    # bsml both collapse under the same single leading blank line
    words = [
        w(10, "ﭑ", 2, 1, 1),
        w(10, "ﭒ", 2, 1, 2, is_end=True),
    ]
    lines = build_page_lines(words, page=2)
    assert lines == ["", "frame_2", "bsml", "ﭑﭒ:"]


def test_opener_shape_on_other_page_raises():
    # the exact structural shape of page 1's frontispiece (large contiguous
    # leading header run exceeding markers needed) must NOT silently
    # collapse on a page outside OPENER_PAGES -- it's an unexplained layout
    # surprise there, not a known frontispiece
    words = [
        w(9, "ﭑ", 1, 1, 1),
        w(9, "ﭒ", 1, 1, 2, is_end=True),
    ]
    with pytest.raises(LayoutError):
        build_page_lines(words, page=50)
