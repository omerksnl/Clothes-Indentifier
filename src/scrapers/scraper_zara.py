"""
Zara scraper — uses the undocumented itxrest API via curl_cffi
for TLS-impersonated requests that bypass Akamai Bot Manager.

Zara is an Inditex brand. Its API shares the same architecture with Bershka,
so InditexBaseScraper provides the shared logic.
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
    fallback CATEGORY_MAP for their specific category IDs.
    """

    BASE_URL: str = ""
    CATEGORY_MAP: dict[str, list[dict[str, str]]] = {}

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.market = os.getenv("INDITEX_MARKET", "tr")
        self._store_id: str | None = None
        self._ajax_headers = {
            "Accept": "application/json",
            "Referer": self.BASE_URL + "/",
        }

    def _discover_store_id(self) -> str:
        """
        Fetch the homepage and extract the storeId from embedded JS config.
        Falls back to known defaults if parsing fails.
        """
        if self._store_id:
            return self._store_id

        try:
            resp = self.fetch(self.BASE_URL + "/")
            match = re.search(r'"storeId"\s*:\s*(\d+)', resp.text)
            if match:
                self._store_id = match.group(1)
                logger.info("Discovered storeId for %s: %s", self.SOURCE_NAME, self._store_id)
                return self._store_id
        except Exception as e:
            logger.warning("Could not auto-discover storeId for %s: %s", self.SOURCE_NAME, e)

        # Fallback store IDs (Turkey market)
        fallbacks = {"zara": "11709", "bershka": "11702"}
        self._store_id = fallbacks.get(self.SOURCE_NAME, "11709")
        logger.info("Using fallback storeId for %s: %s", self.SOURCE_NAME, self._store_id)
        return self._store_id

    # ── Category listing ─────────────────────────────────────────────────

    def get_category_urls(self) -> list[tuple[str, str]]:
        """
        Return API endpoints for each target garment category.
        Uses CATEGORY_MAP.
        """
        store_id = self._discover_store_id()
        urls: list[tuple[str, str]] = []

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

    def parse_product_list(
        self, category: str, url: str, limit_per_category: int | None = None
    ) -> list[dict[str, Any]]:
        """Parse the product list from the itxrest category API."""
        try:
            data = self.fetch_json(url, headers=self._ajax_headers)
        except Exception as e:
            logger.error("Failed to fetch category %s: %s", category, e)
            return []

        products = []
        product_list = (
            data
            if isinstance(data, list)
            else data.get("products", data.get("productIds", data.get("elements", [])))
        )

        if isinstance(product_list, list) and product_list:
            if isinstance(product_list[0], dict):
                for item in product_list:
                    pid = str(item.get("id", item.get("productId", "")))
                    if not pid:
                        continue
                    products.append({
                        "product_id": pid,
                        "product_url": self._build_product_url(pid, item),
                        "category": category,
                        "raw_data": item,
                    })
                    if limit_per_category and len(products) >= limit_per_category:
                        break
            elif isinstance(product_list[0], (int, str)):
                for pid in product_list:
                    pid_str = str(pid)
                    products.append({
                        "product_id": pid_str,
                        "product_url": f"{self.BASE_URL}/product/{pid_str}",
                        "category": category,
                        "raw_data": None,
                    })
                    if limit_per_category and len(products) >= limit_per_category:
                        break

        logger.info("  %s: %d products collected", category, len(products))
        return products

    def _build_product_url(self, product_id: str, raw: dict) -> str:
        """Build a product page URL from the API data."""
        seo = raw.get("seo", {}) if isinstance(raw, dict) else {}
        slug = seo.get("keyword", "") or seo.get("seoProductId", "")
        if slug:
            return f"{self.BASE_URL}/{self.market}/{self.language}/{slug}-p{product_id}.html"
        return f"{self.BASE_URL}/product/{product_id}"

    # ── Product parsing ──────────────────────────────────────────────────

    def parse_product(self, stub: dict[str, Any]) -> list[ProductRecord]:
        """
        Parse a single product into one ProductRecord per image.
        """
        pid = stub["product_id"]
        category = stub.get("category", "unknown")
        raw = stub.get("raw_data")

        # Fetch full product detail if detail payload is not already loaded
        if not raw or not isinstance(raw, dict) or "detail" not in raw:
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
        """Extract ProductRecords from an Inditex product JSON response."""
        product_id = self.make_product_id(self.SOURCE_NAME, raw_pid)
        records = []

        if not isinstance(data, dict):
            return []

        name = data.get("name", "")
        detail = data.get("detail", {})
        description = detail.get("description", "") if isinstance(detail, dict) else ""
        full_text = f"{name} {description}"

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
        if isinstance(detail, dict):
            comp_text += " " + str(detail.get("composition", ""))
            for mat in detail.get("rawMaterials", []):
                if isinstance(mat, dict):
                    comp_text += f" {mat.get('percentage', '')}% {mat.get('description', '')}"
        composition = extract_composition(comp_text) if comp_text.strip() else "unknown"

        # ── Iterate over color variants and images ──
        colors_list = detail.get("colors", []) if isinstance(detail, dict) else []
        if not colors_list:
            colors_list = data.get("colors", [])

        if not colors_list:
            images = self._find_images(data)
            seen_urls: set[str] = set()
            for img_url in images:
                if img_url in seen_urls:
                    continue
                seen_urls.add(img_url)
                photo_id = self.make_photo_id(self.SOURCE_NAME, raw_pid, img_url)
                records.append(ProductRecord(
                    photo_id=photo_id,
                    product_id=product_id,
                    source=self.SOURCE_NAME,
                    product_url=product_url,
                    image_url=img_url,
                    scraped_type=garment_type,
                    scraped_colors="unknown",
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

        seen_variant_urls: set[str] = set()

        for color in colors_list:
            if not isinstance(color, dict):
                continue

            # CRITICAL FIX (Bug 1): Only use this color variant's name, do not mix colors across variants!
            raw_color_name = color.get("name", color.get("label", ""))
            variant_id = str(color.get("id", raw_color_name or ""))
            variant_color_str = (
                normalize_colors([str(raw_color_name)])
                if raw_color_name
                else "unknown"
            )

            color_desc = color.get("description", "")
            color_text = f"{full_text} {color_desc}"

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
                    extracted = extract_composition(c_text)
                    if extracted != "unknown":
                        color_comp = extracted

            images = self._extract_color_images(color)

            # Fallback if xmedia was empty: try general find_images
            if not images:
                images = self._find_images(color)

            for img_url in images:
                # Include variant_id + canonical URL if two variants ever share a placeholder URL,
                # or use img_url directly so reordering variants never swaps IDs.
                identity_key = f"{variant_id}:{self.canonicalize_image_key(img_url)}" if variant_id else img_url
                if identity_key in seen_variant_urls:
                    continue
                seen_variant_urls.add(identity_key)

                photo_id = self.make_photo_id(self.SOURCE_NAME, raw_pid, identity_key)

                records.append(ProductRecord(
                    photo_id=photo_id,
                    product_id=product_id,
                    source=self.SOURCE_NAME,
                    product_url=product_url,
                    image_url=img_url,
                    scraped_type=garment_type,
                    scraped_colors=variant_color_str,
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
        if not isinstance(xmedia, list):
            return []

        for media in xmedia:
            if not isinstance(media, dict):
                continue
            if media.get("type") == "video":
                continue
            path = media.get("path", "")
            name = media.get("name", "")
            if path and name:
                url = f"https://static.{self.SOURCE_NAME}.net/assets/public{path}/{name}"
                url = re.sub(r'\?.*$', '', url)
                url += "?ts=0&w=1920"
                images.append(url)
            elif media.get("url"):
                url = media["url"]
                url = re.sub(r'w=\d+', 'w=1920', url)
                images.append(url)

        return images

    def _find_images(self, data: Any) -> list[str]:
        """Fallback: search for image URLs in the object."""
        images = []

        def _search(obj: Any, depth: int = 0):
            if depth > 5 or len(images) >= 12:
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
        return images[:12]


# ─── Zara ────────────────────────────────────────────────────────────────────

class ZaraScraper(InditexBaseScraper):
    """
    Scraper for zara.com.
    """

    SOURCE_NAME = "zara"
    BASE_URL = "https://www.zara.com"

    # Category IDs for Turkish market (can be adjusted per market)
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
            {"id": "2828725", "label": "men_sweatpants"},
            {"id": "1887510", "label": "women_sweatpants"},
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
