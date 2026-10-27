"""
Attribute extraction helpers.

Maps free-text product descriptions to the normalized label vocabulary
defined in the data spec / workbook. Used by all site scrapers.
"""

from __future__ import annotations

import json
import re
from typing import Optional

# ─── Negation helpers ────────────────────────────────────────────────────────

# Matches a negation that directly modifies the target phrase right after it
# (allows optional determiner/adjective like "without a", "no drawstring",
# but NEVER crosses punctuation, conjunctions, or unrelated nouns like "No pockets. Hooded").
_DIRECT_NEGATION_RE = re.compile(
    r"(?:^|[\s,.;:!?/()-])"
    r"(?:no|not|non|without|excluding|lacks?|never|free\s+of)"
    r"[\s-]+"
    r"(?:a\s+|an\s+|any\s+|the\s+)?"
    r"(?:drawstring\s+|lined\s+|adjustable\s+|visible\s+)?"
    r"$",
    re.IGNORECASE,
)


def has_negation_before(text: str, match_start: int, window: int = 35) -> bool:
    """
    Check if a matched feature at `match_start` is directly negated in the same
    clause/phrase (e.g. "without hood", "no hood", "without a drawstring hood").
    Does NOT bleed across punctuation or unrelated nouns (e.g. "No pockets. Hooded").
    """
    preceding = text[max(0, match_start - window):match_start]
    return bool(_DIRECT_NEGATION_RE.search(preceding))


# ─── Garment type mapping ────────────────────────────────────────────────────
# Checked strictly in precedence order with word boundaries.
# Underscores/slashes in category labels (e.g. "men_tshirts", "men_shirts")
# are normalized to spaces before matching so \b boundaries always work.

_TYPE_PATTERNS: list[tuple[str, str]] = [
    # sweatshirt / hoodie
    (r"\b(sweatshirts?|hoodies?|hooded\s+sweatshirts?|zip-?up\s+hoodies?)\b", "sweatshirt"),
    # sweatpants / joggers
    (r"\b(sweatpants?|joggers?|track\s*pants?|tracksuit\s+bottoms?)\b", "sweatpants"),
    # tshirt / tee / polo
    (r"\b(t-?shirts?|tshirts?|tees?|polo\s+shirts?|polos?|tank\s+tops?|vest\s+tops?)\b", "tshirt"),
    # sweater / knitwear
    (r"\b(sweaters?|jumpers?|pullovers?|cardigans?|knits?|knitwear)\b", "sweater"),
    # trousers / pants / jeans
    (r"\b(trousers?|pants?|jeans?|denims?|chinos?|cargo\s+pants?|cargo\s+trousers?|wide\s+leg|straight\s+leg)\b", "trousers"),
    # shirt / blouse (ONLY when not part of tshirt or sweatshirt)
    (r"\b(overshirts?|shirts?|blouses?|button-?ups?|button-?downs?)\b", "shirt"),
]


def normalize_garment_type(raw: str) -> str:
    """
    Map a product name and/or category label (including underscored labels like
    `men_shirts` or `men_tshirts`) to one of the six target garment types.
    """
    # Replace underscores and slashes with spaces so category names like
    # "men_shirts" or "men_tshirts" satisfy word boundary (\b) checks.
    text = re.sub(r"[_/]+", " ", raw.lower()).strip()
    for pattern, target in _TYPE_PATTERNS:
        if re.search(pattern, text):
            return target
    return "unknown"


# ─── Neckline ────────────────────────────────────────────────────────────────

_NECKLINE_PATTERNS: list[tuple[str, str]] = [
    (r"\b(round(?:,?\s+ribbed)?[\s-]+neck(?:line)?|crew\s*neck(?:line)?)\b", "round_crew"),
    (r"\b(v[\s-]+neck(?:line)?|vneck(?:line)?)\b", "v"),
    (r"\b(scoop(?:\s+neck(?:line)?)?|u[\s-]+neck(?:line)?|uneck(?:line)?)\b", "scoop_u"),
    (r"\b(square[\s-]+neck(?:line)?)\b", "square"),
    (r"\b(boat[\s-]+neck(?:line)?|bateau)\b", "boat"),
    (r"\b(high[\s-]+neck(?:line)?|mock[\s-]+neck(?:line)?|funnel[\s-]+neck(?:line)?|turtleneck|turtle\s+neck(?:line)?)\b", "high_neck"),
    (r"\b(halter(?:\s+neck(?:line)?)?|cowl(?:\s+neck(?:line)?)?|henley|sweetheart(?:\s+neck(?:line)?)?)\b", "other"),
]


def extract_neckline(text: str) -> str:
    """Extract neckline from description text."""
    lower = text.lower()
    for pattern, target in _NECKLINE_PATTERNS:
        for match in re.finditer(pattern, lower):
            if not has_negation_before(lower, match.start()):
                return target
    return "unknown"


# ─── Collar ──────────────────────────────────────────────────────────────────

_COLLAR_PATTERNS: list[tuple[str, str]] = [
    (r"\b(collarless|no\s+collar|without\s+a?\s*collar)\b", "collarless"),
    (r"\b(button-?down\s+collar|spread\s+collar|classic\s+collar|regular\s+collar|shirt\s+collar|turn-?down\s+collar|pointed\s+collar|resort\s+collar|camp\s+collar|open\s+collar)\b", "shirt_collar"),
    (r"\b(polo\s+collar|ribbed\s+collar)\b", "polo_collar"),
    (r"\b(stand-?up\s+collar|stand\s+collar|band\s+collar|mandarin(\s+collar)?|grandad\s+collar)\b", "stand_collar"),
    (r"\b(turtleneck|turtle\s+neck|roll\s*neck)\b", "turtleneck"),
    (r"\b(mock\s*neck)\b", "mock_neck"),
    (r"\b(shawl\s+collar)\b", "shawl_collar"),
    (r"\b(lapel|notch\s+lapel|revere\s+collar)\b", "other"),
]


def extract_collar(text: str) -> str:
    lower = text.lower()
    for pattern, target in _COLLAR_PATTERNS:
        for match in re.finditer(pattern, lower):
            if target == "collarless":
                return "collarless"
            if not has_negation_before(lower, match.start()):
                return target
    return "unknown"


# ─── Sleeve length ──────────────────────────────────────────────────────────

_SLEEVE_PATTERNS: list[tuple[str, str]] = [
    (r"\b(sleeveless|strapless|no\s+sleeves?|without\s+sleeves?)\b", "sleeveless"),
    (r"\b(short\s+sleeves?|short-sleeved?|cap\s+sleeves?)\b", "short"),
    (r"\b(elbow(\s+length)?\s+sleeves?)\b", "elbow"),
    (r"\b(3/4\s+sleeves?|three-?quarter(\s+length)?\s+sleeves?)\b", "three_quarter"),
    (r"\b(long\s+sleeves?|long-sleeved?|full\s+sleeves?)\b", "long"),
]


def extract_sleeve(text: str) -> str:
    lower = text.lower()
    for pattern, target in _SLEEVE_PATTERNS:
        for match in re.finditer(pattern, lower):
            if target == "sleeveless":
                return "sleeveless"
            if not has_negation_before(lower, match.start()):
                return target
    return "unknown"


# ─── Pattern ─────────────────────────────────────────────────────────────────

_PATTERN_PATTERNS: list[tuple[str, str]] = [
    (r"\b(stripes?|striped|pinstripe)\b", "striped"),
    # Only match 'check/checked' when it relates to pattern, not verbs ("check size guide", "check the")
    (r"\b(checkered|check\s+pattern|checked\s+pattern|plaid|gingham|tartan)\b|\bchecked\b(?!\s+(the|our|size|care|guide|out|details|fit))", "checked"),
    (r"\b(polka\s*dots?|polka\s+dot)\b", "polka_dot"),
    (r"\b(floral|paisley|animal\s+print|camouflage|camo|tie-?dye|all\s+over\s+print|printed\s+pattern|geometric\s+pattern)\b", "patterned_other"),
    (r"\b(solid\s+colou?r|solid|plain\s+colou?r|monochrome)\b", "solid"),
]


def extract_pattern(text: str) -> str:
    lower = text.lower()
    for pattern, target in _PATTERN_PATTERNS:
        for match in re.finditer(pattern, lower):
            if not has_negation_before(lower, match.start()):
                return target
    return "unknown"


# ─── Decoration ──────────────────────────────────────────────────────────────

_DECORATION_KEYWORDS = {
    "text": [r"\btext\s+print\b", r"\bslogan\b", r"\blettering\b", r"\bwording\b", r"\btypography\b"],
    "floral": [r"\bfloral\s+(embroidery|print|motif)\b", r"\bembroidered\s+flowers?\b"],
    "geometric": [r"\bgeometric\s+(print|pattern|motif)\b"],
    "graphic_other": [r"\bgraphic\s+(print|tee|sweatshirt|motif|artwork)\b", r"\bfront\s+print\b", r"\bback\s+print\b", r"\bmotif\b"],
    "logo": [r"\blogo\s+(print|embroidery|badge|patch)\b", r"\bbrand\s+logo\b", r"\bembroidered\s+logo\b"],
}


def extract_decorations(text: str) -> str:
    """Return a JSON list of decoration labels found in text."""
    lower = text.lower()
    found = []
    for label, patterns in _DECORATION_KEYWORDS.items():
        for pat in patterns:
            for match in re.finditer(pat, lower):
                if not has_negation_before(lower, match.start()):
                    found.append(label)
                    break
            if label in found:
                break
    if not found:
        return "unknown"
    return json.dumps(sorted(set(found)))


# ─── Hood ────────────────────────────────────────────────────────────────────

def extract_hood(text: str) -> str:
    """
    Extract hood presence/absence.
    Handles direct negations ("without hood", "hoodless", "no hood" -> absent)
    without letting unrelated negations ("No pockets. Hooded sweatshirt") interfere.
    """
    lower = text.lower()

    # 1. Explicit absence phrases
    if re.search(
        r"\b(without\s+(?:a\s+|an\s+|any\s+)?(?:drawstring\s+|lined\s+)?hood|no\s+(?:drawstring\s+)?hood|hoodless|non-?hooded)\b",
        lower,
    ):
        return "absent"

    # 2. Check all occurrences of hood/hoodie/hooded
    found_negative = False
    for match in re.finditer(r"\b(hood|hoodie|hooded)\b", lower):
        if has_negation_before(lower, match.start()):
            found_negative = True
        else:
            return "present"

    if found_negative:
        return "absent"

    return "unknown"


# ─── Fit ─────────────────────────────────────────────────────────────────────

# Pass 1: Explicit "<type> fit" phrases (highest priority so "Regular length. Oversized fit." -> "oversized")
_EXPLICIT_FIT_PATTERNS: list[tuple[str, str]] = [
    (r"\b(extra[\s-]+oversized[\s-]+fit|oversized?[\s-]+fit|boxy[\s-]+fit)\b", "oversized"),
    (r"\b(relaxed[\s-]+fit|loose[\s-]+fit|comfort[\s-]+fit)\b", "relaxed"),
    (r"\b(slim[\s-]+fit|skinny[\s-]+fit|tailored[\s-]+fit|fitted[\s-]+cut)\b", "slim"),
    (r"\b(regular[\s-]+fit|standard[\s-]+fit|classic[\s-]+fit)\b", "regular"),
]

# Non-fit nouns that often follow words like "regular" or "slim" (e.g. "regular length", "regular waist")
_NON_FIT_NOUN_SUFFIX = r"(?!\s+(?:length|waist|rise|collar|neck|neckline|sleeves?|hem|shoulders?|price|size|sizes|leg\s+length))"

# Pass 2: Standalone fit adjectives (only when not qualifying length/waist/collar/etc.)
_STANDALONE_FIT_PATTERNS: list[tuple[str, str]] = [
    (r"\b(extra\s+oversized?|oversized?|boxy)\b" + _NON_FIT_NOUN_SUFFIX, "oversized"),
    (r"\b(relaxed|loose)\b" + _NON_FIT_NOUN_SUFFIX, "relaxed"),
    (r"\b(slim|skinny|fitted|tailored)\b" + _NON_FIT_NOUN_SUFFIX, "slim"),
    (r"\b(regular)\b" + _NON_FIT_NOUN_SUFFIX, "regular"),
]


def extract_fit(text: str) -> str:
    """
    Extract garment fit.
    Prioritizes explicit `<type> fit` phrases over standalone adjectives, and ignores
    length/waist/collar modifiers like "Regular length" or "Regular waist".
    """
    lower = text.lower()

    # Pass 1: Explicit "... fit" phrases
    for pattern, target in _EXPLICIT_FIT_PATTERNS:
        for match in re.finditer(pattern, lower):
            if not has_negation_before(lower, match.start()):
                return target

    # Pass 2: Standalone fit adjectives (not followed by length/waist/collar/etc.)
    for pattern, target in _STANDALONE_FIT_PATTERNS:
        for match in re.finditer(pattern, lower):
            if not has_negation_before(lower, match.start()):
                return target

    return "unknown"


# ─── Fabric ──────────────────────────────────────────────────────────────────

_FABRIC_PATTERNS: list[tuple[str, str]] = [
    (r"\b(denim|jeans?)\b", "denim"),
    (r"\b(knitted|knit|rib-?knit|waffle-?knit|cable-?knit|fine-?knit|jacquard-?knit|pointelle-?knit)\b", "knitted"),
    (r"\b(ribbed|rib)\b", "ribbed"),
    (r"\b(fleece|fuzzy|sherpa|teddy|sweatshirt\s+fabric|sweat\s+fabric|french\s+terry|brushed\s+inside)\b", "fleece_fuzzy"),
    (r"\b(corduroy|cord)\b", "corduroy"),
    (r"\b(velvet|velour)\b", "velvet_like"),
    (r"\b(faux\s+leather|leather|coated)\b", "leather_like"),
    (r"\b(shiny|satin|silk)\b", "shiny_satin_like"),
    (r"\b(smooth|woven|poplin|twill|canvas|jersey|oxford|chambray|flannel|chino|seersucker|scuba\s+fabric|interlock|piqu[eé]|cotton\s+weave|airy\s+weave|crisp\s+weave)\b", "smooth"),
]


def extract_fabric(text: str) -> str:
    lower = text.lower()
    for pattern, target in _FABRIC_PATTERNS:
        for match in re.finditer(pattern, lower):
            if not has_negation_before(lower, match.start()):
                return target
    return "unknown"


# ─── Material composition ───────────────────────────────────────────────────

_FIBER_NAMES = (
    r"cotton|polyester|polyamide|nylon|elastane|spandex"
    r"|viscose|rayon|linen|wool|silk|acrylic|modal|lyocell|tencel|cashmere|alpaca|mohair"
    r"|recycled\s+\w+|organic\s+\w+"
)

_FIBER_PERCENT_FIRST = re.compile(
    rf"(\d{{1,3}})\s*%\s*({_FIBER_NAMES})",
    re.IGNORECASE,
)

_FIBER_NAME_FIRST = re.compile(
    rf"({_FIBER_NAMES})\s+(\d{{1,3}})\s*%",
    re.IGNORECASE,
)


def extract_composition(text: str) -> str:
    """
    Parse material composition from text like "95% Cotton, 5% Elastane"
    or "Cotton 100%, Polyester 35%".
    Returns a JSON list: [{"fiber": "cotton", "percent": 95}, ...]
    """
    composition = []
    seen = set()

    for percent_str, fiber in _FIBER_PERCENT_FIRST.findall(text):
        key = (fiber.lower().strip(), int(percent_str))
        if key not in seen:
            seen.add(key)
            composition.append({"fiber": key[0], "percent": key[1]})

    for fiber, percent_str in _FIBER_NAME_FIRST.findall(text):
        key = (fiber.lower().strip(), int(percent_str))
        if key not in seen:
            seen.add(key)
            composition.append({"fiber": key[0], "percent": key[1]})

    if not composition:
        return "unknown"
    return json.dumps(composition)


# ─── Colors ──────────────────────────────────────────────────────────────────

def normalize_colors(colors: list[str]) -> str:
    """Take a list of color name strings and return a JSON list."""
    if not colors:
        return "unknown"
    cleaned = [c.strip().lower() for c in colors if c and c.strip()]
    return json.dumps(cleaned) if cleaned else "unknown"
