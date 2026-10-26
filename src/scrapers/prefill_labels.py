"""
Prefill feature annotations from collected product data.

Implements Step 3 of the Data Workflow in docs/data_spec.md:
- Maps scraped_* columns to target feature names
- Initializes coords="null" and status="unreviewed"
- Expands scraped_colors into unreviewed color seed objects:
  {"source_name": "<color>", "priority": "unknown", "rgb": "unknown"}
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from .base_scraper import ProductRecord

LABEL_COLUMNS = ["photo_id", "feature", "label", "coords", "status"]

# Mapping from ProductRecord field name to target feature name in the label table
SCRAPE_TO_FEATURE_MAP = {
    "scraped_type": "garment_type",
    "scraped_neckline": "neckline_shape",
    "scraped_collar": "collar_shape",
    "scraped_sleeve": "sleeve_length",
    "scraped_pattern": "pattern",
    "scraped_decoration": "decoration",
    "scraped_hood": "hood",
    "scraped_fit": "fit",
    "scraped_fabric": "fabric_appearance",
    "material_composition": "material_composition",
}


@dataclass
class LabelRow:
    """One row of the feature annotations table."""
    photo_id: str
    feature: str
    label: str
    coords: str = "null"
    status: str = "unreviewed"


def prefill_labels_from_records(records: Iterable[ProductRecord]) -> list[LabelRow]:
    """
    Convert scraped ProductRecords into initial unreviewed LabelRows.
    """
    label_rows: list[LabelRow] = []

    for rec in records:
        # 1. Direct mapped features
        for scrape_field, feature_name in SCRAPE_TO_FEATURE_MAP.items():
            val = getattr(rec, scrape_field, "unknown")
            label_rows.append(
                LabelRow(
                    photo_id=rec.photo_id,
                    feature=feature_name,
                    label=val,
                    coords="null",
                    status="unreviewed",
                )
            )

        # 2. Manual photo-level features (start as unknown/unreviewed)
        for manual_feature in ("image_view", "presentation"):
            label_rows.append(
                LabelRow(
                    photo_id=rec.photo_id,
                    feature=manual_feature,
                    label="unknown",
                    coords="null",
                    status="unreviewed",
                )
            )

        # 3. Color seed rows
        if rec.scraped_colors and rec.scraped_colors != "unknown":
            try:
                colors = json.loads(rec.scraped_colors)
                if isinstance(colors, list) and colors:
                    for color_name in colors:
                        seed_obj = json.dumps(
                            {
                                "source_name": str(color_name),
                                "priority": "unknown",
                                "rgb": "unknown",
                            }
                        )
                        label_rows.append(
                            LabelRow(
                                photo_id=rec.photo_id,
                                feature="color",
                                label=seed_obj,
                                coords="null",
                                status="unreviewed",
                            )
                        )
                else:
                    label_rows.append(
                        LabelRow(
                            photo_id=rec.photo_id,
                            feature="color",
                            label="unknown",
                            coords="null",
                            status="unreviewed",
                        )
                    )
            except json.JSONDecodeError:
                label_rows.append(
                    LabelRow(
                        photo_id=rec.photo_id,
                        feature="color",
                        label="unknown",
                        coords="null",
                        status="unreviewed",
                    )
                )
        else:
            label_rows.append(
                LabelRow(
                    photo_id=rec.photo_id,
                    feature="color",
                    label="unknown",
                    coords="null",
                    status="unreviewed",
                )
            )

    return label_rows


def save_prefilled_labels(label_rows: list[LabelRow], output_path: Path | str) -> Path:
    """Save prefilled LabelRows to a CSV file."""
    outpath = Path(output_path)
    outpath.parent.mkdir(parents=True, exist_ok=True)

    with open(outpath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=LABEL_COLUMNS)
        writer.writeheader()
        for row in label_rows:
            writer.writerow(asdict(row))

    return outpath
