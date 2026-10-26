"""
Base scraper with shared logic for TLS-impersonated requests, retries,
rate limiting, image downloading with image validation, and CSV output (append/merge).

All site-specific scrapers inherit from BaseScraper and implement:
    - get_category_urls()   → list of (category_name, url) to crawl
    - parse_product_list()  → product URLs / IDs from a category page
    - parse_product()       → ProductRecord from a product page / API response
"""

from __future__ import annotations

import csv
import hashlib
import io
import logging
import math
import os
import random
import re
import time
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qsl, urlencode, urlparse

from curl_cffi import requests as cffi_requests
from dotenv import load_dotenv
from PIL import Image, UnidentifiedImageError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)
from tqdm import tqdm

# Project root is two levels up from src/scrapers/base_scraper.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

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

# Query parameters that only control dynamic resizing/caching, NOT image identity
_TRANSIENT_QUERY_PARAMS = {"ts", "w", "width", "imwidth", "f", "format", "quality"}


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

        raw_img_dir = Path(os.getenv("IMAGE_DIR", "data/raw/images"))
        self.image_dir = raw_img_dir if raw_img_dir.is_absolute() else (PROJECT_ROOT / raw_img_dir)

        raw_out_dir = Path(os.getenv("OUTPUT_DIR", "data/raw"))
        self.output_dir = raw_out_dir if raw_out_dir.is_absolute() else (PROJECT_ROOT / raw_out_dir)

        self.language = os.getenv("LANGUAGE", "en")

        # Create a session that impersonates Chrome's TLS fingerprint
        self.session = self._create_session()

        self._records: list[ProductRecord] = []

    def _create_session(self) -> cffi_requests.Session:
        """Create a fresh Chrome-impersonating HTTP session."""
        session = cffi_requests.Session(
            impersonate="chrome",
            proxies={"https": self.proxy_url, "http": self.proxy_url}
            if self.proxy_url
            else None,
        )
        session.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        })
        return session

    def _reset_session(self) -> None:
        """Rotate TLS session and cookies to recover from anti-bot rate limits."""
        try:
            self.session.close()
        except Exception:
            pass
        self.session = self._create_session()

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
            logger.warning("403 Forbidden — rotating session and retrying: %s", url)
            self._reset_session()
            raise ConnectionError(f"403 from {url}")
        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", 60))
            logger.warning("Rate-limited (429). Sleeping %ds …", wait)
            self._reset_session()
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

    # ── Image downloading with strict verification ───────────────────────

    def download_image(self, image_url: str, photo_id: str) -> str:
        """
        Download an image and return the relative file path (from project root).
        Verifies that the downloaded content is an actual, uncorrupted image.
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

        # If already exists, verify its integrity
        if filepath.exists() and filepath.stat().st_size > 0:
            if self._verify_image_file(filepath):
                logger.debug("Valid image already exists: %s", filepath)
                return self._format_output_path(filepath)
            else:
                logger.warning("Existing image file is corrupted or invalid, re-downloading: %s", filepath)
                filepath.unlink(missing_ok=True)

        try:
            resp = self.fetch(image_url)
            content = resp.content

            # Verify that the downloaded payload is indeed a valid image
            try:
                with Image.open(io.BytesIO(content)) as img:
                    img.verify()
            except (UnidentifiedImageError, OSError, ValueError) as err:
                logger.error(
                    "Downloaded data for %s is not a valid image (%s). Skipping.",
                    image_url,
                    err,
                )
                return "unknown"

            # Write verified image to disk
            filepath.write_bytes(content)
            logger.debug("Saved verified image %s (%d bytes)", filepath, len(content))
            return self._format_output_path(filepath)

        except Exception as e:
            logger.error("Failed to download image %s: %s", image_url, e)
            if filepath.exists():
                filepath.unlink(missing_ok=True)
            return "unknown"

    @staticmethod
    def _format_output_path(filepath: Path) -> str:
        """Return portable relative path from PROJECT_ROOT if inside project root."""
        try:
            return filepath.resolve().relative_to(PROJECT_ROOT).as_posix()
        except ValueError:
            return filepath.as_posix()

    @staticmethod
    def _verify_image_file(path: Path) -> bool:
        """Check if an on-disk image file is valid and readable."""
        try:
            with Image.open(path) as img:
                img.verify()
            return True
        except Exception:
            return False

    # ── ID generation (Stable Asset Identity) ────────────────────────────

    @staticmethod
    def canonicalize_image_key(image_key: str) -> str:
        """
        Normalize an image URL or asset identifier so that transient resize/cache
        parameters (w=, imwidth=, ts=, f=) do not alter the identity, while
        preserving path and asset-identifying query parameters (e.g. H&M set=source[...]).
        """
        raw = str(image_key).strip()
        if not raw.startswith(("http://", "https://", "//")):
            return raw

        parsed = urlparse(raw if not raw.startswith("//") else f"https:{raw}")
        kept_params = []
        for k, v in parse_qsl(parsed.query, keep_blank_values=True):
            if k.lower() in _TRANSIENT_QUERY_PARAMS:
                continue
            if k.lower() == "set":
                # Strip quality[...] from H&M set parameter while keeping source[...]
                v = re.sub(r"quality\[\d+\],?", "", v)
            kept_params.append((k, v))

        kept_params.sort()
        canonical_query = urlencode(kept_params)
        return f"{parsed.netloc.lower()}{parsed.path}?{canonical_query}" if canonical_query else f"{parsed.netloc.lower()}{parsed.path}"

    @classmethod
    def make_photo_id(cls, source: str, product_id: str, image_identity: str | int) -> str:
        """
        Generate a deterministic photo_id tied to the stable image/asset identity
        rather than list position. Reordering variants or photos never changes a
        photo's ID.
        """
        clean_pid = str(product_id)
        prefix = f"{source}_"
        if clean_pid.startswith(prefix):
            clean_pid = clean_pid[len(prefix):]

        canonical = cls.canonicalize_image_key(str(image_identity))
        digest = hashlib.sha1(canonical.encode("utf-8")).hexdigest()[:10]
        return f"{source}_{clean_pid}_{digest}"

    @staticmethod
    def make_product_id(source: str, raw_id: str) -> str:
        """Namespace a retailer-specific ID to avoid collisions."""
        return f"{source}_{raw_id}"

    # ── Balanced category selection (Round-Robin) ────────────────────────

    @staticmethod
    def _select_balanced_stubs(
        stubs_by_category: list[list[dict[str, Any]]],
        max_products: int | None,
    ) -> list[dict[str, Any]]:
        """
        Interleave product stubs across all categories in round-robin order
        while deduplicating by product_id, ensuring every category is represented
        even when capped at max_products.
        """
        selected: list[dict[str, Any]] = []
        seen_ids: set[str] = set()

        max_len = max((len(cat_list) for cat_list in stubs_by_category), default=0)
        for idx in range(max_len):
            for cat_list in stubs_by_category:
                if idx < len(cat_list):
                    stub = cat_list[idx]
                    pid = stub.get("product_id", "")
                    if pid and pid not in seen_ids:
                        seen_ids.add(pid)
                        selected.append(stub)
                        if max_products is not None and len(selected) >= max_products:
                            return selected
        return selected

    # ── CSV output (Append / Merge) ──────────────────────────────────────

    def save_csv(self, filename: str | None = None) -> Optional[Path]:
        """
        Save collected records to a CSV file.
        Appends and updates records instead of overwriting the previous file.
        """
        if not self._records:
            logger.warning("No new records to save.")
            return None

        self.output_dir.mkdir(parents=True, exist_ok=True)
        fname = filename or f"scrape_{self.SOURCE_NAME}.csv"
        outpath = self.output_dir / fname

        self._merge_and_write_csv(outpath)

        # Also merge into the canonical tracked file `data/raw/scraped_products.csv`
        # (whitelisted in .gitignore) when using the default filename
        if filename is None:
            canonical_path = self.output_dir / "scraped_products.csv"
            if canonical_path.resolve() != outpath.resolve():
                self._merge_and_write_csv(canonical_path)

        return outpath

    def _merge_and_write_csv(self, outpath: Path) -> Path:
        """Merge `self._records` into `outpath` safely without losing existing data."""
        existing_records: list[dict[str, str]] = []

        # Read existing records if the file already exists.
        # If reading fails (e.g. encoding error or corrupted CSV), abort immediately
        # rather than overwriting the existing file with empty state.
        if outpath.exists() and outpath.stat().st_size > 0:
            try:
                with open(outpath, "r", newline="", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    if not reader.fieldnames or "photo_id" not in reader.fieldnames:
                        raise ValueError(f"Existing CSV {outpath} is missing required 'photo_id' header")
                    for row in reader:
                        pid = row.get("photo_id", "")
                        if pid:
                            existing_records.append(row)
                logger.info(
                    "Loaded %d existing records from %s for merge",
                    len(existing_records),
                    outpath,
                )
            except Exception as e:
                logger.error(
                    "Aborting save_csv: failed to read existing CSV %s (%s). File left untouched.",
                    outpath,
                    e,
                )
                raise

        # Merge: update if photo_id exists, preserving existing valid image_path
        # (e.g. when re-run with --no-images) and non-unknown fields
        record_map = {row["photo_id"]: row for row in existing_records}
        for rec in self._records:
            new_row = asdict(rec)
            old_row = record_map.get(rec.photo_id)
            if old_row:
                # Preserve existing valid image_path if the new run did not download an image
                old_img_path = old_row.get("image_path", "unknown")
                if (not new_row.get("image_path") or new_row["image_path"] == "unknown") and old_img_path and old_img_path != "unknown":
                    new_row["image_path"] = old_img_path

                # Also preserve any other previously known scraped attribute if the new value is "unknown"
                for col in SCRAPE_COLUMNS:
                    if col == "image_path":
                        continue
                    old_val = old_row.get(col, "unknown")
                    new_val = new_row.get(col, "unknown")
                    if (not new_val or new_val == "unknown") and old_val and old_val != "unknown":
                        new_row[col] = old_val

            record_map[rec.photo_id] = new_row

        all_merged = list(record_map.values())

        # Write merged dataset
        with open(outpath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=SCRAPE_COLUMNS)
            writer.writeheader()
            for row in all_merged:
                writer.writerow(row)

        logger.info(
            "Saved %d total records (added/updated %d) → %s",
            len(all_merged),
            len(self._records),
            outpath,
        )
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
        2. Collect up to per-category quota from each category
        3. Round-robin interleave across all categories up to max_products
        4. Parse each product and download verified images
        5. Append/merge to CSV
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

        # Per-category collection ceiling (with small buffer for cross-category duplicates)
        per_cat_limit = None
        if max_products is not None and max_products > 0:
            per_cat_limit = max(1, math.ceil(max_products / len(categories)) + 5)

        stubs_by_category: list[list[dict[str, Any]]] = []

        for cat_name, cat_url in categories:
            logger.info("  Category: %s → %s", cat_name, cat_url)
            try:
                stubs = self.parse_product_list(
                    cat_name, cat_url, limit_per_category=per_cat_limit
                )
                stubs_by_category.append(stubs)
                logger.info("    Collected %d products from %s", len(stubs), cat_name)
            except Exception as e:
                logger.error("  Failed to list products for %s: %s", cat_name, e)

        # Round-robin selection across ALL categories so late categories are never dropped
        all_stubs = self._select_balanced_stubs(stubs_by_category, max_products)
        logger.info(
            "Selected %d balanced unique products across %d categories",
            len(all_stubs),
            len(stubs_by_category),
        )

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

        # 4. Save (append/merge)
        outpath = self.save_csv()
        logger.info(
            "Finished %s: %d products processed → %d photo records in current run. CSV: %s",
            self.SOURCE_NAME,
            len(all_stubs),
            len(self._records),
            outpath,
        )
        return self._records
