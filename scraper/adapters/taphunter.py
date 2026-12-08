import re
from typing import List
from bs4 import BeautifulSoup
from .base import TapItem, fetch_html
from normalizer import is_noise_item, extract_abv


def scrape_taphunter(venue: dict) -> List[TapItem]:
    html = fetch_html(venue["url"])
    soup = BeautifulSoup(html, "html.parser")
    taps: List[TapItem] = []

    # TapHunter location menu rows
    items = soup.select(".menu-item, .drink-item, li[class*='beer'], tr[class*='drink'], .beer-list-item, div[itemtype*='MenuItem']")
    for el in items:
        lines = [line.strip() for line in el.get_text("\n").splitlines() if line.strip()]
        if not lines:
            continue

        beer_name = re.sub(r"^\d+\.\s*", "", lines[0]).strip()
        if is_noise_item(beer_name):
            continue

        full_text = " | ".join(lines[1:])
        abv = extract_abv(full_text)

        # TapHunter typically lists Style, ABV, and Brewery on adjacent lines
        raw_style = ""
        brewery = venue["name"]
        for line in lines[1:4]:
            if "%" in line and not raw_style:
                raw_style = re.sub(r"\d+(?:\.\d+)?\s*%\s*abv", "", line, flags=re.I).strip(" -|")
            elif not raw_style and len(line) < 55:
                raw_style = line
            elif len(line) < 55 and line != raw_style:
                brewery = line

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
                notes=full_text,
            )
        )

    # Fallback: scan TapHunter beer links if wrapper classes differ
    if not taps:
        for link in soup.select("a[href*='/beer/']"):
            beer_name = link.get_text(" ", strip=True)
            if not beer_name or is_noise_item(beer_name):
                continue
            parent = link.find_parent(["li", "tr", "div"])
            context = parent.get_text(" | ", strip=True) if parent else ""
            taps.append(
                TapItem(
                    beer=beer_name,
                    brewery=venue["name"],
                    is_guest=bool(venue.get("is_taproom_only", False)),
                    raw_style="",
                    abv=extract_abv(context),
                    notes=context,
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
