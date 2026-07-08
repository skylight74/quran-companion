"""Generate qcf_v4 columns (glyphs.db) and verses_v4 (quran.db) from the
cached mushaf-19 API sweep. Conventions replicate qcf_v2's frame_{surah} /
bsml marker lines, ':' after each ayah-end glyph, and space-joined
ayah_glyphs -- with intentional differences from a naive per-API-word
reading:
  - Tokenization is per glyph codepoint, not per API word entry: a single
    mushaf-19 API word can bundle 2 QCF v2 codepoints in its `code_v2`
    field, with or without a literal embedded space (e.g. 'ﱆﱇ' or
    'ﱨ ﱩ'), but qcf_v2's own data always treats each codepoint as its
    own glyph token -- concatenated with no separator on page lines,
    space-joined in ayah_glyphs. Any embedded space in the API field is a
    serialization artifact, not a real separator, and is dropped.
  - qcf_v2 carries a legacy invisible spacer glyph (U+FB50, blank/
    0-contour in the V2 page fonts) at the start of most pages' first
    content line; V4 fonts do not include U+FB50 in their cmaps, so
    qcf_v4 omits it.
qcf_v2's own ayah_glyphs data also has ~192 pre-existing double-space
typos (found by comparing against this char-level tokenization); those
are not replicated. verses_v4 copies verses_v2 text columns verbatim and
takes `page` from the page containing the verse's first word.
"""
import argparse
import sqlite3
from pathlib import Path

from fetch_layout import PAGES, load_page_words

NO_BSML_SURAHS = {1, 9}
OPENER_PAGES = {1, 2}  # ornamental-frontispiece pages, byte-verified against qcf_v2


class LayoutError(Exception):
    pass


def glyph_chars(glyph: str) -> list[str]:
    """Split one API word's code_v2 field into its individual QCF glyph
    codepoints, dropping any embedded space (a serialization artifact, not
    a real separator)."""
    return [c for c in glyph if c != " "]


def render_line(words: list[dict], n: int) -> str:
    text = ""
    for w in (x for x in words if x["line"] == n):
        text += "".join(glyph_chars(w["glyph"]))
        if w["is_end"]:
            text += ":"
    return text


def build_page_lines(words: list[dict], page: int) -> list[str]:
    if not words:
        raise LayoutError(f"page {page}: no words")
    word_lines = sorted({w["line"] for w in words})
    header_lines = [n for n in range(1, word_lines[-1] + 1) if n not in set(word_lines)]

    starts = []  # surahs starting on this page, in appearance order
    for w in words:
        if w["ayah"] == 1 and w["position"] == 1 and w["surah"] not in starts:
            starts.append(w["surah"])
    expected = sum(1 + (s not in NO_BSML_SURAHS) for s in starts)

    # Ornamental frontispiece pages (1 and 2, byte-verified against qcf_v2):
    # the mushaf-19 API's printed-line grid reserves many blank lines above
    # the surah opening for the unwan artwork, but qcf_v2 collapses all of
    # that into a single leading blank line before the frame_/bsml markers.
    # Gated to OPENER_PAGES so this shape on any other page still raises
    # below instead of silently collapsing.
    is_leading_run = header_lines == list(range(1, len(header_lines) + 1))
    if page in OPENER_PAGES and expected > 0 and is_leading_run and len(header_lines) > expected:
        marker_lines = []
        for s in starts:
            marker_lines.append(f"frame_{s}")
            if s not in NO_BSML_SURAHS:
                marker_lines.append("bsml")
        lines = ["", *marker_lines]
        for n in word_lines:
            lines.append(render_line(words, n))
        return lines

    if len(header_lines) != expected:
        raise LayoutError(
            f"page {page}: {len(header_lines)} header lines {header_lines}, "
            f"expected {expected} for surah starts {starts}"
        )

    headers: dict[int, str] = {}
    queue = list(header_lines)
    for s in starts:
        headers[queue.pop(0)] = f"frame_{s}"
        if s not in NO_BSML_SURAHS:
            headers[queue.pop(0)] = "bsml"

    lines = []
    for n in range(1, word_lines[-1] + 1):
        if n in headers:
            lines.append(headers[n])
            continue
        lines.append(render_line(words, n))
    return lines


def build_ayah_glyphs(per_verse: dict) -> dict:
    return {key: " ".join(glyphs) for key, glyphs in per_verse.items()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path(__file__).parent / "data")
    parser.add_argument("--assets", type=Path, default=Path(__file__).parent.parent.parent / "assets")
    args = parser.parse_args()

    page_strings: dict[int, str] = {}
    per_verse: dict[tuple, list] = {}
    first_word_page: dict[tuple, int] = {}
    for page in range(1, PAGES + 1):
        words = load_page_words(page, args.data)
        page_strings[page] = "\n".join(build_page_lines(words, page))
        for w in words:
            key = (w["surah"], w["ayah"])
            per_verse.setdefault(key, []).extend(glyph_chars(w["glyph"]))
            if w["position"] == 1:
                first_word_page[key] = page
    ayah_strings = build_ayah_glyphs(per_verse)

    glyphs = sqlite3.connect(args.assets / "glyphs.db")
    for table in ("pages", "ayah_glyphs"):
        cols = [r[1] for r in glyphs.execute(f"PRAGMA table_info({table})")]
        if "qcf_v4" not in cols:
            glyphs.execute(f"ALTER TABLE {table} ADD COLUMN qcf_v4 TEXT")
    for page, text in page_strings.items():
        glyphs.execute("UPDATE pages SET qcf_v4=? WHERE page_no=?", (text, page))
    for (surah, ayah), text in ayah_strings.items():
        glyphs.execute("UPDATE ayah_glyphs SET qcf_v4=? WHERE surah=? AND ayah=?", (text, surah, ayah))
    glyphs.commit()
    glyphs.close()

    quran = sqlite3.connect(args.assets / "quran.db")
    quran.execute("DROP TABLE IF EXISTS verses_v4")
    quran.execute(
        """CREATE TABLE verses_v4 ("id" INTEGER, "jozz" INTEGER, "page" INTEGER,
           "sura_no" INTEGER, "sura_name_en" TEXT, "sura_name_ar" TEXT, "aya_no" INTEGER,
           "aya_text" TEXT, "aya_text_emlaey" TEXT, "aya_text_annotated" TEXT,
           PRIMARY KEY("id"))"""
    )
    rows = quran.execute(
        "SELECT id,jozz,page,sura_no,sura_name_en,sura_name_ar,aya_no,"
        "aya_text,aya_text_emlaey,aya_text_annotated FROM verses_v2 ORDER BY id"
    ).fetchall()
    for row in rows:
        row = list(row)
        key = (row[3], row[6])  # (sura_no, aya_no)
        if key not in first_word_page:
            raise LayoutError(f"verse {key} missing from mushaf-19 sweep")
        row[2] = first_word_page[key]
        quran.execute("INSERT INTO verses_v4 VALUES (?,?,?,?,?,?,?,?,?,?)", row)
    quran.commit()
    quran.close()
    print(f"wrote {len(page_strings)} pages, {len(ayah_strings)} ayat, {len(rows)} verses_v4 rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
