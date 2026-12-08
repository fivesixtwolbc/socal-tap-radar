from typing import List
from bs4 import BeautifulSoup
from .base import TapItem, fetch_html


def scrape_custom_html(venue: dict) -> List[TapItem]:
    html = fetch_html(venue["url"])
    soup = BeautifulSoup(html, "html.parser")
    taps: List[TapItem] = []

    candidates = soup.select("[class*='beer'], [class*='tap'], [class*='menu-item']")
    for el in candidates:
        text_lines = [line.strip() for line in el.get_text("\n").splitlines() if line.strip()]
        if not text_lines:
            continue
        beer_name = text_lines[0]
        if len(beer_name) < 2 or len(beer_name) > 90:
            continue

        joined = " | ".join(text_lines[1:4])
        taps.append(
            TapItem(
                beer=beer_name,
                brewery=venue["name"],
                raw_style=joined,
                notes=joined,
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
