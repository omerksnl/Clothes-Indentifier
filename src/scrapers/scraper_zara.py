"""
Zara scraper — uses the undocumented itxrest API via curl_cffi
for TLS-impersonated requests that bypass Akamai Bot Manager.

Zara is an Inditex brand. Its API shares the same shape with Bershka,
so the InditexBaseScraper provides the shared logic.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from .base_scraper import BaseScraper, ProductRecord
from .attribute_extraction import (
    extract_collar,
    extract_composition,
    extract_decorations,
    extract_fabric,
    extract_fit,
    extract_hood,
    extract_neckline,
    extract_pattern,
    extract_sleeve,
    normalize_colors,
    normalize_garment_type,
)

logger = logging.getLogger(__name__)


# ─── Shared Inditex API logic ───────────────────────────────────────────────

class InditexBaseScraper(BaseScraper):
    """
    Shared scraper logic for Inditex brands (Zara, Bershka).

    Both use the same itxrest/2 API with identical response shapes.
    Subclasses only need to set BASE_URL, SOURCE_NAME, and the
    CATEGORY_MAP for their specific category IDs.
    """

    BASE_URL: str = ""
    CATEGORY_MAP: dict[str, list[dict[str, str]]] = {}

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.market = os.getenv("INDITEX_MARKET", "tr")
        # These values are embedded in the main HTML page's JS config.
        # They may need updating if the site changes.
        self._store_id: str | None = None
        self._ajax_headers = {
            "Accept": "application/json",
            "Referer": self.BASE_URL + "/",
        }

    def _discover_store_id(self):
        """
        Fetch the homepage and extract the storeId from embedded JS config.
        Falls back to a reasonable default if parsing fails.
        """
        if self._store_id:
            return self._store_id

        try:
            resp = self.fetch(self.BASE_URL + "/")
            # Look for window.__PRELOADED_STATE__ or similar config objects
            match = re.search(r'"storeId"\s*:\s*(\d+)', resp.text)
            if match:
                self._store_id = match.group(1)
                logger.info("Discovered storeId: %s", self._store_id)
                return self._store_id
        except Exception as e:
            logger.warning("Could not discover storeId: %s", e)

        # Fallback store IDs (Turkey market)
        fallbacks = {"zara": "11709", "bershka": "11702"}
        self._store_id = fallbacks.get(self.SOURCE_NAME, "11709")
        logger.info("Using fallback storeId: %s", self._store_id)
        return self._store_id

    # ── Category listing ─────────────────────────────────────────────────

    def get_category_urls(self) -> list[tuple[str, str]]:
        """
        Return API endpoints for each target garment category.

        The CATEGORY_MAP is defined per-brand with known category IDs.
        When IDs are not known, we attempt to discover them from the
        category tree API.
        """
        store_id = self._discover_store_id()
        urls = []

        for garment_type, categories in self.CATEGORY_MAP.items():
            for cat in categories:
                cat_id = cat["id"]
                cat_label = cat.get("label", garment_type)
                api_url = (
                    f"{self.BASE_URL}/itxrest/2/catalog/store/{store_id}"
                    f"/category/{cat_id}/product"
                    f"?languageId=-1&market={self.market}"
                )
                urls.append((cat_label, api_url))

        return urls

    # ── Product listing ──────────────────────────────────────────────────

    def parse_product_list(self, category: str, url: str) -> list[dict[str, Any]]:
        """Parse the product list from the itxrest category API."""
        try:
            data = self.fetch_json(url, headers=self._ajax_headers)
        except Exception as e:
            logger.error("Failed to fetch category %s: %s", category, e)
            return []

        products = []
        product_list = data if isinstance(data, list) else data.get("products", data.get("productIds", []))

        if isinstance(product_list, list) and product_list:
            # If we got full product objects
            if isinstance(product_list[0], dict):
                for item in product_list:
                    pid = str(item.get("id", item.get("productId", "")))
                    products.append({
                        "product_id": pid,
                        "product_url": self._build_product_url(pid, item),
                        "category": category,
                        "raw_data": item,
                    })
            # If we got just IDs
            elif isinstance(product_list[0], (int, str)):
                for pid in product_list:
                    products.append({
                        "product_id": str(pid),
                        "product_url": f"{self.BASE_URL}/product/{pid}",
                        "category": category,
                        "raw_data": None,
                    })

        logger.info("  %s: %d products", category, len(products))
        return products

    def _build_product_url(self, product_id: str, raw: dict) -> str:
        """Build a product page URL from the API data."""
        seo = raw.get("seo", {})
        slug = seo.get("keyword", "") or seo.get("seoProductId", "")
        if slug:
            return f"{self.BASE_URL}/{self.market}/{self.language}/{slug}-p{product_id}.html"
        return f"{self.BASE_URL}/product/{product_id}"

    # ── Product parsing ──────────────────────────────────────────────────

    def parse_product(self, stub: dict[str, Any]) -> list[ProductRecord]:
        """
        Parse a single product into one ProductRecord per image.

        If raw_data was provided by the listing, use it.
        Otherwise, fetch the product detail API.
        """
        pid = stub["product_id"]
        category = stub.get("category", "unknown")
        raw = stub.get("raw_data")

        # Fetch full product detail if we don't have it
        if not raw or "detail" not in raw:
            store_id = self._discover_store_id()
            detail_url = (
                f"{self.BASE_URL}/itxrest/2/catalog/store/{store_id}"
                f"/product/{pid}"
                f"?languageId=-1&market={self.market}"
            )
            try:
                raw = self.fetch_json(detail_url, headers=self._ajax_headers)
            except Exception as e:
                logger.error("Failed to fetch product %s: %s", pid, e)
                return []

        return self._extract_records(pid, stub["product_url"], category, raw)

    def _extract_records(
        self, raw_pid: str, product_url: str, category: str, data: dict
    ) -> list[ProductRecord]:
        """Extract ProductRecords from a product JSON response."""
        product_id = self.make_product_id(self.SOURCE_NAME, raw_pid)
        records = []

        # Product name and description for attribute extraction
        name = data.get("name", "")
        detail = data.get("detail", {})
        description = detail.get("description", "") if isinstance(detail, dict) else ""
        # Some responses nest detail.colors[].description
        full_text = f"{name} {description}"

        # ── Extract attributes from text ──
        garment_type = normalize_garment_type(f"{category} {name}")
        neckline = extract_neckline(full_text)
        collar = extract_collar(full_text)
        sleeve = extract_sleeve(full_text)
        pattern = extract_pattern(full_text)
        decoration = extract_decorations(full_text)
        hood = extract_hood(full_text)
        fit = extract_fit(full_text)
        fabric = extract_fabric(full_text)

        # ── Material composition ──
        comp_text = ""
        care = detail.get("care", []) if isinstance(detail, dict) else []
        if isinstance(care, list):
            for item in care:
                if isinstance(item, dict):
                    comp_text += " " + item.get("description", "")
                elif isinstance(item, str):
                    comp_text += " " + item
        # Also check detail.composition or detail.rawMaterials
        if isinstance(detail, dict):
            comp_text += " " + detail.get("composition", "")
            for mat in detail.get("rawMaterials", []):
                if isinstance(mat, dict):
                    comp_text += f" {mat.get('percentage', '')}% {mat.get('description', '')}"
        composition = extract_composition(comp_text) if comp_text.strip() else "unknown"

        # ── Iterate over color variants and their images ──
        colors_list = data.get("detail", {}).get("colors", []) if isinstance(data.get("detail"), dict) else []
        if not colors_list:
            colors_list = data.get("colors", [])

        if not colors_list:
            # Fallback: try to find images directly
            images = self._find_images(data)
            color_names = []
            color_str = "unknown"
            for idx, img_url in enumerate(images):
                photo_id = self.make_photo_id(self.SOURCE_NAME, raw_pid, idx)
                records.append(ProductRecord(
                    photo_id=photo_id,
                    product_id=product_id,
                    source=self.SOURCE_NAME,
                    product_url=product_url,
                    image_url=img_url,
                    scraped_type=garment_type,
                    scraped_colors=color_str,
                    scraped_neckline=neckline,
                    scraped_collar=collar,
                    scraped_sleeve=sleeve,
                    scraped_pattern=pattern,
                    scraped_decoration=decoration,
                    scraped_hood=hood,
                    scraped_fit=fit,
                    scraped_fabric=fabric,
                    material_composition=composition,
                ))
            return records

        # Normal path: iterate color variants
        img_counter = 0
        all_color_names = []

        for color in colors_list:
            if not isinstance(color, dict):
                continue

            color_name = color.get("name", color.get("label", ""))
            if color_name:
                all_color_names.append(color_name)

            # Color-specific description may have extra attribute info
            color_desc = color.get("description", "")
            color_text = f"{full_text} {color_desc}"

            # Color-specific composition
            color_comp = composition
            color_care = color.get("care", [])
            if color_care:
                c_text = ""
                for item in color_care:
                    if isinstance(item, dict):
                        c_text += " " + item.get("description", "")
                    elif isinstance(item, str):
                        c_text += " " + item
                if c_text.strip():
                    color_comp = extract_composition(c_text)

            # Get images for this color variant
            images = self._extract_color_images(color)

            for img_url in images:
                photo_id = self.make_photo_id(self.SOURCE_NAME, raw_pid, img_counter)
                img_counter += 1

                records.append(ProductRecord(
                    photo_id=photo_id,
                    product_id=product_id,
                    source=self.SOURCE_NAME,
                    product_url=product_url,
                    image_url=img_url,
                    scraped_type=garment_type,
                    scraped_colors=normalize_colors(all_color_names),
                    scraped_neckline=extract_neckline(color_text),
                    scraped_collar=extract_collar(color_text),
                    scraped_sleeve=extract_sleeve(color_text),
                    scraped_pattern=extract_pattern(color_text),
                    scraped_decoration=extract_decorations(color_text),
                    scraped_hood=extract_hood(color_text),
                    scraped_fit=extract_fit(color_text),
                    scraped_fabric=extract_fabric(color_text),
                    material_composition=color_comp,
                ))

        return records

    def _extract_color_images(self, color: dict) -> list[str]:
        """Extract high-resolution image URLs from a color variant object."""
        images = []
        xmedia = color.get("xmedia", [])
        for media in xmedia:
            if not isinstance(media, dict):
                continue
            # Skip video assets
            if media.get("type") == "video":
                continue
            path = media.get("path", "")
            name = media.get("name", "")
            if path and name:
                # Build full CDN URL with high resolution
                url = f"https://static.{self.SOURCE_NAME}.net/assets/public{path}/{name}"
                # Request high-res version
                url = re.sub(r'\?.*$', '', url)  # strip existing params
                url += "?ts=0&w=1920"
                images.append(url)
            elif media.get("url"):
                url = media["url"]
                # Ensure high resolution
                url = re.sub(r'w=\d+', 'w=1920', url)
                images.append(url)

        return images

    def _find_images(self, data: dict) -> list[str]:
        """Fallback: try to find any image URLs in the product data."""
        images = []
        # Recursively search for image URLs
        def _search(obj, depth=0):
            if depth > 5:
                return
            if isinstance(obj, str):
                if any(ext in obj.lower() for ext in ('.jpg', '.jpeg', '.png', '.webp')):
                    if obj.startswith('http'):
                        images.append(obj)
            elif isinstance(obj, dict):
                for v in obj.values():
                    _search(v, depth + 1)
            elif isinstance(obj, list):
                for item in obj:
                    _search(item, depth + 1)
        _search(data)
        return images[:12]  # cap at 12 images


# ─── Zara ────────────────────────────────────────────────────────────────────

class ZaraScraper(InditexBaseScraper):
    """
    Scraper for zara.com.

    Category IDs are Zara-specific and may change over time.
    These are discoverable from the category tree API:
        GET /itxrest/2/catalog/store/{storeId}/category
    """

    SOURCE_NAME = "zara"
    BASE_URL = "https://www.zara.com"

    # Category IDs for the Turkish market (adjust per market)
    # These can be discovered by inspecting the site's category tree API
    # or by browsing the site and noting the IDs in network requests.
    #
    # Format: garment_type → [{"id": categoryId, "label": display_name}]
    # Include both Men and Women categories for broader coverage.
    CATEGORY_MAP = {
        "tshirt": [
            {"id": "2828641", "label": "men_tshirts"},
            {"id": "1887434", "label": "women_tshirts"},
        ],
        "shirt": [
            {"id": "2828675", "label": "men_shirts"},
            {"id": "1887444", "label": "women_shirts"},
        ],
        "trousers": [
            {"id": "2828717", "label": "men_trousers"},
            {"id": "1887504", "label": "women_trousers"},
        ],
        "sweatpants": [
            {"id": "2828641", "label": "men_joggers"},   # often within activewear
        ],
        "sweater": [
            {"id": "2828679", "label": "men_sweaters"},
            {"id": "1887448", "label": "women_sweaters"},
        ],
        "sweatshirt": [
            {"id": "2828677", "label": "men_sweatshirts"},
            {"id": "1887446", "label": "women_sweatshirts"},
        ],
    }

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.session.headers.update({
            "Referer": "https://www.zara.com/",
            "Origin": "https://www.zara.com",
        })
