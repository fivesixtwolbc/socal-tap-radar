import re
from typing import List
from bs4 import BeautifulSoup
from .base import TapItem, fetch_html
from normalizer import is_noise_item, extract_abv

NON_BEER_KEYWORDS = (
    "pinot", "cabernet", "chardonnay", "sauvignon", "prosecco", "rosé",
    "cider", "margarita", "paloma", "coke", "sprite", "lemonade", "root beer", "hop water",
    "gift card", "merchandise", "t-shirt", "hoodie"
)


def _clean_beer_and_brewery(raw_name: str, default_brewery: str, taproom_only: bool) -> tuple[str, str, bool]:
    beer_name = re.sub(r"^\d+[\.)]\s*", "", (raw_name or "").strip()).strip("*•- ")
    brewery = default_brewery
    is_guest = taproom_only

    match_by = re.search(r"\s+(?:by|buy)\s+(.+)$", beer_name, flags=re.IGNORECASE)
    if match_by:
        brewery = match_by.group(1).strip(" .)")
        beer_name = beer_name[:match_by.start()].strip(" .(")
        is_guest = True

    return beer_name, brewery, is_guest


def scrape_custom_html(venue: dict) -> List[TapItem]:
    html = fetch_html(venue["url"], render_js=bool(venue.get("render_js", False)))
    soup = BeautifulSoup(html, "html.parser")
    taps: List[TapItem] = []

    for tag in soup.select("nav, header, footer, script, style, noscript"):
        tag.decompose()

    # Pass 1: Structured menu cards/rows if a custom selector is provided
    if venue.get("selector"):
        for el in soup.select(venue["selector"]):
            lines = [line.strip() for line in el.get_text("\n").splitlines() if line.strip()]
            if not lines:
                continue
            beer_name, brewery, is_guest = _clean_beer_and_brewery(
                lines[0], venue["name"], bool(venue.get("is_taproom_only", False))
            )
            if not beer_name or is_noise_item(beer_name):
                continue
            rest = " | ".join(lines[1:5])
            taps.append(
                TapItem(
                    beer=beer_name,
                    brewery=brewery,
                    is_guest=is_guest,
                    raw_style=lines[1] if len(lines) > 1 else "",
                    abv=extract_abv(rest),
                    notes=rest,
                )
            )

    # Pass 2: Heading/item-driven extraction (decoupled from ABV so beers without ABV still load)
    if not taps:
        for heading in soup.select("h2, h3, h4, h5, strong"):
            if heading.find_parent(["nav", "header", "footer"]):
                continue
            title_text = heading.get_text(" ", strip=True)
            beer_name, brewery, is_guest = _clean_beer_and_brewery(
                title_text, venue["name"], bool(venue.get("is_taproom_only", False))
            )
            if not beer_name or is_noise_item(beer_name):
                continue
            if any(bad in beer_name.lower() for bad in NON_BEER_KEYWORDS):
                continue

            # Look at nearby sibling/parent text for style and optional ABV
            parent = heading.find_parent(["li", "article", "div", "tr"])
            context_lines = []
            if parent:
                context_lines = [
                    ln.strip() for ln in parent.get_text("\n").splitlines()
                    if ln.strip() and ln.strip() != title_text and not ln.strip().startswith("$")
                ]

            context_joined = " | ".join(context_lines[:4])
            if any(bad in context_joined.lower() for bad in NON_BEER_KEYWORDS):
                continue

            raw_style = context_lines[0] if context_lines else ""
            abv = extract_abv(context_joined)

            taps.append(
                TapItem(
                    beer=beer_name,
                    brewery=brewery,
                    is_guest=is_guest,
                    raw_style=raw_style,
                    abv=abv,
                    notes=context_joined,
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
