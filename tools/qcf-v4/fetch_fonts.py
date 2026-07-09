"""Download and verify the 604 QCF V4 tajweed page fonts.

Primary CDN: quran.com; mirror: static-cdn.tarteel.ai. Files are stored as
QCF4{NNN}_COLOR.ttf so basename == internal family name (V2 convention).
"""
import argparse
import sys
import time
from pathlib import Path

import requests
from fontTools.ttLib import TTFont

PRIMARY = "https://quran.com/fonts/quran/hafs/v4/colrv1/ttf/p{n}.ttf"
MIRROR = "https://static-cdn.tarteel.ai/qul/fonts/quran_fonts/v4-tajweed/ttf/p{n}.ttf?v=3.1"
PAGES = 604


class FontVerifyError(Exception):
    pass


def expected_family(page: int) -> str:
    return f"QCF4{page:03d}_COLOR"


def verify_font(path: Path, page: int) -> None:
    try:
        font = TTFont(path)
    except Exception as exc:
        raise FontVerifyError(f"{path.name}: not a valid font: {exc}") from exc
    for table in ("COLR", "CPAL", "cmap", "glyf"):
        if table not in font:
            raise FontVerifyError(f"{path.name}: missing {table} table")
    if font["COLR"].version != 0:
        raise FontVerifyError(f"{path.name}: COLR version {font['COLR'].version}, expected 0")
    if len(font["CPAL"].palettes) < 2:
        raise FontVerifyError(f"{path.name}: fewer than 2 CPAL palettes")
    family = font["name"].getDebugName(1)
    if family != expected_family(page):
        raise FontVerifyError(f"{path.name}: family '{family}' != expected '{expected_family(page)}'")


def fetch(page: int, out_dir: Path, retries: int = 3) -> Path:
    dest = out_dir / f"{expected_family(page)}.ttf"
    if dest.exists():
        return dest
    last_exc: Exception = RuntimeError("unreachable")
    for url_tpl in (PRIMARY, MIRROR):
        for attempt in range(retries):
            try:
                resp = requests.get(url_tpl.format(n=page), timeout=30)
                resp.raise_for_status()
                tmp = dest.with_suffix(".ttf.tmp")
                tmp.write_bytes(resp.content)
                tmp.replace(dest)
                return dest
            except Exception as exc:  # noqa: BLE001 - retry any transport error
                last_exc = exc
                time.sleep(1 + attempt)
    raise RuntimeError(f"page {page}: all download attempts failed: {last_exc}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "out" / "fonts")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    failures = []
    for page in range(1, PAGES + 1):
        try:
            path = fetch(page, args.out)
        except RuntimeError as exc:
            failures.append(str(exc))
        else:
            try:
                verify_font(path, page)
            except FontVerifyError as exc:
                failures.append(str(exc))
                path.unlink()  # do not keep a bad file for the next run
        if page % 100 == 0:
            print(f"{page}/{PAGES} done", flush=True)
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    print(f"all {PAGES} fonts verified in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
