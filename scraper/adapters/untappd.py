import re
from typing import List
from bs4 import BeautifulSoup
from .base import TapItem, fetch_html
from normalizer import is_noise_item, extract_abv


def scrape_untappd(venue: dict) -> List[TapItem]:
    html = fetch_html(venue["url"])
    soup = BeautifulSoup(html, "html.parser")
    taps: List[TapItem] = []

    # Untappd Verified Venue menu rows + embedded menu widgets
    items = soup.select(".menu-section-list li, .beer-details, .menu-item-details, [data-beer-id]")
    for el in items:
        name_el = el.select_one("h5 a, .beer-name a, .beer-name, h4 a, h4")
        if not name_el:
            continue

        beer_name = re.sub(r"^\d+\.\s*", "", name_el.get_text(" ", strip=True)).strip()
        if not beer_name or is_noise_item(beer_name):
            continue

        style_el = el.select_one("h5 em, .beer-style, .style")
        brewery_el = el.select_one("p a[href*='/brewery/'], .brewery, .beer-brewery, span a[href*='/w/']")
        desc_el = el.select_one(".beer-description, .description, p.desc")
        full_text = el.get_text(" ", strip=True)

        raw_style = style_el.get_text(" ", strip=True) if style_el else ""
        brewery = brewery_el.get_text(" ", strip=True) if brewery_el else venue["name"]
        notes = desc_el.get_text(" ", strip=True) if desc_el else ""
        abv = extract_abv(full_text)

        # Skip non-beer merch/glassware/cocktails if flagged as Miscellaneous with no ABV
        if "miscellaneous" in raw_style.lower() and abv is None:
            continue

        is_guest = (
            bool(venue.get("is_taproom_only", False))
            or (
                brewery.lower() not in venue["name"].lower()
                and venue["name"].lower() not in brewery.lower()
            )
        )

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
