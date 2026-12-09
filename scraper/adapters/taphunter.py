import re
from typing import List
from bs4 import BeautifulSoup
from .base import TapItem, fetch_html
from normalizer import is_noise_item, extract_abv

SKIP_PHRASES = (
    "taphunter", "privacy policy", "all rights reserved", "draft menus",
    "bottlecraft, inc", "for the planet", "donated", "community impact",
    "on deck", "wine", "kombucha", "cider"
)


def _is_junk(text: str) -> bool:
    low = (text or "").strip().lower()
    if not low or is_noise_item(low):
        return True
    if low.startswith("$") or "oz:" in low or low.endswith("abv"):
        return True
    return any(p in low for p in SKIP_PHRASES)


def scrape_taphunter(venue: dict) -> List[TapItem]:
    html = fetch_html(venue["url"], render_js=True)
    soup = BeautifulSoup(html, "html.parser")
    taps: List[TapItem] = []

    for tag in soup.select("nav, header, footer, script, style, noscript"):
        tag.decompose()

    lines = [re.sub(r"\s+", " ", ln).strip() for ln in soup.get_text("\n").splitlines() if ln.strip()]

    for idx, line in enumerate(lines):
        abv = extract_abv(line)
        if abv is None or abv < 2.0:
            continue

        # Look up to 3 lines back for style and beer name
        prev_lines = [lines[i] for i in range(max(0, idx - 3), idx) if not _is_junk(lines[i])]
        if not prev_lines:
            continue

        if len(prev_lines) >= 2:
            raw_style = prev_lines[-1]
            beer_name = re.sub(r"^\d+[\.)]\s*", "", prev_lines[-2]).strip(" *•-")
        else:
            beer_name = re.sub(r"^\d+[\.)]\s*", "", prev_lines[-1]).strip(" *•-")
            raw_style = ""

        if _is_junk(beer_name):
            continue

        # Next non-junk line after ABV is often the brewery name
        brewery = venue["name"]
        for nxt in lines[idx + 1 : idx + 4]:
            if not _is_junk(nxt) and extract_abv(nxt) is None:
                brewery = nxt
                break

        is_guest = (
            bool(venue.get("is_taproom_only", False))
            or (brewery.lower() not in venue["name"].lower() and venue["name"].lower() not in brewery.lower())
        )

        taps.append(
            TapItem(
                beer=beer_name,
                brewery=brewery,
                is_guest=is_guest,
                raw_style=raw_style,
                abv=abv,
                notes=f"{raw_style} | {brewery}".strip(" |"),
            )
        )

    seen = set()
    unique: List[TapItem] = []
    for t in taps:
        k = t.beer.lower()
        if k not in seen:
            seen.add(k)
            unique.append(t)
    return unique
