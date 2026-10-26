"""
Bershka scraper — shares Inditex infrastructure with Zara.

Reuses InditexBaseScraper from scraper_zara.py.
Only the BASE_URL, SOURCE_NAME, and CATEGORY_MAP differ.
"""

from __future__ import annotations

import logging

from .scraper_zara import InditexBaseScraper

logger = logging.getLogger(__name__)


class BershkaScraper(InditexBaseScraper):
    """
    Scraper for bershka.com.

    Uses the same itxrest/2 API as Zara, with Bershka-specific
    category IDs and CDN domain.
    """

    SOURCE_NAME = "bershka"
    BASE_URL = "https://www.bershka.com"

    # Bershka category IDs (Turkish market)
    # Discoverable via: GET /itxrest/2/catalog/store/{storeId}/category
    CATEGORY_MAP = {
        "tshirt": [
            {"id": "1010574752", "label": "men_tshirts"},
            {"id": "1010530752", "label": "women_tshirts"},
        ],
        "shirt": [
            {"id": "1010574760", "label": "men_shirts"},
            {"id": "1010530756", "label": "women_shirts"},
        ],
        "trousers": [
            {"id": "1010574764", "label": "men_trousers"},
            {"id": "1010530762", "label": "women_trousers"},
        ],
        "sweatpants": [
            {"id": "1010574768", "label": "men_joggers"},
            {"id": "1010530766", "label": "women_joggers"},
        ],
        "sweater": [
            {"id": "1010574758", "label": "men_sweaters"},
            {"id": "1010530758", "label": "women_sweaters"},
        ],
        "sweatshirt": [
            {"id": "1010574756", "label": "men_sweatshirts"},
            {"id": "1010530754", "label": "women_sweatshirts"},
        ],
    }

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.session.headers.update({
            "Referer": "https://www.bershka.com/",
            "Origin": "https://www.bershka.com",
        })
