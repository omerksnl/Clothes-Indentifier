"""
Prefill feature annotations from collected product data.

Implements Step 3 of the Data Workflow in docs/data_spec.md:
- Maps scraped_* columns to target feature names
- Initializes coords="null" and status="unreviewed"
- Expands scraped_colors into unreviewed color seed objects:
  {"source_name": "<color>", "priority": "unknown", "rgb": "unknown"}
- Preserves multi-region annotations and verified/reviewed features on re-runs
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from .base_scraper import PROJECT_ROOT, ProductRecord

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

    Rules to protect manual annotations and multi-region rows:
    1. All existing rows in the CSV (including multiple regions with different
       `coords` for the same photo_id + feature, and any reviewed/verified rows)
       are preserved intact without collapsing.
    2. If a `(photo_id, feature)` pair already exists in the file (e.g. a human
       verified `hood=absent` or drew two `sleeve_length=short` regions), prefill
       does NOT insert a conflicting or duplicate unreviewed row for that
       `(photo_id, feature)`.
    3. New prefilled rows are only added for `(photo_id, feature)` pairs that do
       not yet exist in the file.
    """
    outpath = Path(output_path)
    if not outpath.is_absolute():
        outpath = PROJECT_ROOT / outpath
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

    # Track which (photo_id, feature) pairs already exist in the saved table
    existing_photo_features: set[tuple[str, str]] = {
        (r.get("photo_id", ""), r.get("feature", ""))
        for r in existing_rows
        if r.get("photo_id") and r.get("feature")
    }

    # Also deduplicate incoming new rows by full tuple (photo_id, feature, label, coords)
    # so multiple distinct color seeds or regions within the same new batch are kept,
    # while exact duplicates in the same batch are avoided.
    merged: list[dict[str, str]] = list(existing_rows)
    seen_new_exact: set[tuple[str, str, str, str]] = {
        (
            r.get("photo_id", ""),
            r.get("feature", ""),
            r.get("label", ""),
            r.get("coords", "null"),
        )
        for r in existing_rows
    }

    for row in label_rows:
        pf_key = (row.photo_id, row.feature)
        if pf_key in existing_photo_features:
            # Do not re-open or add conflicting unreviewed rows for an already-present feature
            continue

        exact_key = (row.photo_id, row.feature, row.label, row.coords)
        if exact_key not in seen_new_exact:
            seen_new_exact.add(exact_key)
            merged.append(asdict(row))

    with open(outpath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=LABEL_COLUMNS)
        writer.writeheader()
        for r in merged:
            writer.writerow(r)

    return outpath
