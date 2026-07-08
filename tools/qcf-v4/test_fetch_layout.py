import json
from pathlib import Path

from fetch_layout import load_page_words, parse_page_json

SAMPLE = {
    "verses": [
        {
            "verse_key": "1:1",
            "words": [
                {"position": 1, "char_type_name": "word", "code_v2": "ﱁ", "line_number": 2, "location": "1:1:1"},
                {"position": 2, "char_type_name": "end", "code_v2": "ﱅ", "line_number": 2, "location": "1:1:2"},
            ],
        }
    ],
    "pagination": {"next_page": None},
}


def test_parse_extracts_ordered_words():
    words = parse_page_json([SAMPLE])
    assert words == [
        {"line": 2, "glyph": "ﱁ", "is_end": False, "surah": 1, "ayah": 1, "position": 1},
        {"line": 2, "glyph": "ﱅ", "is_end": True, "surah": 1, "ayah": 1, "position": 2},
    ]


def test_load_page_words_reads_cache(tmp_path):
    (tmp_path / "pages").mkdir()
    (tmp_path / "pages" / "1.json").write_text(json.dumps([SAMPLE]))
    assert load_page_words(1, tmp_path)[0]["glyph"] == "ﱁ"


def test_parse_orders_words_canonically_even_if_verses_are_out_of_order():
    out_of_order = {
        "verses": [
            {
                "verse_key": "1:2",
                "words": [
                    {"position": 1, "char_type_name": "word", "code_v2": "B", "line_number": 3, "location": "1:2:1"},
                ],
            },
            {
                "verse_key": "1:1",
                "words": [
                    {"position": 1, "char_type_name": "word", "code_v2": "A", "line_number": 2, "location": "1:1:1"},
                ],
            },
        ],
        "pagination": {"next_page": None},
    }
    words = parse_page_json([out_of_order])
    assert [(w["surah"], w["ayah"], w["position"]) for w in words] == [(1, 1, 1), (1, 2, 1)]
