import re

STYLE_RULES = [
    ("Stout / Dark", [
        r"\bstout\b", r"\bporter\b", r"\bimperial stout\b",
        r"\bbarrel[\s-]?aged\b", r"\bba\b", r"\bschwarzbier\b", r"\bbrown ale\b"
    ]),
    ("Pilsner / Lager", [
        r"\bpils\b", r"\bpilsner\b", r"\bhelles\b", r"\bkolsch\b", r"\bkölsch\b",
        r"\blager\b", r"\brice lager\b", r"\bmexican lager\b", r"\bczech\b", r"\bvienna\b"
    ]),
    ("Sour / Wild", [
        r"\bsour\b", r"\bgose\b", r"\bberliner\b", r"\blambic\b",
        r"\bwild\b", r"\bsaison\b", r"\bfarmhouse\b", r"\bfruited\b"
    ]),
    ("Hazy", [
        r"\bhazy\b", r"\bneipa\b", r"\bnew england\b", r"\bjuicy\b",
        r"\bddh\b", r"\bdouble dry[\s-]?hopped\b"
    ]),
    ("WCIPA", [
        r"\bwest coast\b", r"\bwcipa\b", r"\bwc ipa\b", r"\bdank\b",
        r"\bpine\b", r"\bclear ipa\b", r"\bamerican ipa\b", r"\bipa\b", r"\bpale ale\b"
    ]),
]


def normalize_style(raw_style: str | None, notes: str | None = None) -> str:
    combined = f"{raw_style or ''} {notes or ''}".lower()
    has_hazy_signal = bool(re.search(r"\bhazy\b|\bneipa\b|\bnew england\b|\bjuicy\b", combined))

    for category, patterns in STYLE_RULES:
        if category == "WCIPA" and has_hazy_signal:
            continue
        if any(re.search(pat, combined) for pat in patterns):
            return category

    return "Other / Specialty"
