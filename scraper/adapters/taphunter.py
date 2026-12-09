import re
from typing import List
from bs4 import BeautifulSoup
from .base import TapItem, fetch_html
from normalizer import is_noise_item, extract_abv


def scrape_taphunter(venue: dict) -> List[TapItem]:
    html = fetch_html(venue["url"], render_js=True)
    soup = BeautifulSoup(html, "html.parser")
    taps: List[TapItem] = []

    for tag in soup.select("nav, header, footer, script, style, noscript"):
        tag.decompose()

    blocks = soup.select(
        "[class*='beer-item'], [class*='drink-item'], [class*='tap-item'], "
        "[class*='menu-item'], li[class*='beer'], tr"
    )

    for block in blocks:
        if block.find_parent(["nav", "header", "footer"]):
            continue
        lines = [ln.strip() for ln in block.get_text("\n").splitlines() if ln.strip()]
        if not lines:
            continue

        beer_name = re.sub(r"^\d+[\.)]\s*", "", lines[0]).strip(" *•-")
        if not beer_name or is_noise_item(beer_name) or beer_name.startswith("$"):
            continue

        rest_lines = [ln for ln in lines[1:5] if not ln.startswith("$") and "oz:" not in ln.lower()]
        joined = " | ".join(rest_lines)
        abv = extract_abv(joined)

        raw_style = ""
        brewery = venue["name"]
        for ln in rest_lines:
            if "abv" in ln.lower() and not raw_style:
                cleaned_style = re.sub(r"\d+(?:\.\d+)?\s*%\s*abv\b", "", ln, flags=re.I).strip(" -|•")
                if cleaned_style:
                    raw_style = cleaned_style
            elif not raw_style and len(ln) < 60:
                raw_style = ln
            elif len(ln) < 60 and ln != raw_style:
                brewery = ln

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
                notes=joined,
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
