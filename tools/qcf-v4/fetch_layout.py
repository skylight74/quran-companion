"""Sweep the open quran.com API for the V4 tajweed layout (mushaf=19).

Caches raw responses under data/pages/{N}.json (a JSON list, one element per
paginated response). code_v2 is the glyph field: V4 tajweed reuses V2
codepoints; only pagination/line breaks differ (1441H print).
"""
import argparse
import json
import time
from pathlib import Path

import requests

API = (
    "https://api.qurancdn.com/api/qdc/verses/by_page/{page}"
    "?words=true&mushaf=19&word_fields=code_v2&per_page=50&page={sub}"
)
PAGES = 604


def fetch_page(page: int, data_dir: Path, retries: int = 3) -> bool:
    dest = data_dir / "pages" / f"{page}.json"
    if dest.exists():
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    responses, sub = [], 1
    while True:
        last_exc: Exception = RuntimeError("unreachable")
        for attempt in range(retries):
            try:
                resp = requests.get(API.format(page=page, sub=sub), timeout=30)
                resp.raise_for_status()
                body = resp.json()
                break
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                time.sleep(1 + attempt)
        else:
            raise RuntimeError(f"page {page} sub {sub}: {last_exc}")
        responses.append(body)
        if not body.get("pagination", {}).get("next_page"):
            break
        sub += 1
    tmp = dest.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(responses, ensure_ascii=False))
    tmp.replace(dest)
    return True


def parse_page_json(responses: list) -> list[dict]:
    words = []
    for body in responses:
        for verse in body["verses"]:
            surah, ayah = (int(x) for x in verse["verse_key"].split(":"))
            for w in sorted(verse["words"], key=lambda w: w["position"]):
                words.append(
                    {
                        "line": int(w["line_number"]),
                        "glyph": w["code_v2"],
                        "is_end": w["char_type_name"] == "end",
                        "surah": surah,
                        "ayah": ayah,
                        "position": int(w["position"]),
                    }
                )
    words.sort(key=lambda w: (w["surah"], w["ayah"], w["position"]))
    return words


def load_page_words(page: int, data_dir: Path) -> list[dict]:
    raw = json.loads((data_dir / "pages" / f"{page}.json").read_text())
    return parse_page_json(raw)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path(__file__).parent / "data")
    args = parser.parse_args()
    for page in range(1, PAGES + 1):
        fetched = fetch_page(page, args.data)
        if page % 50 == 0:
            print(f"{page}/{PAGES} fetched", flush=True)
        if fetched:
            time.sleep(0.2)  # be polite to the open API
    # hard assertion from the spec: line_number must exist in the response
    first = load_page_words(1, args.data)
    assert first and all("line" in w for w in first), "line_number missing from API response"
    print("sweep complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
