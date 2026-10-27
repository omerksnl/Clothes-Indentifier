"""Prefill source attributes while preserving manual annotation edits.

For Zara and H&M, regions, RGB colors, view and presentation remain manual.
Source values start as unreviewed seeds with null coordinates. Legacy visual
helpers are retained for other retailers and are not used for the Zara pilot.
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np
from PIL import Image

from .base_scraper import PROJECT_ROOT, ProductRecord
from .io_utils import atomic_csv, atomic_json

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
    "scraped_leg_shape": "leg_shape",
}

UPPER_BODY_ONLY_FEATURES = {"neckline_shape", "collar_shape", "sleeve_length", "hood"}
BOTTOM_GARMENT_TYPES = {"trousers", "sweatpants"}


@dataclass
class LabelRow:
    """One row of the feature annotations table."""
    photo_id: str
    feature: str
    label: str
    coords: str = "null"
    status: str = "unreviewed"


def _load_photo_metadata() -> dict[str, dict[str, str]]:
    meta_path = PROJECT_ROOT / "data" / "interim" / "photo_metadata.json"
    if meta_path.exists():
        try:
            return json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _infer_view_and_presentation(
    meta: dict[str, str], fg_bbox: tuple[int, int, int, int] | None
) -> tuple[str, str]:
    """
    Infer `image_view` (front/back/side) and `presentation` (flat_lay/hanger/model)
    from image metadata (`assetType`, `altText`) and foreground geometry.
    """
    asset_type = str(meta.get("assetType", "")).upper()
    alt_text = str(meta.get("altText", "")).lower()

    # 1. Presentation
    presentation = "unknown"
    if "STILLLIFE" in asset_type or "FLAT" in asset_type:
        presentation = "flat_lay"
    elif "LOOKBOOK" in asset_type or re.search(r"\b(model|worn\s+by|wearing|stands?|standing|posing)\b", alt_text):
        presentation = "model"
    elif fg_bbox is not None:
        # Heuristic fallback when metadata is absent: studio flat-lay garments are
        # centered vertically with background margin at top and bottom
        _, gy, _, gh = fg_bbox
        if gy >= 5 and (gy + gh) <= 95:
            presentation = "flat_lay"
        else:
            presentation = "model"

    # 2. Image View
    image_view = "unknown"
    if re.search(r"\b(from\s+the\s+back|back\s+view|shown\s+from\s+the\s+back|rear\s+view)\b", alt_text):
        image_view = "back"
    elif re.search(r"\b(in\s+profile|side\s+view|from\s+the\s+side|profile\s+view)\b", alt_text):
        image_view = "side"
    elif re.search(r"\b(from\s+the\s+front|front\s+of|front\s+view)\b", alt_text) or presentation == "flat_lay":
        image_view = "front"
    elif presentation == "model" and (alt_text or fg_bbox is not None):
        image_view = "front"

    return image_view, presentation


def _analyze_image_pixels(
    image_path: str,
) -> tuple[
    tuple[int, int, int, int] | None,
    list[tuple[list[int], tuple[int, int]]],
]:
    """
    Open the local image and compute:
    1. Foreground garment bounding box `(x_pct, y_pct, w_pct, h_pct)` in integer % (0..100)
    2. Dominant garment colors `[( [R, G, B], (point_x_pct, point_y_pct) ), ...]`
       ordered by area coverage within the garment foreground mask.
    """
    if not image_path or image_path == "unknown":
        return None, []

    p = Path(image_path)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    if not p.exists():
        return None, []

    try:
        with Image.open(p) as img:
            rgb_img = img.convert("RGB")
            # Downsample for fast, deterministic analysis
            small = rgb_img.resize((200, 300), Image.Resampling.BILINEAR)
            arr = np.asarray(small, dtype=np.float32)
    except Exception:
        return None, []

    h, w, _ = arr.shape

    # Estimate studio background color from the four corners (10x10 patches)
    corners = np.concatenate(
        [
            arr[:10, :10].reshape(-1, 3),
            arr[:10, -10:].reshape(-1, 3),
            arr[-10:, :10].reshape(-1, 3),
            arr[-10:, -10:].reshape(-1, 3),
        ],
        axis=0,
    )
    bg_color = np.median(corners, axis=0)

    # Foreground mask: pixels significantly different from the studio background
    dist_bg = np.linalg.norm(arr - bg_color, axis=2)
    fg_mask = dist_bg > 18.0

    # If the garment is very similar in color to the studio background (e.g. white/cream shirt
    # on a light background), relax threshold or use central garment window
    if np.mean(fg_mask) < 0.05:
        fg_mask = dist_bg > 8.0

    ys, xs = np.where(fg_mask)
    if len(xs) < 50:
        # Fallback to central garment region
        fg_bbox = (20, 15, 60, 70)
    else:
        x_min, x_max = int(np.percentile(xs, 2)), int(np.percentile(xs, 98))
        y_min, y_max = int(np.percentile(ys, 2)), int(np.percentile(ys, 98))
        bx = max(0, min(95, round(x_min * 100 / w)))
        by = max(0, min(95, round(y_min * 100 / h)))
        bw = max(5, min(100 - bx, round((x_max - x_min) * 100 / w)))
        bh = max(5, min(100 - by, round((y_max - y_min) * 100 / h)))
        fg_bbox = (bx, by, bw, bh)

    # Focus color sampling on the core garment zone (excluding head/feet/edges)
    cy0, cy1 = int(h * 0.25), int(h * 0.72)
    cx0, cx1 = int(w * 0.28), int(w * 0.72)
    core_mask = np.zeros((h, w), dtype=bool)
    core_mask[cy0:cy1, cx0:cx1] = True

    sample_mask = fg_mask & core_mask
    if np.sum(sample_mask) < 30:
        sample_mask = core_mask

    s_ys, s_xs = np.where(sample_mask)
    pixels = arr[s_ys, s_xs]  # shape (N, 3)

    if len(pixels) == 0:
        return fg_bbox, []

    # Quantize into coarse color bins (step=32) to find dominant shade clusters,
    # then merge similar clusters (Euclidean distance < 45)
    bins = (pixels // 32).astype(np.int32)
    unique_bins, inverse, counts = np.unique(
        bins, axis=0, return_inverse=True, return_counts=True
    )
    order = np.argsort(-counts)

    clusters: list[dict[str, Any]] = []
    total_pts = len(pixels)

    for idx in order:
        member_indices = np.where(inverse == idx)[0]
        cluster_pixels = pixels[member_indices]
        mean_rgb = np.mean(cluster_pixels, axis=0)
        count = len(member_indices)

        # Try merging with an existing close cluster
        merged = False
        for c in clusters:
            if np.linalg.norm(mean_rgb - c["sum_rgb"] / c["count"]) < 48.0:
                c["sum_rgb"] += mean_rgb * count
                c["count"] += count
                c["indices"].extend(member_indices.tolist())
                merged = True
                break
        if not merged:
            clusters.append(
                {
                    "sum_rgb": mean_rgb * count,
                    "count": count,
                    "indices": member_indices.tolist(),
                }
            )

    clusters.sort(key=lambda c: -c["count"])

    dominant_colors: list[tuple[list[int], tuple[int, int]]] = []
    for c in clusters[:3]:
        share = c["count"] / total_pts
        # Keep primary color always; keep secondary/tertiary only if they cover >= 18%
        if dominant_colors and share < 0.18:
            break
        center_rgb = c["sum_rgb"] / c["count"]
        rgb_int = [
            int(np.clip(round(center_rgb[0]), 0, 255)),
            int(np.clip(round(center_rgb[1]), 0, 255)),
            int(np.clip(round(center_rgb[2]), 0, 255)),
        ]
        # Find the actual pixel in this cluster closest to the cluster center RGB
        idxs = np.array(c["indices"])
        c_pixels = pixels[idxs]
        dists = np.linalg.norm(c_pixels - center_rgb, axis=1)
        best_local = idxs[int(np.argmin(dists))]
        py = int(np.clip(round(s_ys[best_local] * 100 / h), 1, 99))
        px = int(np.clip(round(s_xs[best_local] * 100 / w), 1, 99))
        dominant_colors.append((rgb_int, (px, py)))

    return fg_bbox, dominant_colors


def _make_rect_coords(x: int, y: int, w: int, h: int) -> str:
    """Format a validated rectangle geometry JSON string within 0..100 bounds."""
    cx = max(0, min(98, int(x)))
    cy = max(0, min(98, int(y)))
    cw = max(2, min(100 - cx, int(w)))
    ch = max(2, min(100 - cy, int(h)))
    return json.dumps({"type": "rectangle", "bbox": [cx, cy, cw, ch]})


def _compute_feature_region(
    feature_name: str,
    label_val: str,
    fg_bbox: tuple[int, int, int, int] | None,
) -> str:
    """
    Compute bounding-box region JSON for regional visual features when visible,
    or return `"null"` for photo-level / absent / collarless / none / unknown /
    not_visible / not_applicable labels per docs/data_spec.md.
    """
    if not fg_bbox:
        return "null"

    # Photo-level or non-regional values ALWAYS have coords="null"
    if label_val in (
        "unknown",
        "not_visible",
        "not_applicable",
        "absent",
        "collarless",
        "none",
        '["none"]',
    ):
        return "null"

    if feature_name in (
        "garment_type",
        "image_view",
        "presentation",
        "fit",
        "pattern",
        "material_composition",
    ):
        return "null"

    gx, gy, gw, gh = fg_bbox

    if feature_name == "fabric_appearance":
        # Central representative fabric texture patch on the garment body
        fx = gx + int(gw * 0.30)
        fy = gy + int(gh * 0.35)
        fw = max(12, int(gw * 0.40))
        fh = max(12, int(gh * 0.30))
        return _make_rect_coords(fx, fy, fw, fh)

    if feature_name in ("neckline_shape", "collar_shape"):
        # Upper-center neckline/collar region
        nx = gx + int(gw * 0.28)
        ny = gy + int(gh * 0.04)
        nw = max(10, int(gw * 0.44))
        nh = max(8, int(gh * 0.18))
        return _make_rect_coords(nx, ny, nw, nh)

    if feature_name == "hood" and label_val == "present":
        hx = gx + int(gw * 0.25)
        hy = max(0, gy - int(gh * 0.02))
        hw = max(14, int(gw * 0.50))
        hh = max(12, int(gh * 0.22))
        return _make_rect_coords(hx, hy, hw, hh)

    if feature_name == "decoration":
        dx = gx + int(gw * 0.25)
        dy = gy + int(gh * 0.22)
        dw = max(15, int(gw * 0.50))
        dh = max(15, int(gh * 0.35))
        return _make_rect_coords(dx, dy, dw, dh)

    return "null"


def prefill_labels_from_records(records: Iterable[ProductRecord]) -> list[LabelRow]:
    """
    Convert scraped ProductRecords into feature annotation LabelRows, enriched
    with visual analysis (`image_view`, `presentation`, `not_applicable` handling,
    dominant RGB color + sample point `coords`, and regional bounding boxes).
    """
    label_rows: list[LabelRow] = []
    photo_meta_map = _load_photo_metadata()
    issues_path = PROJECT_ROOT / 'data/interim/label_review_issues.json'
    review_issues = json.loads(issues_path.read_text(encoding='utf-8')) if issues_path.exists() else {}

    for rec in records:
        is_bottom = rec.scraped_type in BOTTOM_GARMENT_TYPES
        meta = photo_meta_map.get(rec.photo_id, {})
        manual_regions = rec.source in {"hm", "zara"}
        if manual_regions:
            fg_bbox, dominant_colors = None, []
            image_view, presentation = "unknown", "unknown"
        else:
            fg_bbox, dominant_colors = _analyze_image_pixels(rec.image_path)
            image_view, presentation = _infer_view_and_presentation(meta, fg_bbox)

        # 1. Mapped features from scrape record
        for scrape_field, feature_name in SCRAPE_TO_FEATURE_MAP.items():
            val = getattr(rec, scrape_field, "unknown")
            needs_review = feature_name in review_issues.get(rec.photo_id, {})
            if needs_review:
                val = 'unknown'
            if feature_name == 'leg_shape' and rec.scraped_type in {'tshirt', 'shirt', 'sweater', 'sweatshirt'}:
                val = 'not_applicable'

            # Rule: Upper-body features on bottom garments (trousers/sweatpants) -> not_applicable
            if is_bottom and feature_name in UPPER_BODY_ONLY_FEATURES:
                label_rows.append(
                    LabelRow(
                        photo_id=rec.photo_id,
                        feature=feature_name,
                        label="not_applicable",
                        coords="null",
                        status="unreviewed" if manual_regions else "ai_checked",
                    )
                )
                continue

            # Rule: On back views, front neckline is not_visible
            if feature_name == "neckline_shape" and image_view == "back":
                label_rows.append(
                    LabelRow(
                        photo_id=rec.photo_id,
                        feature=feature_name,
                        label="not_visible",
                        coords="null",
                        status="ai_checked",
                    )
                )
                continue

            # Visual inference when image pixels or photo metadata are available
            has_visual = not manual_regions and ((fg_bbox is not None) or bool(meta))

            if has_visual and feature_name == "neckline_shape" and val == "unknown":
                if rec.scraped_hood == "present":
                    val = "not_visible"
                elif rec.scraped_collar in ("shirt_collar", "polo_collar", "stand_collar"):
                    val = "other"

            # Decoration: if scraped_decoration is unknown on a solid/plain garment
            # with no graphic/print keywords in metadata, set to "none" (ai_checked)
            if has_visual and feature_name == "decoration" and val == "unknown":
                alt_lower = str(meta.get("altText", "")).lower()
                if not re.search(r"\b(print|printed|graphic|logo|text|motif|embroider|floral|lettering)\b", alt_lower):
                    val = "none"

            # Sleeve length: if known and visible, create left and right sleeve regions
            if feature_name == "sleeve_length" and val not in ("unknown", "not_visible", "not_applicable", "sleeveless") and fg_bbox is not None:
                gx, gy, gw, gh = fg_bbox
                sy = gy + int(gh * 0.12)
                sh = max(12, int(gh * 0.42))
                sw = max(8, int(gw * 0.22))
                left_coords = _make_rect_coords(gx, sy, sw, sh)
                right_coords = _make_rect_coords(gx + gw - sw, sy, sw, sh)
                label_rows.append(
                    LabelRow(
                        photo_id=rec.photo_id,
                        feature="sleeve_length",
                        label=val,
                        coords=left_coords,
                        status="ai_checked",
                    )
                )
                label_rows.append(
                    LabelRow(
                        photo_id=rec.photo_id,
                        feature="sleeve_length",
                        label=val,
                        coords=right_coords,
                        status="ai_checked",
                    )
                )
                continue

            coords_str = _compute_feature_region(feature_name, val, fg_bbox)
            row_status = "ai_checked" if val != "unknown" and not manual_regions else "unreviewed"
            if needs_review:
                row_status = 'needs_review'
            label_rows.append(
                LabelRow(
                    photo_id=rec.photo_id,
                    feature=feature_name,
                    label=val,
                    coords=coords_str,
                    status=row_status,
                )
            )

        # 2. Photo-level visual features: image_view & presentation
        label_rows.append(
            LabelRow(
                photo_id=rec.photo_id,
                feature="image_view",
                label=image_view,
                coords="null",
                status="ai_checked" if image_view != "unknown" else "unreviewed",
            )
        )
        label_rows.append(
            LabelRow(
                photo_id=rec.photo_id,
                feature="presentation",
                label=presentation,
                coords="null",
                status="ai_checked" if presentation != "unknown" else "unreviewed",
            )
        )

        # 3. Color rows: if image was analyzed, emit measured RGB + priority + sample point;
        # otherwise fall back to source color name seed.
        if dominant_colors:
            for priority_idx, (rgb_list, (px, py)) in enumerate(dominant_colors, start=1):
                color_label = json.dumps({"priority": priority_idx, "rgb": rgb_list})
                point_coords = json.dumps({"type": "point", "point": [px, py]})
                label_rows.append(
                    LabelRow(
                        photo_id=rec.photo_id,
                        feature="color",
                        label=color_label,
                        coords=point_coords,
                        status="ai_checked",
                    )
                )
        elif rec.scraped_colors and rec.scraped_colors != "unknown":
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


def _is_unreviewed_placeholder(rows: list[dict[str, str]]) -> bool:
    """
    Return True if all existing rows for a (photo_id, feature) pair are still
    unreviewed (`status="unreviewed"`) and have no human-verified status.
    """
    if not rows:
        return False
    for r in rows:
        status = (r.get("status") or "unreviewed").strip()
        if status in ("verified", "needs_review", "rejected"):
            return False
        coords = (r.get("coords") or "null").strip()
        label = (r.get("label") or "unknown").strip()
        # Do not overwrite existing multi-region unreviewed annotations that already have coords
        if status == "unreviewed" and coords != "null" and len(rows) > 1:
            return False
        if status not in ("unreviewed", "ai_checked"):
            return False
        if status == "unreviewed" and label != "unknown" and '"rgb": "unknown"' not in label:
            return False
    return True


def save_prefilled_labels(label_rows: list[LabelRow], output_path: Path | str) -> Path:
    """
    Save prefilled LabelRows to a CSV file.

    Rules to protect manual annotations, multi-region rows, and allow upgrading
    unreviewed unknowns:
    1. If reading an existing non-empty CSV fails, raise an error immediately and
       never overwrite the file.
    2. All existing rows with `verified`/`needs_review`/`rejected` status or
       multi-region `coords` are preserved intact.
    3. Existing `(photo_id, feature)` rows that are still `unreviewed` with
       `label="unknown"` (or unmeasured color seeds) are upgraded in-place when
       a known/measured value is provided.
    4. Any brand-new `(photo_id, feature)` pair not yet in the file is appended.
    """
    outpath = Path(output_path)
    if not outpath.is_absolute():
        outpath = PROJECT_ROOT / outpath
    outpath.parent.mkdir(parents=True, exist_ok=True)
    seed_path = outpath.with_suffix('.prefill.json')
    previous_seeds = json.loads(seed_path.read_text(encoding='utf-8')) if seed_path.exists() else {}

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
        seed_key = json.dumps(pf)
        source_owned = (pf[1] in SCRAPE_TO_FEATURE_MAP.values() and len(old_group) == 1
                        and old_group[0].get('status') in {'unreviewed', 'ai_checked'}
                        and (old_group[0].get('coords') or 'null') == 'null'
                        and previous_seeds.get(seed_key) == old_group[0].get('label'))
        # Composition is source metadata, not a drawn visual annotation. Refresh
        # unreviewed metadata when the source changes, preserving human review.
        source_metadata = pf[1] == 'material_composition' and len(old_group) == 1 and all(
            r.get('status') in {'unreviewed', 'ai_checked'} and (r.get('coords') or 'null') == 'null'
            for r in old_group)
        if (_is_unreviewed_placeholder(old_group) or source_metadata or source_owned) and pf in incoming_by_pf:
            new_group = incoming_by_pf[pf]
            if source_owned or any(nr.get('status') == 'needs_review' for nr in new_group) or any((nr.get("label") or "unknown").strip() != "unknown" for nr in new_group):
                upgraded_pfs.add(pf)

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

    for pf, new_group in incoming_by_pf.items():
        if pf not in existing_by_pf:
            merged.extend(new_group)

    atomic_csv(outpath, LABEL_COLUMNS, merged)
    # Track only untouched source seeds. A user's changed value, status or region
    # prevents future source refresh from overwriting their annotation.
    merged_by_pf = defaultdict(list)
    for row in merged:
        merged_by_pf[(row['photo_id'], row['feature'])].append(row)
    for pf, incoming in incoming_by_pf.items():
        saved = merged_by_pf[pf]
        if (pf[1] in SCRAPE_TO_FEATURE_MAP.values() and len(incoming) == len(saved) == 1
                and saved[0]['status'] in {'unreviewed', 'ai_checked'}
                and saved[0]['coords'] == 'null' and saved[0]['label'] == incoming[0]['label']):
            previous_seeds[json.dumps(pf)] = incoming[0]['label']
    atomic_json(seed_path, previous_seeds)

    return outpath
