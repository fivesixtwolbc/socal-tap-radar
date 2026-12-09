import re
from typing import List
from bs4 import BeautifulSoup
from .base import TapItem, fetch_html
from normalizer import is_noise_item, extract_abv


def scrape_taphunter(venue: dict) -> List[TapItem]:
    html = fetch_html(venue["url"], render_js=True)
    soup = BeautifulSoup(html, "html.parser")
    taps: List[TapItem] = []

    for tag in soup.select("nav, header, footer, script, style"):
        tag.decompose()

    # TapHunter renders each beer block with "% ABV" and brewery/style lines
    lines = [line.strip() for line in soup.get_text("\n").splitlines() if line.strip()]
    for idx, line in enumerate(lines):
        abv = extract_abv(line)
        if abv is None or "abv" not in line.lower():
            continue

        # Look 1-2 lines back for beer name
        beer_name = ""
        raw_style = ""
        for back in (1, 2):
            if idx - back < 0:
                continue
            cand = re.sub(r"^\d+\.\s*", "", lines[idx - back]).strip()
            if is_noise_item(cand) or cand.startswith("$") or "tap list" in cand.lower():
                continue
            if back == 1 and len(cand) < 45 and idx - 2 >= 0 and not lines[idx - 2].startswith("$"):
                # Pattern: Line -2 = Beer Name, Line -1 = Style, Line 0 = X.X% ABV
                possible_name = re.sub(r"^\d+\.\s*", "", lines[idx - 2]).strip()
                if not is_noise_item(possible_name) and "tap list" not in possible_name.lower():
                    beer_name = possible_name
                    raw_style = cand
                    break
            beer_name = cand
            break

        if not beer_name:
            continue

        if not raw_style:
            raw_style = re.sub(r"\d+(?:\.\d+)?\s*%\s*abv.*", "", line, flags=re.I).strip(" -|")

        brewery = lines[idx + 1] if idx + 1 < len(lines) and not lines[idx + 1].startswith("$") and "oz:" not in lines[idx + 1].lower() else venue["name"]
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
