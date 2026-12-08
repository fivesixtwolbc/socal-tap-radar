from datetime import datetime, timezone
import json
from pathlib import Path

from normalizer import classify_beer
from adapters.custom_html import scrape_custom_html
from adapters.untappd import scrape_untappd
from adapters.taphunter import scrape_taphunter

ROOT = Path(__file__).resolve().parent.parent
VENUES_FILE = ROOT / "scraper" / "venues.json"
OUTPUT_FILE = ROOT / "docs" / "data" / "taplist.json"


def load_existing_venues() -> dict:
    if not OUTPUT_FILE.exists():
        return {}
    try:
        data = json.loads(OUTPUT_FILE.read_text(encoding="utf-8"))
        return {v["id"]: v for v in data.get("venues", [])}
    except Exception:
        return {}


def run_adapter(venue: dict):
    source_type = venue.get("source_type", "custom_html")
    if source_type == "untappd":
        taps = scrape_untappd(venue)
        return taps if taps else scrape_custom_html(venue)
    if source_type == "taphunter":
        taps = scrape_taphunter(venue)
        return taps if taps else scrape_custom_html(venue)
    return scrape_custom_html(venue)


def venue_shell(venue: dict, now_iso: str, status: str, taps: list, extra: dict | None = None) -> dict:
    base = {
        "id": venue["id"],
        "name": venue["name"],
        "branch": venue.get("branch", ""),
        "region": venue["region"],
        "lat": venue.get("lat"),
        "lng": venue.get("lng"),
        "dog_friendly": bool(venue.get("dog_friendly", False)),
        "has_food": bool(venue.get("has_food", False)),
        "maps_url": venue.get("maps_url", ""),
        "url": venue["url"],
        "status": status,
        "last_scraped": now_iso,
        "taps": taps,
    }
    if extra:
        base.update(extra)
    return base


def main() -> None:
    config = json.loads(VENUES_FILE.read_text(encoding="utf-8"))
    previous_map = load_existing_venues()
    now_iso = datetime.now(timezone.utc).isoformat()
    output_venues = []

    for venue in config.get("venues", []):
        vid = venue["id"]
        prev = previous_map.get(vid)
        prev_first_seen = {
            t["beer"].lower(): t.get("first_seen", now_iso)
            for t in (prev.get("taps", []) if prev else [])
        }

        try:
            raw_taps = run_adapter(venue)
            normalized_taps = []
            for tap in raw_taps:
                primary, tags = classify_beer(tap.raw_style, tap.notes, tap.abv)
                tap.normalized_style = primary
                tap.style_tags = tags
                tap.first_seen = prev_first_seen.get(tap.beer.lower(), now_iso)
                normalized_taps.append(tap.to_dict())

            if normalized_taps:
                output_venues.append(venue_shell(venue, now_iso, "ok", normalized_taps))
            elif prev and prev.get("taps"):
                output_venues.append(venue_shell(venue, prev.get("last_scraped", now_iso), "stale_empty", prev["taps"]))
            else:
                output_venues.append(venue_shell(venue, now_iso, "empty", []))
        except Exception as exc:
            if prev and prev.get("taps"):
                output_venues.append(
                    venue_shell(
                        venue,
                        prev.get("last_scraped", now_iso),
                        "stale_error",
                        prev["taps"],
                        {"last_error": str(exc)[:160]},
                    )
                )
            else:
                output_venues.append(
                    venue_shell(venue, now_iso, "error", [], {"last_error": str(exc)[:160]})
                )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "last_updated": now_iso,
        "venues": output_venues,
    }
    OUTPUT_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
