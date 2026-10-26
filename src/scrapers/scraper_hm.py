"""
H&M scraper — uses __NEXT_DATA__ JSON and JSON-LD embedded in product pages.

H&M has the richest structured attributes of all three target retailers:
neckline, collar, sleeve length, pattern, and fit are often explicit
tags rather than free text.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from bs4 import BeautifulSoup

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


class HMScraper(BaseScraper):
    """
    Scraper for hm.com.

    Strategy:
    1. Category listing pages are fetched from H&M product listing URLs.
    2. Product data is extracted from the __NEXT_DATA__ JSON blob embedded
       in each product page's HTML.
    3. Structured attributes (neckline, sleeve, pattern, etc.) are extracted
       from H&M's "Description & fit" section which uses explicit tags.
    4. Images are fetched from the lp2.hm.com CDN with high resolution.
    """

    SOURCE_NAME = "hm"
    BASE_URL = "https://www2.hm.com"

    CATEGORY_MAP = {
        "tshirt": [
            {"url": "/en_{country}/men/t-shirts-tanks.html", "label": "men_tshirts"},
            {"url": "/en_{country}/women/tops/t-shirts.html", "label": "women_tshirts"},
        ],
        "shirt": [
            {"url": "/en_{country}/men/shirts.html", "label": "men_shirts"},
            {"url": "/en_{country}/women/shirts-blouses.html", "label": "women_shirts"},
        ],
        "trousers": [
            {"url": "/en_{country}/men/trousers.html", "label": "men_trousers"},
            {"url": "/en_{country}/women/trousers.html", "label": "women_trousers"},
        ],
        "sweatpants": [
            {"url": "/en_{country}/men/joggers-sweatpants.html", "label": "men_joggers"},
            {"url": "/en_{country}/women/joggers-sweatpants.html", "label": "women_joggers"},
        ],
        "sweater": [
            {"url": "/en_{country}/men/jumpers-cardigans.html", "label": "men_sweaters"},
            {"url": "/en_{country}/women/knitwear.html", "label": "women_sweaters"},
        ],
        "sweatshirt": [
            {"url": "/en_{country}/men/hoodies-sweatshirts.html", "label": "men_sweatshirts"},
            {"url": "/en_{country}/women/hoodies-sweatshirts.html", "label": "women_sweatshirts"},
        ],
    }

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.country = os.getenv("HM_COUNTRY", "tr")
        self.session.headers.update({
            "Referer": f"https://www2.hm.com/en_{self.country}/index.html",
        })

    # ── Category listing ─────────────────────────────────────────────────

    def get_category_urls(self) -> list[tuple[str, str]]:
        urls = []
        for garment_type, categories in self.CATEGORY_MAP.items():
            for cat in categories:
                url = self.BASE_URL + cat["url"].replace("{country}", self.country)
                urls.append((cat["label"], url))
        return urls

    # ── Product listing ──────────────────────────────────────────────────

    def parse_product_list(
        self, category: str, url: str, limit_per_category: int | None = None
    ) -> list[dict[str, Any]]:
        """
        Parse H&M category pages to get product URLs.
        Handles pagination robustly without stopping prematurely when
        totalNumberOfResults is missing or 0.
        """
        products = []
        seen_pids = set()
        page = 0
        max_pages = 25

        while page < max_pages:
            if limit_per_category and len(products) >= limit_per_category:
                break

            page_url = url if page == 0 else f"{url}?page={page + 1}"
            try:
                resp = self.fetch(page_url)
            except Exception as e:
                logger.warning("Failed to fetch page %d of %s: %s", page + 1, category, e)
                break

            soup = BeautifulSoup(resp.text, "lxml")
            page_products = []

            # Strategy 1: extract from __NEXT_DATA__
            next_data = self._extract_next_data(soup)
            if next_data:
                page_stubs = self._products_from_next_data(next_data, category)
                for stub in page_stubs:
                    pid = stub.get("product_id")
                    if pid and pid not in seen_pids:
                        seen_pids.add(pid)
                        page_products.append(stub)

                if page_products:
                    products.extend(page_products)
                    if limit_per_category and len(products) >= limit_per_category:
                        products = products[:limit_per_category]
                        break

                    props = next_data.get("props", {}).get("pageProps", {})
                    total = props.get("totalNumberOfResults", 0)
                    try:
                        total_int = int(total)
                    except (ValueError, TypeError):
                        total_int = 0

                    # Only stop by total if total is a known positive number
                    if total_int > 0 and len(products) >= total_int:
                        break

                    page += 1
                    continue

            # Strategy 2: extract product links from HTML
            product_links = soup.select('a[data-articlecode], a[href*="/productpage."]')
            if not product_links:
                product_links = soup.select('li.product-item a, div.product-item a')

            if not product_links:
                break

            for link in product_links:
                href = link.get("href", "")
                article_code = link.get("data-articlecode", "")

                if not href:
                    continue

                if not href.startswith("http"):
                    href = self.BASE_URL + href

                pid = article_code or self._extract_pid_from_url(href)
                if pid and pid not in seen_pids:
                    seen_pids.add(pid)
                    page_products.append({
                        "product_id": pid,
                        "product_url": href,
                        "category": category,
                    })
                    if limit_per_category and (len(products) + len(page_products)) >= limit_per_category:
                        break

            if not page_products:
                # No new products found on this page, end pagination
                break

            products.extend(page_products)
            page += 1

        if limit_per_category and len(products) > limit_per_category:
            products = products[:limit_per_category]

        logger.info("  %s: %d products collected", category, len(products))
        return products

    def _products_from_next_data(
        self, next_data: dict, category: str
    ) -> list[dict[str, Any]]:
        """Extract product stubs from __NEXT_DATA__ JSON."""
        products = []
        props = next_data.get("props", {}).get("pageProps", {})

        plp_data = props.get("plpData", props)
        items = (
            plp_data.get("products", [])
            or plp_data.get("items", [])
            or plp_data.get("results", [])
        )

        for item in items:
            if not isinstance(item, dict):
                continue
            pid = str(
                item.get("articleCode", "")
                or item.get("code", "")
                or item.get("id", "")
            )
            link = item.get("link", item.get("url", ""))
            if link and not link.startswith("http"):
                link = self.BASE_URL + link

            if pid:
                products.append({
                    "product_id": pid,
                    "product_url": link or f"{self.BASE_URL}/productpage.{pid}.html",
                    "category": category,
                    "raw_data": item,
                })

        return products

    @staticmethod
    def _extract_pid_from_url(url: str) -> str:
        """Extract article code from an H&M product URL."""
        match = re.search(r'(\d{7,10})', url)
        return match.group(1) if match else ""

    # ── Product detail parsing ───────────────────────────────────────────

    def parse_product(self, stub: dict[str, Any]) -> list[ProductRecord]:
        """
        Fetch a product page and extract all images + attributes.
        """
        product_url = stub["product_url"]
        raw_pid = stub["product_id"]
        category = stub.get("category", "unknown")
        product_id = self.make_product_id(self.SOURCE_NAME, raw_pid)

        try:
            resp = self.fetch(product_url)
        except Exception as e:
            logger.error("Failed to fetch product %s: %s", raw_pid, e)
            return []

        soup = BeautifulSoup(resp.text, "lxml")
        records = []

        # Strategy 1: __NEXT_DATA__
        next_data = self._extract_next_data(soup)
        if next_data:
            records = self._parse_from_next_data(
                next_data, product_id, raw_pid, product_url, category
            )

        # Strategy 2: Fallback to JSON-LD + HTML parsing
        if not records:
            records = self._parse_from_html(
                soup, product_id, raw_pid, product_url, category
            )

        return records

    def _parse_from_next_data(
        self,
        next_data: dict,
        product_id: str,
        raw_pid: str,
        product_url: str,
        category: str,
    ) -> list[ProductRecord]:
        """Extract records from __NEXT_DATA__ JSON."""
        records = []
        props = next_data.get("props", {}).get("pageProps", {})
        product = props.get("product", props.get("productData", {}))

        if not isinstance(product, dict) or not product:
            return []

        name = product.get("name", "")
        description = product.get("description", "")
        full_text = f"{name} {description}"

        attrs = self._extract_hm_attributes(product)
        garment_type = normalize_garment_type(f"{category} {name}")

        # Material composition
        comp_text = ""
        materials = product.get("materials", product.get("materialDetails", []))
        if isinstance(materials, list):
            for mat in materials:
                if isinstance(mat, dict):
                    comp_text += f" {mat.get('percentage', '')}% {mat.get('name', mat.get('material', ''))}"
                elif isinstance(mat, str):
                    comp_text += " " + mat
        comp_text += " " + str(product.get("composition", ""))
        composition = extract_composition(comp_text) if comp_text.strip() else "unknown"

        # Variants loop
        article_variants = product.get("articlesList", product.get("variants", []))
        if not isinstance(article_variants, list) or not article_variants:
            article_variants = [product]

        seen_variant_urls: set[str] = set()
        for variant in article_variants:
            if not isinstance(variant, dict):
                continue

            # CRITICAL FIX (Bug 1): Only use the exact color for this specific variant!
            variant_color = variant.get("color", variant.get("colorName", ""))
            variant_id = str(variant.get("articleCode", variant.get("code", variant_color or "")))
            variant_colors_json = (
                normalize_colors([str(variant_color)])
                if variant_color
                else "unknown"
            )

            images = variant.get("images", variant.get("galleryImages", []))
            if not images:
                images = variant.get("image", [])
                if isinstance(images, str):
                    images = [{"url": images}]

            if not isinstance(images, list):
                images = [images]

            for img in images:
                img_url = ""
                if isinstance(img, dict):
                    img_url = img.get("url", img.get("src", img.get("image", "")))
                elif isinstance(img, str):
                    img_url = img

                if not img_url or not isinstance(img_url, str):
                    continue

                if img_url.startswith("//"):
                    img_url = "https:" + img_url
                elif not img_url.startswith("http"):
                    img_url = "https://lp2.hm.com" + img_url

                img_url = self._ensure_high_res(img_url)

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
                    scraped_colors=variant_colors_json,
                    scraped_neckline=attrs.get("neckline", extract_neckline(full_text)),
                    scraped_collar=attrs.get("collar", extract_collar(full_text)),
                    scraped_sleeve=attrs.get("sleeve", extract_sleeve(full_text)),
                    scraped_pattern=attrs.get("pattern", extract_pattern(full_text)),
                    scraped_decoration=attrs.get("decoration", extract_decorations(full_text)),
                    scraped_hood=attrs.get("hood", extract_hood(full_text)),
                    scraped_fit=attrs.get("fit", extract_fit(full_text)),
                    scraped_fabric=attrs.get("fabric", extract_fabric(full_text)),
                    material_composition=composition,
                ))

        return records

    def _extract_hm_attributes(self, product: dict) -> dict[str, str]:
        """
        Extract structured attribute tags from H&M's product data.
        """
        attrs: dict[str, str] = {}

        desc_fit = product.get("descriptionFit", product.get("fits", {}))
        if isinstance(desc_fit, dict):
            if desc_fit.get("neckline"):
                attrs["neckline"] = extract_neckline(str(desc_fit["neckline"]))
            if desc_fit.get("collar"):
                attrs["collar"] = extract_collar(str(desc_fit["collar"]))
            if desc_fit.get("sleeveLength") or desc_fit.get("sleeve"):
                attrs["sleeve"] = extract_sleeve(
                    str(desc_fit.get("sleeveLength", desc_fit.get("sleeve", "")))
                )
            if desc_fit.get("fit"):
                attrs["fit"] = extract_fit(str(desc_fit["fit"]))

        graphical = product.get("graphicalAppearance", product.get("pattern", ""))
        if graphical:
            attrs["pattern"] = extract_pattern(str(graphical))

        for attr_item in product.get("attributes", []):
            if not isinstance(attr_item, dict):
                continue
            key = str(attr_item.get("key", attr_item.get("name", ""))).lower()
            val = str(attr_item.get("value", attr_item.get("label", "")))
            if "neckline" in key:
                attrs["neckline"] = extract_neckline(val)
            elif "collar" in key:
                attrs["collar"] = extract_collar(val)
            elif "sleeve" in key:
                attrs["sleeve"] = extract_sleeve(val)
            elif "fit" in key:
                attrs["fit"] = extract_fit(val)
            elif "pattern" in key or "graphical" in key:
                attrs["pattern"] = extract_pattern(val)

        desc = str(product.get("description", ""))
        name = str(product.get("name", ""))
        full = f"{name} {desc}"

        if "hood" not in attrs:
            attrs["hood"] = extract_hood(full)
        if "fabric" not in attrs:
            attrs["fabric"] = extract_fabric(full)
        if "decoration" not in attrs:
            attrs["decoration"] = extract_decorations(full)

        return attrs

    def _parse_from_html(
        self,
        soup: BeautifulSoup,
        product_id: str,
        raw_pid: str,
        product_url: str,
        category: str,
    ) -> list[ProductRecord]:
        """Fallback: parse product info from HTML + JSON-LD."""
        records = []

        ld_data: dict[str, Any] = {}
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string)
                if isinstance(data, dict) and data.get("@type") == "Product":
                    ld_data = data
                    break
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and item.get("@type") == "Product":
                            ld_data = item
                            break
            except (json.JSONDecodeError, TypeError):
                continue

        name = ld_data.get("name", "")
        description = ld_data.get("description", "")
        full_text = f"{name} {description}"

        images = []
        ld_images = ld_data.get("image", [])
        if isinstance(ld_images, str):
            images.append(ld_images)
        elif isinstance(ld_images, list):
            for img_item in ld_images:
                if isinstance(img_item, str):
                    images.append(img_item)
                elif isinstance(img_item, dict) and img_item.get("url"):
                    images.append(img_item["url"])

        if not images:
            for img in soup.select("img[src*='lp2.hm.com'], img[data-src*='lp2.hm.com']"):
                src = img.get("data-src") or img.get("src", "")
                if src:
                    images.append(src)

        garment_type = normalize_garment_type(f"{category} {name}")

        comp_text = ""
        for el in soup.select(".product-detail-info, .composition, [class*='material']"):
            comp_text += " " + el.get_text()
        composition = extract_composition(comp_text) if comp_text.strip() else "unknown"

        color = ld_data.get("color", "")
        color_str = normalize_colors([str(color)]) if color else "unknown"

        seen_html_urls: set[str] = set()
        for img_url in images:
            if not isinstance(img_url, str):
                continue
            if img_url.startswith("//"):
                img_url = "https:" + img_url
            img_url = self._ensure_high_res(img_url)

            canonical_key = self.canonicalize_image_key(img_url)
            if canonical_key in seen_html_urls:
                continue
            seen_html_urls.add(canonical_key)

            photo_id = self.make_photo_id(self.SOURCE_NAME, raw_pid, img_url)
            records.append(ProductRecord(
                photo_id=photo_id,
                product_id=product_id,
                source=self.SOURCE_NAME,
                product_url=product_url,
                image_url=img_url,
                scraped_type=garment_type,
                scraped_colors=color_str,
                scraped_neckline=extract_neckline(full_text),
                scraped_collar=extract_collar(full_text),
                scraped_sleeve=extract_sleeve(full_text),
                scraped_pattern=extract_pattern(full_text),
                scraped_decoration=extract_decorations(full_text),
                scraped_hood=extract_hood(full_text),
                scraped_fit=extract_fit(full_text),
                scraped_fabric=extract_fabric(full_text),
                material_composition=composition,
            ))

        return records

    # ── Helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def _extract_next_data(soup: BeautifulSoup) -> dict | None:
        """Extract __NEXT_DATA__ JSON from the page."""
        script = soup.find("script", id="__NEXT_DATA__")
        if script and script.string:
            try:
                return json.loads(script.string)
            except json.JSONDecodeError:
                pass
        return None

    @staticmethod
    def _ensure_high_res(url: str) -> str:
        """Modify an H&M image URL to request high resolution."""
        if "imwidth=" in url:
            url = re.sub(r'imwidth=\d+', 'imwidth=2160', url)
        elif "lp2.hm.com" in url:
            sep = "&" if "?" in url else "?"
            url += f"{sep}imwidth=2160"
        return url
