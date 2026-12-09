import re
from typing import List
from bs4 import BeautifulSoup
from .base import TapItem, fetch_html
from normalizer import is_noise_item, extract_abv

NON_BEER_KEYWORDS = (
    "pinot", "cabernet", "chardonnay", "sauvignon", "prosecco", "rosé",
    "cider", "margarita", "paloma", "coke", "sprite", "lemonade", "root beer", "hop water"
)


def scrape_custom_html(venue: dict) -> List[TapItem]:
    html = fetch_html(venue["url"], render_js=bool(venue.get("render_js", False)))
    soup = BeautifulSoup(html, "html.parser")
    taps: List[TapItem] = []

    # Remove nav/header/footer noise before scanning
    for tag in soup.select("nav, header, footer, script, style"):
        tag.decompose()

    # Pass 1: Line-by-line ABV anchor scan (handles Square/Toast menus like ISM Brewing)
    body_lines = [line.strip() for line in soup.get_text("\n").splitlines() if line.strip()]
    for idx, line in enumerate(body_lines):
        abv = extract_abv(line)
        if abv is None:
            continue
        # Ignore marketing percentages like "1% of our sales"
        if "abv" not in line.lower() and "%" in line:
            continue
        if any(bad in line.lower() for bad in NON_BEER_KEYWORDS):
            continue

        # Look 1-2 lines above for the beer name (skipping dollar prices like $8.50)
        beer_name = ""
        for back in (1, 2):
            if idx - back >= 0:
                candidate = re.sub(r"^\d+\.\s*", "", body_lines[idx - back]).strip()
                if candidate.startswith("$") or is_noise_item(candidate):
                    continue
                if any(bad in candidate.lower() for bad in NON_BEER_KEYWORDS):
                    beer_name = ""
                    break
                beer_name = candidate
                break

        if not beer_name:
            continue

        raw_style = re.sub(r"\d+(?:\.\d+)?\s*%\s*abv", "", line, flags=re.I).strip(" -|•")
        notes = body_lines[idx + 1] if idx + 1 < len(body_lines) and not body_lines[idx + 1].startswith("$") else ""

        # Detect "Beer Name by Guest Brewery" pattern (e.g., "Saison Bernice by Sante Adarius")
        brewery = venue["name"]
        is_guest = bool(venue.get("is_taproom_only", False))
        if " by " in beer_name.lower():
            parts = re.split(r"\s+by\s+", beer_name, maxsplit=1, flags=re.I)
            beer_name = parts[0].strip()
            brewery = parts[1].strip()
            is_guest = True

        taps.append(
            TapItem(
                beer=beer_name,
                brewery=brewery,
                is_guest=is_guest,
                raw_style=raw_style,
                abv=abv,
                notes=f"{raw_style} | {notes}".strip(" |"),
            )
        )

    seen = set()
    unique_taps: List[TapItem] = []
    for item in taps:
        key = item.beer.lower()
        if key not in seen:
            seen.add(key)
            unique_taps.append(item)

    return unique_taps
