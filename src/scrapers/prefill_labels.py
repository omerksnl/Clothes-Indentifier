"""
Prefill feature annotations from collected product data.

Implements Step 3 of the Data Workflow in docs/data_spec.md:
- Maps scraped_* columns to target feature names
- Initializes coords="null" and status="unreviewed"
- Expands scraped_colors into unreviewed color seed objects:
  {"source_name": "<color>", "priority": "unknown", "rgb": "unknown"}
- Merges with existing annotations without overwriting previous runs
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

        # 3. Color seed rows (only the color(s) specific to this photo's variant)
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
    """
    Save prefilled LabelRows to a CSV file.
    Merges with existing file rows instead of overwriting.
    """
    outpath = Path(output_path)
    outpath.parent.mkdir(parents=True, exist_ok=True)

    existing_rows: list[dict[str, str]] = []
    if outpath.exists() and outpath.stat().st_size > 0:
        try:
            with open(outpath, "r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    existing_rows.append(row)
        except Exception:
            existing_rows = []

    # Map existing rows by (photo_id, feature, label) to avoid duplicate rows
    # while allowing multiple color rows per photo
    row_map = {
        (r.get("photo_id", ""), r.get("feature", ""), r.get("label", "")): r
        for r in existing_rows
    }

    for row in label_rows:
        key = (row.photo_id, row.feature, row.label)
        if key not in row_map:
            row_map[key] = asdict(row)

    merged = list(row_map.values())

    with open(outpath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=LABEL_COLUMNS)
        writer.writeheader()
        for r in merged:
            writer.writerow(r)

    return outpath
