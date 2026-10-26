"""
Attribute extraction helpers.

Maps free-text product descriptions to the normalized label vocabulary
defined in the data spec / workbook.  Used by all site scrapers.
"""

from __future__ import annotations

import json
import re
from typing import Optional

# ─── Garment type mapping ────────────────────────────────────────────────────

_TYPE_MAP: dict[str, str] = {
    # tshirt
    "t-shirt": "tshirt", "tee": "tshirt", "polo": "tshirt",
    "polo shirt": "tshirt", "tank top": "tshirt", "vest top": "tshirt",
    # shirt
    "shirt": "shirt", "blouse": "shirt", "overshirt": "shirt",
    "button-up": "shirt", "button up": "shirt",
    # trousers
    "trouser": "trousers", "trousers": "trousers", "pant": "trousers",
    "pants": "trousers", "jean": "trousers", "jeans": "trousers",
    "chino": "trousers", "chinos": "trousers", "cargo": "trousers",
    "cargo pants": "trousers", "cargo trousers": "trousers",
    "wide leg": "trousers", "straight leg": "trousers",
    # sweatpants
    "sweatpants": "sweatpants", "sweatpant": "sweatpants",
    "jogger": "sweatpants", "joggers": "sweatpants",
    "track pants": "sweatpants", "tracksuit bottoms": "sweatpants",
    # sweater
    "sweater": "sweater", "jumper": "sweater", "pullover": "sweater",
    "cardigan": "sweater", "knit": "sweater", "knitwear": "sweater",
    # sweatshirt
    "sweatshirt": "sweatshirt", "hoodie": "sweatshirt",
    "hooded sweatshirt": "sweatshirt", "zip-up": "sweatshirt",
    "zip up hoodie": "sweatshirt",
}


def normalize_garment_type(raw: str) -> str:
    """Map a product name / category to one of the six target types."""
    text = raw.lower().strip()
    # Try longest match first
    for key in sorted(_TYPE_MAP, key=len, reverse=True):
        if key in text:
            return _TYPE_MAP[key]
    return "unknown"


# ─── Neckline ────────────────────────────────────────────────────────────────

_NECKLINE_MAP = {
    "round neck": "round_crew", "crew neck": "round_crew",
    "crewneck": "round_crew", "round": "round_crew",
    "v-neck": "v", "v neck": "v", "vneck": "v",
    "scoop": "scoop_u", "u-neck": "scoop_u", "scoop neck": "scoop_u",
    "square neck": "square", "square": "square",
    "boat neck": "boat", "bateau": "boat",
    "high neck": "high_neck", "high-neck": "high_neck",
    "mock neck": "high_neck", "funnel neck": "high_neck",
    "turtleneck": "high_neck", "turtle neck": "high_neck",
    "halter": "other", "halter neck": "other",
    "cowl": "other", "cowl neck": "other",
    "henley": "other",
}


def extract_neckline(text: str) -> str:
    """Extract neckline from description text."""
    lower = text.lower()
    for key in sorted(_NECKLINE_MAP, key=len, reverse=True):
        if key in lower:
            return _NECKLINE_MAP[key]
    return "unknown"


# ─── Collar ──────────────────────────────────────────────────────────────────

_COLLAR_MAP = {
    "collarless": "collarless", "no collar": "collarless",
    "shirt collar": "shirt_collar", "spread collar": "shirt_collar",
    "classic collar": "shirt_collar", "regular collar": "shirt_collar",
    "button-down collar": "shirt_collar", "button down collar": "shirt_collar",
    "polo collar": "polo_collar",
    "stand collar": "stand_collar", "stand-up collar": "stand_collar",
    "band collar": "stand_collar", "mandarin collar": "stand_collar",
    "mandarin": "stand_collar",
    "turtleneck": "turtleneck", "turtle neck": "turtleneck",
    "roll neck": "turtleneck", "rollneck": "turtleneck",
    "mock neck": "mock_neck", "mock-neck": "mock_neck",
    "shawl collar": "shawl_collar",
    "lapel": "other", "notch lapel": "other",
}


def extract_collar(text: str) -> str:
    lower = text.lower()
    for key in sorted(_COLLAR_MAP, key=len, reverse=True):
        if key in lower:
            return _COLLAR_MAP[key]
    return "unknown"


# ─── Sleeve length ──────────────────────────────────────────────────────────

_SLEEVE_MAP = {
    "sleeveless": "sleeveless", "strapless": "sleeveless",
    "no sleeve": "sleeveless",
    "short sleeve": "short", "short-sleeve": "short",
    "cap sleeve": "short",
    "elbow sleeve": "elbow", "elbow-length": "elbow",
    "3/4 sleeve": "three_quarter", "three-quarter": "three_quarter",
    "three quarter": "three_quarter", "3/4": "three_quarter",
    "long sleeve": "long", "long-sleeve": "long",
    "full sleeve": "long",
}


def extract_sleeve(text: str) -> str:
    lower = text.lower()
    for key in sorted(_SLEEVE_MAP, key=len, reverse=True):
        if key in lower:
            return _SLEEVE_MAP[key]
    return "unknown"


# ─── Pattern ─────────────────────────────────────────────────────────────────

_PATTERN_MAP = {
    "solid": "solid", "plain": "solid",
    "striped": "striped", "stripe": "striped", "stripes": "striped",
    "checked": "checked", "check": "checked", "plaid": "checked",
    "gingham": "checked", "tartan": "checked",
    "polka dot": "polka_dot", "polka": "polka_dot", "dot": "polka_dot",
    "floral": "patterned_other", "paisley": "patterned_other",
    "animal print": "patterned_other", "camo": "patterned_other",
    "camouflage": "patterned_other", "tie-dye": "patterned_other",
    "geometric": "patterned_other", "abstract": "patterned_other",
    "all over print": "patterned_other",
}


def extract_pattern(text: str) -> str:
    lower = text.lower()
    for key in sorted(_PATTERN_MAP, key=len, reverse=True):
        if key in lower:
            return _PATTERN_MAP[key]
    return "unknown"


# ─── Decoration ──────────────────────────────────────────────────────────────

_DECORATION_KEYWORDS = {
    "text": ["text", "slogan", "lettering", "wording", "typography"],
    "floral": ["floral", "flower"],
    "geometric": ["geometric"],
    "graphic_other": ["graphic", "print", "motif", "artwork"],
    "logo": ["logo", "brand", "emblem", "badge"],
    "none": [],
}


def extract_decorations(text: str) -> str:
    """Return a JSON list of decoration labels found in text."""
    lower = text.lower()
    found = []
    for label, keywords in _DECORATION_KEYWORDS.items():
        if label == "none":
            continue
        for kw in keywords:
            if kw in lower:
                found.append(label)
                break
    if not found:
        return "unknown"
    return json.dumps(sorted(set(found)))


# ─── Hood ────────────────────────────────────────────────────────────────────

def extract_hood(text: str) -> str:
    lower = text.lower()
    if any(kw in lower for kw in ("hood", "hoodie", "hooded")):
        return "present"
    return "unknown"


# ─── Fit ─────────────────────────────────────────────────────────────────────

_FIT_MAP = {
    "slim fit": "slim", "slim": "slim", "skinny": "slim",
    "fitted": "slim", "tailored": "slim",
    "regular fit": "regular", "regular": "regular",
    "standard": "regular", "classic fit": "regular",
    "relaxed fit": "relaxed", "relaxed": "relaxed",
    "loose": "relaxed", "loose fit": "relaxed",
    "comfort fit": "relaxed",
    "oversized": "oversized", "oversize": "oversized",
    "boxy": "oversized", "extra oversized": "oversized",
}


def extract_fit(text: str) -> str:
    lower = text.lower()
    for key in sorted(_FIT_MAP, key=len, reverse=True):
        if key in lower:
            return _FIT_MAP[key]
    return "unknown"


# ─── Fabric ──────────────────────────────────────────────────────────────────

_FABRIC_MAP = {
    "denim": "denim",
    "knit": "knitted", "knitted": "knitted", "rib-knit": "knitted",
    "rib knit": "knitted",
    "ribbed": "ribbed", "rib": "ribbed",
    "fleece": "fleece_fuzzy", "fuzzy": "fleece_fuzzy",
    "sherpa": "fleece_fuzzy", "teddy": "fleece_fuzzy",
    "corduroy": "corduroy", "cord": "corduroy",
    "velvet": "velvet_like", "velour": "velvet_like",
    "leather": "leather_like", "faux leather": "leather_like",
    "satin": "shiny_satin_like", "silk": "shiny_satin_like",
    "shiny": "shiny_satin_like",
    "smooth": "smooth", "woven": "smooth", "poplin": "smooth",
    "twill": "smooth", "canvas": "smooth",
}


def extract_fabric(text: str) -> str:
    lower = text.lower()
    for key in sorted(_FABRIC_MAP, key=len, reverse=True):
        if key in lower:
            return _FABRIC_MAP[key]
    return "unknown"


# ─── Material composition ───────────────────────────────────────────────────

_FIBER_PATTERN = re.compile(
    r"(\d{1,3})\s*%?\s*(cotton|polyester|polyamide|nylon|elastane|spandex"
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
