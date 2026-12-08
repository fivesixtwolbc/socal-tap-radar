from datetime import datetime, timezone
import json
from pathlib import Path

from normalizer import normalize_style
from adapters.custom_html import scrape_custom_html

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
    if source_type in ("custom_html", "untappd", "digitalpour"):
        return scrape_custom_html(venue)
    raise ValueError(f"Unsupported source_type: {source_type}")


def main() -> None:
    config = json.loads(VENUES_FILE.read_text(encoding="utf-8"))
    previous_map = load_existing_venues()
    now_iso = datetime.now(timezone.utc).isoformat()
    output_venues = []

    for venue in config.get("venues", []):
        vid = venue["id"]
        prev = previous_map.get(vid)

        try:
            raw_taps = run_adapter(venue)
            normalized_taps = []
            for tap in raw_taps:
                tap.normalized_style = normalize_style(tap.raw_style, tap.notes)
                normalized_taps.append(tap.to_dict())

            if normalized_taps:
                output_venues.append({
                    "id": vid,
                    "name": venue["name"],
                    "branch": venue.get("branch", ""),
                    "region": venue["region"],
                    "url": venue["url"],
                    "status": "ok",
                    "last_scraped": now_iso,
                    "taps": normalized_taps,
                })
            elif prev and prev.get("taps"):
                output_venues.append({**prev, "status": "stale_empty"})
            else:
                output_venues.append({
                    "id": vid,
                    "name": venue["name"],
                    "branch": venue.get("branch", ""),
                    "region": venue["region"],
                    "url": venue["url"],
                    "status": "empty",
                    "last_scraped": now_iso,
                    "taps": [],
                })
        except Exception as exc:
            if prev and prev.get("taps"):
                output_venues.append({
                    **prev,
                    "status": "stale_error",
                    "last_error": str(exc)[:160],
                })
            else:
                output_venues.append({
                    "id": vid,
                    "name": venue["name"],
                    "branch": venue.get("branch", ""),
                    "region": venue["region"],
                    "url": venue["url"],
                    "status": "error",
                    "last_scraped": now_iso,
                    "last_error": str(exc)[:160],
                    "taps": [],
                })

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "last_updated": now_iso,
        "venues": output_venues,
    }
    OUTPUT_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
