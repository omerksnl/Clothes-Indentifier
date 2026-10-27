"""
Command-line entry point for running CS423 clothing scrapers.

Usage examples:
    # Run Zara with 25 women's + 25 men's trousers
    python -m src.scrapers --source zara --prefill-labels

    # Run Zara metadata only (no image downloads)
    python -m src.scrapers --source zara --no-images

    # Run all scrapers with their source-specific limits and prefill annotation CSVs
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
from .hm_browser import HMVerificationRequired
from .scraper_zara import ZaraScraper
from .zara_pilot import ZaraAccessDenied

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
        '--allow-partial', action='store_true',
        help='Continue to the other category if the catalog has fewer eligible products than requested',
    )
    parser.add_argument(
        "--source",
        choices=["zara", "hm", "bershka", "all"],
        default="zara",
        help="Retailer to scrape (default: zara)",
    )
    parser.add_argument(
        '--garment-type', choices=['trousers', 'tshirt', 'shirt', 'sweatpants', 'sweater', 'sweatshirt'], default='trousers',
        help='Zara pilot garment category (default: trousers)',
    )
    parser.add_argument(
        "--max-products",
        type=int,
        default=None,
        help=f"Product limit (Zara: even limit, default 50; H&M cap 50; Bershka default {DEFAULT_MAX_PRODUCTS})",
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
        kwargs = {'proxy_url': args.proxy}
        if src_name == 'zara':
            kwargs['garment_type'] = args.garment_type
            kwargs['prefill_labels'] = args.prefill_labels
            kwargs['allow_partial'] = args.allow_partial
        scraper = scraper_cls(**kwargs)
        try:
            records = scraper.run(
                download_images=not args.no_images,
                max_products=args.max_products if args.max_products is not None else (50 if src_name in {'hm', 'zara'} else DEFAULT_MAX_PRODUCTS),
            )
        except (HMVerificationRequired, ZaraAccessDenied) as exc:
            logging.error('%s', exc)
            raise SystemExit(2) from None

        if args.prefill_labels and records and src_name != 'zara':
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
