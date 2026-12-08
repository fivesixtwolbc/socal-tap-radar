import re
from typing import List
from bs4 import BeautifulSoup
from .base import TapItem, fetch_html
from normalizer import is_noise_item, extract_abv


def scrape_untappd(venue: dict) -> List[TapItem]:
    html = fetch_html(venue["url"])
    soup = BeautifulSoup(html, "html.parser")
    taps: List[TapItem] = []

    # Untappd Business web embeds & menu containers
    items = soup.select(".beer-info, .menu-item-details, [data-beer-id], .untappd-menu-item")
    for el in items:
        name_el = el.select_one(".beer-name, h4, h3, a[href*='/b/']")
        beer_name = name_el.get_text(" ", strip=True) if name_el else ""
        beer_name = re.sub(r"^\d+\.\s*", "", beer_name).strip()

        if not beer_name or is_noise_item(beer_name):
            continue

        style_el = el.select_one(".beer-style, .style")
        brewery_el = el.select_one(".brewery, .beer-brewery")
        desc_el = el.select_one(".beer-description, .description, p")
        full_text = el.get_text(" ", strip=True)

        raw_style = style_el.get_text(" ", strip=True) if style_el else ""
        brewery = brewery_el.get_text(" ", strip=True) if brewery_el else venue["name"]
        notes = desc_el.get_text(" ", strip=True) if desc_el else ""
        abv = extract_abv(full_text)

        is_guest = brewery.lower() not in venue["name"].lower() and venue["name"].lower() not in brewery.lower()

        taps.append(
            TapItem(
                beer=beer_name,
                brewery=brewery,
                is_guest=is_guest,
                raw_style=raw_style,
                abv=abv,
                notes=notes,
            )
        )

    return _dedupe(taps)


def _dedupe(taps: List[TapItem]) -> List[TapItem]:
    seen = set()
    out = []
    for t in taps:
        k = t.beer.lower()
        if k not in seen:
            seen.add(k)
            out.append(t)
    return out
