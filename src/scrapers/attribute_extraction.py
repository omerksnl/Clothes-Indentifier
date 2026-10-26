"""
Attribute extraction helpers.

Maps free-text product descriptions to the normalized label vocabulary
defined in the data spec / workbook. Used by all site scrapers.
"""

from __future__ import annotations

import json
import re
from typing import Optional

# ─── Garment type mapping ────────────────────────────────────────────────────
# Order is critical: more specific patterns come first (e.g. sweatshirt, t-shirt
# before shirt, sweatpants before pants/trousers).

_TYPE_PATTERNS: list[tuple[str, str]] = [
    # sweatshirt / hoodie
    (r"\b(sweatshirts?|hoodies?|hooded\s+sweatshirts?|zip-?up\s+hoodies?)\b", "sweatshirt"),
    # sweatpants / joggers
    (r"\b(sweatpants?|joggers?|track\s*pants?|tracksuit\s+bottoms?)\b", "sweatpants"),
    # tshirt
    (r"\b(t-?shirts?|tees?|polo\s+shirts?|polos?|tank\s+tops?|vest\s+tops?)\b", "tshirt"),
    # sweater / knitwear
    (r"\b(sweaters?|jumpers?|pullovers?|cardigans?|knits?|knitwear)\b", "sweater"),
    # trousers / pants / jeans
    (r"\b(trousers?|pants?|jeans?|denims?|chinos?|cargo\s+pants?|cargo\s+trousers?|wide\s+leg|straight\s+leg)\b", "trousers"),
    # shirt / blouse / overshirt (checked AFTER t-shirt and sweatshirt)
    (r"\b(overshirts?|shirts?|blouses?|button-?ups?|button-?downs?)\b", "shirt"),
]


def normalize_garment_type(raw: str) -> str:
    """Map a product name / category to one of the six target types."""
    text = raw.lower().strip()
    for pattern, target in _TYPE_PATTERNS:
        if re.search(pattern, text):
            return target
    return "unknown"


# ─── Neckline ────────────────────────────────────────────────────────────────

_NECKLINE_PATTERNS: list[tuple[str, str]] = [
    (r"\b(round\s+neck|crew\s*neck|round)\b", "round_crew"),
    (r"\b(v-?neck)\b", "v"),
    (r"\b(scoop(\s+neck)?|u-?neck)\b", "scoop_u"),
    (r"\b(square\s+neck|square)\b", "square"),
    (r"\b(boat\s+neck|bateau)\b", "boat"),
    (r"\b(high\s+neck|mock\s+neck|funnel\s+neck|turtleneck|turtle\s+neck)\b", "high_neck"),
    (r"\b(halter(\s+neck)?|cowl(\s+neck)?|henley)\b", "other"),
]


def extract_neckline(text: str) -> str:
    """Extract neckline from description text."""
    lower = text.lower()
    for pattern, target in _NECKLINE_PATTERNS:
        if re.search(pattern, lower):
            return target
    return "unknown"


# ─── Collar ──────────────────────────────────────────────────────────────────

_COLLAR_PATTERNS: list[tuple[str, str]] = [
    (r"\b(collarless|no\s+collar)\b", "collarless"),
    (r"\b(button-?down\s+collar|spread\s+collar|classic\s+collar|regular\s+collar|shirt\s+collar)\b", "shirt_collar"),
    (r"\b(polo\s+collar)\b", "polo_collar"),
    (r"\b(stand-?up\s+collar|stand\s+collar|band\s+collar|mandarin(\s+collar)?)\b", "stand_collar"),
    (r"\b(turtleneck|turtle\s+neck|roll\s*neck)\b", "turtleneck"),
    (r"\b(mock\s*neck)\b", "mock_neck"),
    (r"\b(shawl\s+collar)\b", "shawl_collar"),
    (r"\b(lapel|notch\s+lapel)\b", "other"),
]


def extract_collar(text: str) -> str:
    lower = text.lower()
    for pattern, target in _COLLAR_PATTERNS:
        if re.search(pattern, lower):
            return target
    return "unknown"


# ─── Sleeve length ──────────────────────────────────────────────────────────

_SLEEVE_PATTERNS: list[tuple[str, str]] = [
    (r"\b(sleeveless|strapless|no\s+sleeve)\b", "sleeveless"),
    (r"\b(short\s+sleeves?|short-sleeved?|cap\s+sleeves?)\b", "short"),
    (r"\b(elbow(\s+length)?\s+sleeves?)\b", "elbow"),
    (r"\b(3/4\s+sleeves?|three-?quarter(\s+length)?\s+sleeves?)\b", "three_quarter"),
    (r"\b(long\s+sleeves?|long-sleeved?|full\s+sleeves?)\b", "long"),
]


def extract_sleeve(text: str) -> str:
    lower = text.lower()
    for pattern, target in _SLEEVE_PATTERNS:
        if re.search(pattern, lower):
            return target
    return "unknown"


# ─── Pattern ─────────────────────────────────────────────────────────────────

_PATTERN_PATTERNS: list[tuple[str, str]] = [
    (r"\b(solid|plain|monochrome)\b", "solid"),
    (r"\b(stripes?|striped|pinstripe)\b", "striped"),
    (r"\b(checked|checks?|plaid|gingham|tartan)\b", "checked"),
    (r"\b(polka\s*dots?|dots?)\b", "polka_dot"),
    (r"\b(floral|paisley|animal\s+print|camouflage|camo|tie-?dye|geometric|abstract|all\s+over\s+print|print(ed)?)\b", "patterned_other"),
]


def extract_pattern(text: str) -> str:
    lower = text.lower()
    for pattern, target in _PATTERN_PATTERNS:
        if re.search(pattern, lower):
            return target
    return "unknown"


# ─── Decoration ──────────────────────────────────────────────────────────────

_DECORATION_KEYWORDS = {
    "text": [r"\btext\b", r"\bslogan\b", r"\blettering\b", r"\bwording\b", r"\btypography\b"],
    "floral": [r"\bfloral\b", r"\bflowers?\b"],
    "geometric": [r"\bgeometric\b"],
    "graphic_other": [r"\bgraphic(s)?\b", r"\bmotif\b", r"\bartwork\b", r"\billustration\b"],
    "logo": [r"\blogo\b", r"\bbrand(ing)?\b", r"\bemblem\b", r"\bbadge\b"],
}


def extract_decorations(text: str) -> str:
    """Return a JSON list of decoration labels found in text."""
    lower = text.lower()
    found = []
    for label, patterns in _DECORATION_KEYWORDS.items():
        for pat in patterns:
            if re.search(pat, lower):
                found.append(label)
                break
    if not found:
        return "unknown"
    return json.dumps(sorted(set(found)))


# ─── Hood ────────────────────────────────────────────────────────────────────

def extract_hood(text: str) -> str:
    lower = text.lower()
    if re.search(r"\b(hood|hoodie|hooded)\b", lower):
        return "present"
    return "unknown"


# ─── Fit ─────────────────────────────────────────────────────────────────────

_FIT_PATTERNS: list[tuple[str, str]] = [
    (r"\b(slim\s+fit|slim|skinny|fitted|tailored)\b", "slim"),
    (r"\b(regular\s+fit|regular|standard(\s+fit)?|classic\s+fit)\b", "regular"),
    (r"\b(relaxed\s+fit|relaxed|loose(\s+fit)?|comfort\s+fit)\b", "relaxed"),
    (r"\b(oversized?|boxy|extra\s+oversized?)\b", "oversized"),
]


def extract_fit(text: str) -> str:
    lower = text.lower()
    for pattern, target in _FIT_PATTERNS:
        if re.search(pattern, lower):
            return target
    return "unknown"


# ─── Fabric ──────────────────────────────────────────────────────────────────

_FABRIC_PATTERNS: list[tuple[str, str]] = [
    (r"\b(denim|jeans?)\b", "denim"),
    (r"\b(knitted|knit|rib-?knit)\b", "knitted"),
    (r"\b(ribbed|rib)\b", "ribbed"),
    (r"\b(fleece|fuzzy|sherpa|teddy)\b", "fleece_fuzzy"),
    (r"\b(corduroy|cord)\b", "corduroy"),
    (r"\b(velvet|velour)\b", "velvet_like"),
    (r"\b(faux\s+leather|leather)\b", "leather_like"),
    (r"\b(shiny|satin|silk)\b", "shiny_satin_like"),
    (r"\b(smooth|woven|poplin|twill|canvas|jersey)\b", "smooth"),
]


def extract_fabric(text: str) -> str:
    lower = text.lower()
    for pattern, target in _FABRIC_PATTERNS:
        if re.search(pattern, lower):
            return target
    return "unknown"


# ─── Material composition ───────────────────────────────────────────────────

_FIBER_PATTERN = re.compile(
    r"(\d{1,3})\s*%\s*(cotton|polyester|polyamide|nylon|elastane|spandex"
    r"|viscose|rayon|linen|wool|silk|acrylic|modal|lyocell|tencel"
    r"|recycled\s+\w+|organic\s+\w+)",
    re.IGNORECASE,
)


def extract_composition(text: str) -> str:
    """
    Parse material composition from text like "95% Cotton, 5% Elastane".
    Returns a JSON list: [{"fiber": "cotton", "percent": 95}, ...]
    """
    matches = _FIBER_PATTERN.findall(text)
    if not matches:
        return "unknown"
    composition = []
    for percent_str, fiber in matches:
        composition.append({
            "fiber": fiber.lower().strip(),
            "percent": int(percent_str),
        })
    return json.dumps(composition)


# ─── Colors ──────────────────────────────────────────────────────────────────

def normalize_colors(colors: list[str]) -> str:
    """Take a list of color name strings and return a JSON list."""
    if not colors:
        return "unknown"
    cleaned = [c.strip().lower() for c in colors if c.strip()]
    return json.dumps(cleaned) if cleaned else "unknown"
