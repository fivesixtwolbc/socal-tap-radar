import re
from typing import Tuple, List

NAV_NOISE = {
    "home", "menu", "to-go", "events", "food", "about", "contact", "jobs",
    "locations", "beer on tap", "merch", "gift cards", "shop", "cart", "login"
}


def is_noise_item(beer_name: str) -> bool:
    clean = beer_name.strip().lower()
    if len(clean) < 2 or len(clean) > 85:
        return True
    if clean in NAV_NOISE:
        return True
    if clean.startswith("let me tell you") or clean.endswith("..."):
        return True
    return False


def extract_abv(text: str | None) -> float | None:
    if not text:
        return None
    match = re.search(r"(\d{1,2}(?:\.\d{1,2})?)\s*%", text)
    if not match:
        return None
    val = float(match.group(1))
    return val if 0.0 < val <= 25.0 else None


def classify_beer(raw_style: str | None, notes: str | None = None, abv: float | None = None) -> Tuple[str, List[str]]:
    combined = f"{raw_style or ''} {notes or ''}".lower()
    tags: List[str] = []

    is_hazy = bool(re.search(r"\bhazy\b|\bneipa\b|\bnew england\b|\bjuicy\b|\bddh\b", combined))
    is_wc = bool(re.search(r"\bwest coast\b|\bwcipa\b|\bwc ipa\b|\bclear ipa\b|\bamerican ipa\b|\bdank\b|\bpine\b", combined))
    is_generic_ipa = bool(re.search(r"\bipa\b|\bpale ale\b|\bdipa\b|\btipa\b", combined))
    is_lager = bool(re.search(r"\bpils\b|\bpilsner\b|\bhelles\b|\bkolsch\b|\bkölsch\b|\blager\b|\brice lager\b|\bmexican lager\b|\bczech\b|\bvienna\b|\bblonde\b", combined))
    is_sour = bool(re.search(r"\bsour\b|\bgose\b|\bberliner\b|\blambic\b|\bwild\b|\bsaison\b|\bfarmhouse\b|\bfruited\b", combined))
    is_dark = bool(re.search(r"\bstout\b|\bporter\b|\bimperial stout\b|\bbarrel[\s-]?aged\b|\bba\b|\bschwarzbier\b|\bbrown ale\b|\bbarleywine\b|\bamber\b|\bred ale\b", combined))

    if is_hazy:
        tags.extend(["Hazy", "Hoppy"])
    elif is_wc or is_generic_ipa:
        tags.extend(["WCIPA", "Hoppy"])

    if is_lager:
        tags.extend(["Pilsner / Lager", "Light & Crispy"])

    if is_sour:
        tags.append("Sour / Wild")

    if is_dark:
        tags.append("Stout / Dark")
        is_heavy_dark = (abv is not None and abv >= 8.0) or bool(
            re.search(r"\bimperial\b|\bbarrel\b|\bba\b|\bbarleywine\b|\bpastry\b", combined)
        )
        tags.append("Dark & Heavy" if is_heavy_dark else "Dark & Malty")

    # Deduplicate preserving order
    unique_tags = list(dict.fromkeys(tags))
    primary = unique_tags[0] if unique_tags else "Other / Specialty"
    if not unique_tags:
        unique_tags = ["Other / Specialty"]

    return primary, unique_tags
