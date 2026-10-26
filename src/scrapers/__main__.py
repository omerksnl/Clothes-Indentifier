"""
Command-line entry point for running CS423 clothing scrapers.

Usage examples:
    # Run H&M with default 500 product limit
    python -m src.scrapers --source hm

    # Run Zara metadata only (no image downloads) with 500 product limit
    python -m src.scrapers --source zara --no-images

    # Run all scrapers (500 products each) and generate Label Studio annotation CSVs
    python -m src.scrapers --source all --prefill-labels
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from .base_scraper import DEFAULT_MAX_PRODUCTS, PROJECT_ROOT
from .prefill_labels import prefill_labels_from_records, save_prefilled_labels
from .scraper_bershka import BershkaScraper
from .scraper_hm import HMScraper
from .scraper_zara import ZaraScraper

SCRAPER_REGISTRY = {
    "zara": ZaraScraper,
    "bershka": BershkaScraper,
    "hm": HMScraper,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="CS423 Clothing Dataset Scraper (Zara, H&M, Bershka)"
    )
    parser.add_argument(
        "--source",
        choices=["zara", "hm", "bershka", "all"],
        default="hm",
        help="Retailer to scrape (default: hm)",
    )
    parser.add_argument(
        "--max-products",
        type=int,
        default=DEFAULT_MAX_PRODUCTS,
        help=f"Maximum number of products to scrape per source (default: {DEFAULT_MAX_PRODUCTS})",
    )
    parser.add_argument(
        "--no-images",
        action="store_true",
        help="Skip downloading image files (metadata only)",
    )
    parser.add_argument(
        "--prefill-labels",
        action="store_true",
        help="Also generate prefilled feature annotation CSV in data/annotations/",
    )
    parser.add_argument(
        "--proxy",
        type=str,
        default=None,
        help="Optional proxy URL (overrides PROXY_URL env var)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity (default: INFO)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    sources = (
        list(SCRAPER_REGISTRY.keys())
        if args.source == "all"
        else [args.source]
    )

    for src_name in sources:
        scraper_cls = SCRAPER_REGISTRY[src_name]
        scraper = scraper_cls(proxy_url=args.proxy)
        records = scraper.run(
            download_images=not args.no_images,
            max_products=args.max_products,
        )

        if args.prefill_labels and records:
            label_rows = prefill_labels_from_records(records)
            out_file = PROJECT_ROOT / "data" / "annotations" / f"labels_prefilled_{src_name}.csv"
            saved_path = save_prefilled_labels(label_rows, out_file)
            canonical_labels = PROJECT_ROOT / "data" / "annotations" / "labels.csv"
            save_prefilled_labels(label_rows, canonical_labels)
            logging.info(
                "Saved prefilled label rows → %s (and %s)", saved_path, canonical_labels
            )


if __name__ == "__main__":
    main()
