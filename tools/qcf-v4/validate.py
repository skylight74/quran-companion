"""Data contract for the generated V4 tables. Every structural check runs
against qcf_v2 (ground truth) first — if v2 fails a check, the CHECK is
wrong, not the data. cmap coverage runs for v4 only (v2 fonts not needed).

Run: .venv/bin/python -m pytest validate.py -v
"""
import re
import sqlite3
from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

ASSETS = Path(__file__).parent.parent.parent / "assets"
FONTS = Path(__file__).parent / "out" / "fonts"
MARKER = re.compile(r"^(frame_\d+|bsml)$")
LEGACY_SPACER = "ﭐ"


@pytest.fixture(scope="module")
def glyphs():
    con = sqlite3.connect(ASSETS / "glyphs.db")
    yield con
    con.close()


@pytest.fixture(scope="module")
def quran():
    con = sqlite3.connect(ASSETS / "quran.db")
    yield con
    con.close()


def page_lines(glyphs, col, page):
    row = glyphs.execute(f"SELECT {col} FROM pages WHERE page_no=?", (page,)).fetchone()
    return [l for l in row[0].split("\n") if l.strip()]


@pytest.mark.parametrize("col", ["qcf_v2", "qcf_v4"])
def test_604_nonempty_pages(glyphs, col):
    rows = glyphs.execute(f"SELECT count(*) FROM pages WHERE {col} IS NOT NULL AND length({col}) > 0").fetchone()
    assert rows[0] == 604


@pytest.mark.parametrize("col", ["qcf_v2", "qcf_v4"])
def test_15_lines_per_page_except_openers(glyphs, col):
    for page in range(3, 605):
        n = len(page_lines(glyphs, col, page))
        assert n == 15, f"{col} page {page}: {n} lines"


@pytest.mark.parametrize("col", ["qcf_v2", "qcf_v4"])
def test_openers_match_v2_line_count(glyphs, col):
    """Pages 1 and 2 (ornamental frontispiece) don't follow the 15-line rule;
    instead the v4 non-empty line count must equal v2's for the same page —
    equality with ground truth, no magic number."""
    for page in (1, 2):
        v2_n = len(page_lines(glyphs, "qcf_v2", page))
        n = len(page_lines(glyphs, col, page))
        assert n == v2_n, f"{col} page {page}: {n} non-empty lines, v2 has {v2_n}"


@pytest.mark.parametrize("col", ["qcf_v2", "qcf_v4"])
def test_frame_and_bsml_totals(glyphs, col):
    frames = bsml = 0
    for page in range(1, 605):
        for line in page_lines(glyphs, col, page):
            if line.startswith("frame_"):
                frames += 1
            elif line == "bsml":
                bsml += 1
    assert frames == 114, f"{col}: {frames} frames"
    assert bsml == 112, f"{col}: {bsml} bsml lines"


@pytest.mark.parametrize("col", ["qcf_v2", "qcf_v4"])
def test_ayah_glyphs_complete(glyphs, col):
    n = glyphs.execute(
        f"SELECT count(*) FROM ayah_glyphs WHERE {col} IS NOT NULL AND length({col}) > 0"
    ).fetchone()[0]
    assert n == 6236


@pytest.mark.parametrize("table", ["verses_v2", "verses_v4"])
def test_verses_monotonic_pages(quran, table):
    pages = [r[0] for r in quran.execute(f"SELECT page FROM {table} ORDER BY id")]
    assert len(pages) == 6236
    assert all(b >= a for a, b in zip(pages, pages[1:])), f"{table}: page numbers regress"
    assert pages[-1] == 604


def test_verses_v4_text_identical_to_v2(quran):
    q = "SELECT sura_no, aya_no, aya_text, aya_text_emlaey, aya_text_annotated FROM {t} ORDER BY id"
    assert quran.execute(q.format(t="verses_v2")).fetchall() == quran.execute(q.format(t="verses_v4")).fetchall()


def test_v4_cmap_coverage(glyphs, quran):
    """Every codepoint on every v4 page must exist in that page's font cmap,
    and so must every codepoint of every verse's ayah_glyphs row (checked
    against the font of the page that verse's first word lands on).
    glyphs.db and quran.db are separate SQLite files, so the join happens
    in Python rather than SQL."""
    verse_page = {
        (sura_no, aya_no): page
        for sura_no, aya_no, page in quran.execute("SELECT sura_no, aya_no, page FROM verses_v4")
    }
    ayah_pages: dict[int, list[str]] = {}
    for surah, ayah, text in glyphs.execute(
        "SELECT surah, ayah, qcf_v4 FROM ayah_glyphs WHERE qcf_v4 IS NOT NULL"
    ):
        page = verse_page[(surah, ayah)]
        ayah_pages.setdefault(page, []).append(text)

    for page in range(1, 605):
        cmap = TTFont(FONTS / f"QCF4{page:03d}_COLOR.ttf").getBestCmap()
        for line in page_lines(glyphs, "qcf_v4", page):
            if MARKER.match(line):
                continue
            for ch in line.replace(":", ""):
                assert ord(ch) in cmap, f"page {page}: U+{ord(ch):04X} not in font"
        for text in ayah_pages.get(page, []):
            for ch in text:
                if ch == " ":
                    continue
                assert ord(ch) in cmap, f"page {page} ayah_glyphs: U+{ord(ch):04X} not in font"


def test_v4_no_legacy_spacer(glyphs):
    """U+FB50 is a blank legacy spacer glyph in v2 page fonts; V4 fonts don't
    map it, so its presence in v4 data would mean a regression to tofu."""
    rows = glyphs.execute("SELECT qcf_v4 FROM pages").fetchall()
    for (text,) in rows:
        assert LEGACY_SPACER not in text, "pages.qcf_v4: legacy spacer U+FB50 found"
    rows = glyphs.execute("SELECT qcf_v4 FROM ayah_glyphs WHERE qcf_v4 IS NOT NULL").fetchall()
    for (text,) in rows:
        assert LEGACY_SPACER not in text, "ayah_glyphs.qcf_v4: legacy spacer U+FB50 found"


def test_colon_totals_match_v2(glyphs):
    """Total ':' (ayah-end marker) count across all pages.qcf_v4 must equal
    the total across pages.qcf_v2 — equality between columns, not a constant."""
    v2_total = sum(row[0].count(":") for row in glyphs.execute("SELECT qcf_v2 FROM pages"))
    v4_total = sum(row[0].count(":") for row in glyphs.execute("SELECT qcf_v4 FROM pages"))
    assert v4_total == v2_total, f"qcf_v4 colon total {v4_total} != qcf_v2 colon total {v2_total}"
