"""
H&M scraper — uses __NEXT_DATA__ JSON (`productPageProps.aemData.productArticleDetails`
and legacy `product` schemas) plus JSON-LD / HTML embedded in product pages.

H&M provides rich structured attributes and descriptions in English via `en_us`.
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

from .base_scraper import PROJECT_ROOT, BaseScraper, ProductRecord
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

# Maximum images to keep per product variant so dataset has high product diversity
MAX_IMAGES_PER_VARIANT = 3


class HMScraper(BaseScraper):
    """
    Scraper for hm.com.

    Strategy:
    1. Category listing pages are fetched from H&M product listing URLs.
    2. Product data is extracted from the __NEXT_DATA__ JSON blob embedded
       in each product page's HTML (`productPageProps.aemData.productArticleDetails`
       or `product`).
    3. Product-level attributes are extracted strictly from the product's own
       description and attributes (never from per-image outfit altText, preventing
       contradictory attributes across photos of the same product).
    4. Per-photo view/presentation metadata (`assetType`, `altText`) is saved to
       `data/interim/photo_metadata.json` to assist visual annotation prefilling.
    """

    SOURCE_NAME = "hm"
    BASE_URL = "https://www2.hm.com"

    CATEGORY_MAP = {
        "tshirt": [
            {"url": "/en_{country}/men/products/t-shirts-tank-tops.html", "label": "men_tshirts"},
            {"url": "/en_{country}/women/products/tops/t-shirts.html", "label": "women_tshirts"},
        ],
        "shirt": [
            {"url": "/en_{country}/men/products/shirts.html", "label": "men_shirts"},
            {"url": "/en_{country}/women/products/shirts-blouses.html", "label": "women_shirts"},
        ],
        "trousers": [
            {"url": "/en_{country}/men/products/pants.html", "label": "men_trousers"},
            {"url": "/en_{country}/women/products/pants.html", "label": "women_trousers"},
        ],
        "sweatpants": [
            {"url": "/en_{country}/men/products/pants/joggers.html", "label": "men_joggers"},
            {"url": "/en_{country}/women/products/pants/joggers-sweatpants.html", "label": "women_joggers"},
        ],
        "sweater": [
            {"url": "/en_{country}/men/products/cardigans-sweaters.html", "label": "men_sweaters"},
            {"url": "/en_{country}/women/products/cardigans-sweaters.html", "label": "women_sweaters"},
        ],
        "sweatshirt": [
            {"url": "/en_{country}/men/products/hoodies-sweatshirts.html", "label": "men_sweatshirts"},
            {"url": "/en_{country}/women/products/hoodies-sweatshirts.html", "label": "women_sweatshirts"},
        ],
    }

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.country = os.getenv("HM_COUNTRY", "us")
        self.max_images_per_variant = int(
            os.getenv("MAX_IMAGES_PER_VARIANT", str(MAX_IMAGES_PER_VARIANT))
        )
        self.session.headers.update({
            "Referer": f"https://www2.hm.com/en_{self.country}/index.html",
        })
        self._photo_meta_path = PROJECT_ROOT / "data" / "interim" / "photo_metadata.json"
        self._photo_meta: dict[str, dict[str, str]] = self._load_photo_meta()

    def _load_photo_meta(self) -> dict[str, dict[str, str]]:
        if self._photo_meta_path.exists():
            try:
                return json.loads(self._photo_meta_path.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}

    def _save_photo_meta(self) -> None:
        try:
            self._photo_meta_path.parent.mkdir(parents=True, exist_ok=True)
            self._photo_meta_path.write_text(
                json.dumps(self._photo_meta, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as e:
            logger.warning("Could not save photo metadata: %s", e)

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

        if not items:
            plp_props = props.get("plpProps", {})
            if isinstance(plp_props, dict):
                section = plp_props.get("productListingSectionProps", {})
                if isinstance(section, dict):
                    pl_data = section.get("productListingData", {})
                    if isinstance(pl_data, dict):
                        items = pl_data.get("hits", [])

        for item in items:
            if not isinstance(item, dict):
                continue
            pid = str(
                item.get("articleCode", "")
                or item.get("code", "")
                or item.get("id", "")
            )
            link = item.get("link", item.get("url", item.get("pdpUrl", "")))
            if link and not link.startswith("http"):
                link = self.BASE_URL + link

            if pid:
                products.append({
                    "product_id": pid,
                    "product_url": link or f"{self.BASE_URL}/en_{self.country}/productpage.{pid}.html",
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
        Fetch a product page and extract images + attributes.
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

        if self._photo_meta:
            self._save_photo_meta()

        return records

    def _parse_from_next_data(
        self,
        next_data: dict,
        product_id: str,
        raw_pid: str,
        product_url: str,
        category: str,
    ) -> list[ProductRecord]:
        """Extract records from __NEXT_DATA__ JSON (supports both modern aemData and legacy schemas)."""
        props = next_data.get("props", {}).get("pageProps", {})

        # Modern H&M schema: pageProps.productPageProps.aemData.productArticleDetails
        pdp_props = props.get("productPageProps", {})
        if isinstance(pdp_props, dict):
            aem_data = pdp_props.get("aemData", {})
            if isinstance(aem_data, dict):
                article_details = aem_data.get("productArticleDetails", {})
                if isinstance(article_details, dict) and article_details.get("variations"):
                    return self._parse_from_aem_details(
                        article_details, product_id, raw_pid, product_url, category
                    )

        # Legacy schema: pageProps.product or pageProps.productData
        product = props.get("product", props.get("productData", {}))
        if not isinstance(product, dict) or not product:
            return []

        name = product.get("name", "")
        description = product.get("description", "")
        full_text = f"{name} {description}"

        attrs = self._extract_hm_attributes(product)
        garment_type = normalize_garment_type(f"{name} {category}")
        is_bottom = garment_type in ("trousers", "sweatpants")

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

        article_variants = product.get("articlesList", product.get("variants", []))
        if not isinstance(article_variants, list) or not article_variants:
            article_variants = [product]

        records = []
        seen_variant_urls: set[str] = set()
        for variant in article_variants:
            if not isinstance(variant, dict):
                continue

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

            variant_count = 0
            for img in images:
                if self.max_images_per_variant and variant_count >= self.max_images_per_variant:
                    break
                img_url = ""
                if isinstance(img, dict):
                    img_url = img.get("baseUrl", img.get("url", img.get("src", img.get("image", ""))))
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
                variant_count += 1

                records.append(ProductRecord(
                    photo_id=photo_id,
                    product_id=product_id,
                    source=self.SOURCE_NAME,
                    product_url=product_url,
                    image_url=img_url,
                    scraped_type=garment_type,
                    scraped_colors=variant_colors_json,
                    scraped_neckline="unknown" if is_bottom else attrs.get("neckline", extract_neckline(full_text)),
                    scraped_collar="unknown" if is_bottom else attrs.get("collar", extract_collar(full_text)),
                    scraped_sleeve="unknown" if is_bottom else attrs.get("sleeve", extract_sleeve(full_text)),
                    scraped_pattern=attrs.get("pattern", extract_pattern(full_text)),
                    scraped_decoration=attrs.get("decoration", extract_decorations(full_text)),
                    scraped_hood="unknown" if is_bottom else attrs.get("hood", extract_hood(full_text)),
                    scraped_fit=attrs.get("fit", extract_fit(full_text)),
                    scraped_fabric=attrs.get("fabric", extract_fabric(full_text)),
                    material_composition=composition,
                ))

        return records

    @staticmethod
    def _select_diverse_images(images: list[dict[str, Any]], max_count: int) -> list[dict[str, Any]]:
        """
        Prioritize 1 DESCRIPTIVESTILLLIFE (flat-lay/product shot) + front/back LOOKBOOK shots
        so each product has clean, diverse views without redundant angles.
        """
        if not max_count or len(images) <= max_count:
            return images

        still_life = [img for img in images if isinstance(img, dict) and "STILLLIFE" in str(img.get("assetType", "")).upper()]
        lookbook = [img for img in images if isinstance(img, dict) and "LOOKBOOK" in str(img.get("assetType", "")).upper()]
        others = [img for img in images if isinstance(img, dict) and img not in still_life and img not in lookbook]

        selected: list[dict[str, Any]] = []
        if still_life:
            selected.append(still_life[0])
        for lb in lookbook:
            if len(selected) >= max_count:
                break
            selected.append(lb)
        for rem in still_life[1:] + others:
            if len(selected) >= max_count:
                break
            selected.append(rem)
        return selected

    def _parse_from_aem_details(
        self,
        article_details: dict[str, Any],
        product_id: str,
        raw_pid: str,
        product_url: str,
        category: str,
    ) -> list[ProductRecord]:
        """Extract records from modern H&M `productArticleDetails` JSON."""
        records: list[ProductRecord] = []
        base_name = str(article_details.get("productName", article_details.get("baseProductName", "")))
        variations = article_details.get("variations", {})
        if not isinstance(variations, dict) or not variations:
            return []

        target_variants: list[tuple[str, dict[str, Any]]] = []
        if raw_pid in variations and isinstance(variations[raw_pid], dict):
            target_variants.append((raw_pid, variations[raw_pid]))
        else:
            for v_code, v_data in variations.items():
                if isinstance(v_data, dict):
                    target_variants.append((str(v_code), v_data))

        seen_variant_urls: set[str] = set()

        for v_code, variant in target_variants:
            color_name = variant.get("name", variant.get("colorName", ""))
            variant_colors_json = (
                normalize_colors([str(color_name)])
                if color_name
                else "unknown"
            )

            raw_images = variant.get("images", [])
            if not isinstance(raw_images, list):
                continue

            # Include only DESCRIPTIVESTILLLIFE (flat-lay product-only) altText at the
            # variant level so all photos of the product share identical product attributes
            # without contamination from LOOKBOOK model outfit descriptions.
            still_life_alts = [
                str(img.get("altText", ""))
                for img in raw_images
                if isinstance(img, dict) and "STILLLIFE" in str(img.get("assetType", "")).upper()
            ]
            still_life_text = " ".join(still_life_alts)

            desc = str(variant.get("description", ""))
            detailed = variant.get("detailedDescriptions", [])
            if isinstance(detailed, list):
                desc += " " + " ".join(str(d) for d in detailed)

            prod_attrs = variant.get("productAttributes", {})
            attr_str = json.dumps(prod_attrs) if isinstance(prod_attrs, (dict, list)) else str(prod_attrs)
            full_text = f"{base_name} {desc} {attr_str} {still_life_text}"

            garment_type = normalize_garment_type(f"{base_name} {category}")
            is_bottom = garment_type in ("trousers", "sweatpants")

            comp_list = variant.get("compositions", [])
            comp_text = " ".join(str(c) for c in comp_list) if isinstance(comp_list, list) else str(comp_list)
            comp_text += " " + str(variant.get("composition", ""))
            composition = extract_composition(comp_text) if comp_text.strip() else "unknown"

            # Extract product-level attributes strictly from the product's own text
            # so all photos of the same product have consistent scraped attributes.
            neckline = "unknown" if is_bottom else extract_neckline(full_text)
            collar = "unknown" if is_bottom else extract_collar(full_text)
            hood = "unknown" if is_bottom else extract_hood(full_text)
            if not is_bottom and hood == "unknown" and garment_type in ("tshirt", "shirt", "sweater"):
                hood = "absent"
            elif not is_bottom and hood == "unknown" and garment_type == "sweatshirt" and neckline != "unknown":
                hood = "absent"

            if not is_bottom and collar == "unknown" and (
                neckline in ("round_crew", "v", "scoop_u", "square", "boat") or hood == "present"
            ):
                collar = "collarless"

            sleeve = "unknown" if is_bottom else extract_sleeve(full_text)

            pattern = extract_pattern(full_text)
            if pattern == "unknown" and not re.search(r"\b(stripe|striped|check|checked|plaid|floral|print|patterned|dot|polka)\b", full_text.lower()):
                pattern = "solid"

            decoration = extract_decorations(full_text)
            fit = extract_fit(full_text)
            fabric = extract_fabric(full_text)
            if fabric == "unknown":
                if garment_type == "sweatshirt" or garment_type == "sweatpants":
                    fabric = "fleece_fuzzy" if "fleece" in full_text.lower() or "sweat" in full_text.lower() else "smooth"
                elif garment_type == "sweater":
                    fabric = "knitted"
                elif garment_type in ("tshirt", "shirt"):
                    fabric = "smooth"

            selected_images = self._select_diverse_images(raw_images, self.max_images_per_variant)

            for img in selected_images:
                if not isinstance(img, dict):
                    continue
                img_url = img.get("baseUrl") or img.get("image") or img.get("url") or ""
                if not img_url or not isinstance(img_url, str):
                    continue

                if img_url.startswith("//"):
                    img_url = "https:" + img_url
                elif not img_url.startswith("http"):
                    img_url = "https://image.hm.com" + img_url

                img_url = self._ensure_high_res(img_url)

                identity_key = f"{v_code}:{self.canonicalize_image_key(img_url)}"
                if identity_key in seen_variant_urls:
                    continue
                seen_variant_urls.add(identity_key)

                photo_id = self.make_photo_id(self.SOURCE_NAME, raw_pid, identity_key)

                # Store per-photo assetType & altText metadata for visual label prefilling
                self._photo_meta[photo_id] = {
                    "assetType": str(img.get("assetType", "")),
                    "altText": str(img.get("altText", "")),
                }

                records.append(ProductRecord(
                    photo_id=photo_id,
                    product_id=product_id,
                    source=self.SOURCE_NAME,
                    product_url=product_url,
                    image_url=img_url,
                    scraped_type=garment_type,
                    scraped_colors=variant_colors_json,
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
            for img in soup.select("img[src*='hm.com'], img[data-src*='hm.com']"):
                src = img.get("data-src") or img.get("src", "")
                if src:
                    images.append(src)

        garment_type = normalize_garment_type(f"{name} {category}")
        is_bottom = garment_type in ("trousers", "sweatpants")

        comp_text = ""
        for el in soup.select(".product-detail-info, .composition, [class*='material']"):
            comp_text += " " + el.get_text()
        composition = extract_composition(comp_text) if comp_text.strip() else "unknown"

        color = ld_data.get("color", "")
        color_str = normalize_colors([str(color)]) if color else "unknown"

        seen_html_urls: set[str] = set()
        for img_url in images[: self.max_images_per_variant]:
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
                scraped_neckline="unknown" if is_bottom else extract_neckline(full_text),
                scraped_collar="unknown" if is_bottom else extract_collar(full_text),
                scraped_sleeve="unknown" if is_bottom else extract_sleeve(full_text),
                scraped_pattern=extract_pattern(full_text),
                scraped_decoration=extract_decorations(full_text),
                scraped_hood="unknown" if is_bottom else extract_hood(full_text),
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
