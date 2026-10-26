"""
Scrapers subpackage for CS423 Clothing Attribute Recognition.

Provides scrapers for Zara, Bershka, and H&M along with attribute
normalization and label prefilling utilities.
"""

from .base_scraper import BaseScraper, ProductRecord, SCRAPE_COLUMNS
from .scraper_zara import ZaraScraper, InditexBaseScraper
from .scraper_bershka import BershkaScraper
from .scraper_hm import HMScraper
from .prefill_labels import prefill_labels_from_records, save_prefilled_labels

__all__ = [
    "BaseScraper",
    "ProductRecord",
    "SCRAPE_COLUMNS",
    "InditexBaseScraper",
    "ZaraScraper",
    "BershkaScraper",
    "HMScraper",
    "prefill_labels_from_records",
    "save_prefilled_labels",
]
