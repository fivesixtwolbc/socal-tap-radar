import re
from typing import List
from bs4 import BeautifulSoup
from .base import TapItem, fetch_html
from normalizer import is_noise_item, extract_abv


def scrape_custom_html(venue: dict) -> List[TapItem]:
    html = fetch_html(venue["url"])
    soup = BeautifulSoup(html, "html.parser")
    taps: List[TapItem] = []

    selector = venue.get("selector") or (
        "article[class*='beer'], div[class*='beer-item'], div[class*='tap-item'], "
        "li[class*='beer'], tr[class*='tap'], .taplist-item, .beer-card"
    )
    candidates = soup.select(selector)

    for el in candidates:
        # Skip header/footer navigation containers
        if el.find_parent(["nav", "header", "footer"]):
            continue

        lines = [line.strip() for line in el.get_text("\n").splitlines() if line.strip()]
        if not lines:
            continue

        beer_name = re.sub(r"^\d+\.\s*", "", lines[0]).strip()
        if is_noise_item(beer_name):
            continue

        rest = " | ".join(lines[1:5])
        abv = extract_abv(rest)

        taps.append(
            TapItem(
                beer=beer_name,
                brewery=venue["name"],
                is_guest=bool(venue.get("is_taproom_only", False)),
                raw_style=lines[1] if len(lines) > 1 else "",
                abv=abv,
                notes=rest,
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
