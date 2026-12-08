from dataclasses import dataclass, field, asdict
from typing import List
import requests

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
}


@dataclass
class TapItem:
    beer: str
    brewery: str
    is_guest: bool = False
    raw_style: str = ""
    normalized_style: str = "Other / Specialty"
    style_tags: List[str] = field(default_factory=list)
    abv: float | None = None
    first_seen: str = ""
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def fetch_html(url: str, timeout: int = 20) -> str:
    resp = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
    resp.raise_for_status()
    return resp.text
