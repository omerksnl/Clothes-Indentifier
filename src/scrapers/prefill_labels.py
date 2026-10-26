"""
Prefill feature annotations from collected product data.

Implements Step 3 of the Data Workflow in docs/data_spec.md:
- Maps scraped_* columns to target feature names
- Initializes coords="null" and status="unreviewed"
- Expands scraped_colors into unreviewed color seed objects:
  {"source_name": "<color>", "priority": "unknown", "rgb": "unknown"}
- Preserves multi-region annotations and verified/reviewed features on re-runs,
  while allowing unreviewed `unknown` placeholders to be upgraded when a known
  value becomes available.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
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


def _is_unreviewed_unknown_only(rows: list[dict[str, str]]) -> bool:
    """
    Return True if and only if all existing rows for a (photo_id, feature) pair
    are unreviewed placeholders with label="unknown" and coords="null".
    """
    if not rows:
        return False
    for r in rows:
        status = (r.get("status") or "unreviewed").strip()
        coords = (r.get("coords") or "null").strip()
        label = (r.get("label") or "unknown").strip()
        if status != "unreviewed" or coords != "null" or label != "unknown":
            return False
    return True


def save_prefilled_labels(label_rows: list[LabelRow], output_path: Path | str) -> Path:
    """
    Save prefilled LabelRows to a CSV file.

    Rules to protect manual annotations, multi-region rows, and allow upgrading
    unreviewed unknowns:
    1. All existing rows with multiple regions (`coords`) or reviewed statuses
       (`verified`, `ai_checked`, `needs_review`, `rejected`) are preserved intact.
    2. If an existing `(photo_id, feature)` pair is still purely an unreviewed
       placeholder (`label="unknown"`, `coords="null"`, `status="unreviewed"`)
       AND the new prefill provides a known value (`label != "unknown"`), the
       placeholder is upgraded in-place with the new unreviewed row(s).
    3. If an existing `(photo_id, feature)` pair already has a reviewed status or
       a non-unknown label, prefill does NOT add conflicting rows.
    4. Any brand-new `(photo_id, feature)` pair not yet in the file is appended.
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
                if not reader.fieldnames or not {"photo_id", "feature", "label"}.issubset(set(reader.fieldnames)):
                    raise ValueError(
                        f"Existing label CSV {outpath} has invalid headers: {reader.fieldnames}"
                    )
                for row in reader:
                    existing_rows.append(row)
        except Exception as e:
            # Never swallow read errors and overwrite an existing label file!
            raise RuntimeError(
                f"Aborting save_prefilled_labels: failed to read existing CSV {outpath} ({e}). File left untouched."
            ) from e

    # Group incoming new rows by (photo_id, feature), deduplicating exact tuples
    incoming_by_pf: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    seen_incoming_exact: set[tuple[str, str, str, str]] = set()
    for row in label_rows:
        exact_key = (row.photo_id, row.feature, row.label, row.coords)
        if exact_key not in seen_incoming_exact:
            seen_incoming_exact.add(exact_key)
            incoming_by_pf[(row.photo_id, row.feature)].append(asdict(row))

    # Group existing rows by (photo_id, feature) to inspect their state
    existing_by_pf: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for r in existing_rows:
        pf = (r.get("photo_id", ""), r.get("feature", ""))
        if pf[0] and pf[1]:
            existing_by_pf[pf].append(r)

    # Determine which existing (photo_id, feature) placeholders should be upgraded
    upgraded_pfs: set[tuple[str, str]] = set()
    for pf, old_group in existing_by_pf.items():
        if _is_unreviewed_unknown_only(old_group) and pf in incoming_by_pf:
            new_group = incoming_by_pf[pf]
            # Upgrade if at least one incoming row has a known (non-unknown) label
            if any((nr.get("label") or "unknown").strip() != "unknown" for nr in new_group):
                upgraded_pfs.add(pf)

    # Build merged list preserving order:
    # - Keep existing rows unless their (photo_id, feature) is being upgraded
    # - Where upgraded, replace in-place at the first occurrence
    merged: list[dict[str, str]] = []
    inserted_upgrades: set[tuple[str, str]] = set()

    for r in existing_rows:
        pf = (r.get("photo_id", ""), r.get("feature", ""))
        if pf in upgraded_pfs:
            if pf not in inserted_upgrades:
                merged.extend(incoming_by_pf[pf])
                inserted_upgrades.add(pf)
            continue
        merged.append(r)

    # Append brand-new (photo_id, feature) groups that did not exist in the file
    for pf, new_group in incoming_by_pf.items():
        if pf not in existing_by_pf:
            merged.extend(new_group)

    with open(outpath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=LABEL_COLUMNS)
        writer.writeheader()
        for r in merged:
            writer.writerow(r)

    return outpath
