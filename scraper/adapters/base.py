from dataclasses import dataclass, asdict
import requests

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
    )
}


@dataclass
class TapItem:
    beer: str
    brewery: str
    raw_style: str = ""
    normalized_style: str = "Other / Specialty"
    abv: str = ""
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def fetch_html(url: str, timeout: int = 20) -> str:
    resp = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
    resp.raise_for_status()
    return resp.text
