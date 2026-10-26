"""
Base scraper with shared logic for TLS-impersonated requests, retries,
rate limiting, image downloading, and CSV output.

All site-specific scrapers inherit from BaseScraper and implement:
    - get_category_urls()   → list of (category_name, url) to crawl
    - parse_product_list()  → product URLs / IDs from a category page
    - parse_product()       → ProductRecord from a product page / API response
"""

from __future__ import annotations

import csv
import logging
import os
import random
import time
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

from curl_cffi import requests as cffi_requests
from dotenv import load_dotenv
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)
from tqdm import tqdm

load_dotenv()

logger = logging.getLogger(__name__)

# Default limit of products to scrape per retailer
DEFAULT_MAX_PRODUCTS = 500

# ─── Data classes ────────────────────────────────────────────────────────────

@dataclass
class ProductRecord:
    """One row of the scrape table (one photo)."""
    photo_id: str
    product_id: str
    source: str
    product_url: str
    image_url: str
    image_path: str = "unknown"
    scraped_type: str = "unknown"
    scraped_colors: str = "unknown"          # JSON list of color names
    scraped_neckline: str = "unknown"
    scraped_collar: str = "unknown"
    scraped_sleeve: str = "unknown"
    scraped_pattern: str = "unknown"
    scraped_decoration: str = "unknown"      # JSON list
    scraped_hood: str = "unknown"
    scraped_fit: str = "unknown"
    scraped_fabric: str = "unknown"
    material_composition: str = "unknown"    # JSON fiber/percent list


SCRAPE_COLUMNS = [
    "photo_id", "product_id", "source", "product_url", "image_url",
    "image_path", "scraped_type", "scraped_colors", "scraped_neckline",
    "scraped_collar", "scraped_sleeve", "scraped_pattern",
    "scraped_decoration", "scraped_hood", "scraped_fit", "scraped_fabric",
    "material_composition",
]

# ─── Base scraper ────────────────────────────────────────────────────────────

class BaseScraper(ABC):
    """
    Shared infrastructure for every retailer scraper.

    Uses curl_cffi to impersonate a real Chrome TLS fingerprint,
    which is required to get past Akamai / enterprise WAFs.
    """

    SOURCE_NAME: str = "unknown"  # override in subclass

    # Target garment categories from the data spec
    TARGET_TYPES = {"tshirt", "shirt", "trousers", "sweatpants", "sweater", "sweatshirt"}

    def __init__(self, *, proxy_url: str | None = None):
        self.proxy_url = proxy_url or os.getenv("PROXY_URL") or None
        self.min_delay = float(os.getenv("MIN_DELAY", "2.0"))
        self.max_delay = float(os.getenv("MAX_DELAY", "5.0"))
        self.max_downloads = int(os.getenv("MAX_CONCURRENT_DOWNLOADS", "3"))
        self.image_dir = Path(os.getenv("IMAGE_DIR", "data/raw/images"))
        self.output_dir = Path(os.getenv("OUTPUT_DIR", "data/raw"))
        self.language = os.getenv("LANGUAGE", "en")

        # Create a session that impersonates Chrome's TLS fingerprint
        self.session = cffi_requests.Session(
            impersonate="chrome",
            proxies={"https": self.proxy_url, "http": self.proxy_url}
            if self.proxy_url
            else None,
        )
        self.session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Sec-Ch-Ua": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        })

        self._records: list[ProductRecord] = []

    # ── Abstract interface ───────────────────────────────────────────────

    @abstractmethod
    def get_category_urls(self) -> list[tuple[str, str]]:
        """Return [(category_name, url), ...] for the target garment types."""
        ...

    @abstractmethod
    def parse_product_list(
        self, category: str, url: str, limit_per_category: int | None = None
    ) -> list[dict[str, Any]]:
        """
        Given a category page URL, return a list of product stubs:
            [{"product_id": ..., "product_url": ..., ...}, ...]
        """
        ...

    @abstractmethod
    def parse_product(self, product_stub: dict[str, Any]) -> list[ProductRecord]:
        """
        Given a product stub, fetch full details and return one
        ProductRecord per image.
        """
        ...

    # ── HTTP helpers ─────────────────────────────────────────────────────

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type((cffi_requests.errors.RequestsError, ConnectionError)),
        reraise=True,
    )
    def fetch(self, url: str, **kwargs) -> cffi_requests.Response:
        """GET with retry, rate-limiting, and TLS impersonation."""
        self._rate_limit()
        resp = self.session.get(url, timeout=30, **kwargs)
        if resp.status_code == 403:
            logger.warning("403 Forbidden — possible bot protection trigger: %s", url)
            raise ConnectionError(f"403 from {url}")
        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", 60))
            logger.warning("Rate-limited (429). Sleeping %ds …", wait)
            time.sleep(wait)
            raise ConnectionError(f"429 from {url}")
        resp.raise_for_status()
        return resp

    def fetch_json(self, url: str, **kwargs) -> Any:
        """GET and parse JSON."""
        resp = self.fetch(url, **kwargs)
        return resp.json()

    def _rate_limit(self):
        delay = random.uniform(self.min_delay, self.max_delay)
        time.sleep(delay)

    # ── Image downloading ────────────────────────────────────────────────

    def download_image(self, image_url: str, photo_id: str) -> str:
        """
        Download an image and return the relative file path.
        Organizes images into subdirectories by source.
        """
        if not image_url or image_url == "unknown":
            return "unknown"

        # Determine extension cleanly from parsed URL path
        parsed = urlparse(image_url)
        path_lower = parsed.path.lower()
        ext = ".jpg"
        for candidate in (".jpg", ".jpeg", ".png", ".webp", ".avif"):
            if path_lower.endswith(candidate):
                ext = candidate
                break

        subdir = self.image_dir / self.SOURCE_NAME
        subdir.mkdir(parents=True, exist_ok=True)
        filename = f"{photo_id}{ext}"
        filepath = subdir / filename

        if filepath.exists() and filepath.stat().st_size > 0:
            logger.debug("Image already exists: %s", filepath)
            return str(filepath)

        try:
            resp = self.fetch(image_url)
            filepath.write_bytes(resp.content)
            logger.debug("Saved %s (%d bytes)", filepath, len(resp.content))
            return str(filepath)
        except Exception as e:
            logger.error("Failed to download image %s: %s", image_url, e)
            return "unknown"

    # ── ID generation ────────────────────────────────────────────────────

    @staticmethod
    def make_photo_id(source: str, product_id: str, image_index: int) -> str:
        """Generate a deterministic photo_id."""
        return f"{source}_{product_id}_img{image_index:02d}"

    @staticmethod
    def make_product_id(source: str, raw_id: str) -> str:
        """Namespace a retailer-specific ID to avoid collisions."""
        return f"{source}_{raw_id}"

    # ── CSV output ───────────────────────────────────────────────────────

    def save_csv(self, filename: str | None = None) -> Optional[Path]:
        """Write all collected records to a CSV file."""
        if not self._records:
            logger.warning("No records to save.")
            return None

        self.output_dir.mkdir(parents=True, exist_ok=True)
        fname = filename or f"scrape_{self.SOURCE_NAME}.csv"
        outpath = self.output_dir / fname

        with open(outpath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=SCRAPE_COLUMNS)
            writer.writeheader()
            for rec in self._records:
                writer.writerow(asdict(rec))

        logger.info("Saved %d records → %s", len(self._records), outpath)
        return outpath

    # ── Main run loop ────────────────────────────────────────────────────

    def run(
        self,
        *,
        download_images: bool = True,
        max_products: int | None = DEFAULT_MAX_PRODUCTS,
    ) -> list[ProductRecord]:
        """
        Full pipeline:
        1. List categories
        2. Distribute max_products quota evenly across categories
        3. Parse each product and download images
        4. Save to CSV
        """
        logger.info(
            "Starting %s scraper (max_products limit: %s) …",
            self.SOURCE_NAME,
            max_products,
        )

        categories = self.get_category_urls()
        logger.info("Found %d category endpoints to scrape", len(categories))
        if not categories:
            logger.warning("No categories found.")
            return []

        # Determine balanced quota per category so all 6 clothing types are represented
        per_cat_limit = None
        if max_products is not None and max_products > 0:
            per_cat_limit = max(10, int(max_products * 1.5 // len(categories)) + 1)

        all_stubs: list[dict[str, Any]] = []
        seen_ids: set[str] = set()

        for cat_name, cat_url in categories:
            logger.info("  Category: %s → %s", cat_name, cat_url)
            try:
                stubs = self.parse_product_list(
                    cat_name, cat_url, limit_per_category=per_cat_limit
                )
                added = 0
                for stub in stubs:
                    pid = stub.get("product_id", "")
                    if pid and pid not in seen_ids:
                        seen_ids.add(pid)
                        all_stubs.append(stub)
                        added += 1
                logger.info("    Collected %d new products from %s", added, cat_name)
            except Exception as e:
                logger.error("  Failed to list products for %s: %s", cat_name, e)

        logger.info("Total unique product stubs found: %d", len(all_stubs))

        # Enforce exact overall limit (500 by default)
        if max_products is not None and len(all_stubs) > max_products:
            logger.info(
                "Limiting total product stubs from %d to %d",
                len(all_stubs),
                max_products,
            )
            all_stubs = all_stubs[:max_products]

        # 3. Parse each product and collect records
        for stub in tqdm(all_stubs, desc=f"Scraping {self.SOURCE_NAME}"):
            try:
                records = self.parse_product(stub)
                if download_images:
                    for rec in records:
                        rec.image_path = self.download_image(rec.image_url, rec.photo_id)
                self._records.extend(records)
            except Exception as e:
                logger.error("  Failed product %s: %s", stub.get("product_id", "?"), e)

        # 4. Save
        outpath = self.save_csv()
        logger.info(
            "Finished %s: %d products → %d photo records. CSV: %s",
            self.SOURCE_NAME,
            len(all_stubs),
            len(self._records),
            outpath,
        )
        return self._records
