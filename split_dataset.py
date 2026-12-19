#!/usr/bin/env python3
"""
split_dataset.py
================
Reorganizes a large image dataset into annotator-ready batches.

Given a source directory with class-label sub-folders (e.g. fire/, smoke/),
this script:

  1. Scans every image across all class folders.
  2. Shuffles them deterministically.
  3. Distributes them as evenly as possible among N annotators.
  4. Splits each annotator's share into fixed-size batches.
  5. Copies files (preserving metadata) into the output tree.

The original dataset is **never** modified.

Author : Auto-generated
Date   : 2026-07-06
"""

from __future__ import annotations

import logging
import math
import random
import shutil
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

from tqdm import tqdm

# ──────────────────────────────────────────────────────────────────────────────
# CONFIGURABLE VARIABLES — edit these as needed
# ──────────────────────────────────────────────────────────────────────────────

SOURCE_DIR: str = r"C:\Users\dhanu\OneDrive\Pictures\organized_dataset\organized_dataset"
OUTPUT_DIR: str = r"C:\Users\dhanu\Videos\annotation_dataset"
NUM_PEOPLE: int = 10
IMAGES_PER_SPLIT: int = 1500
RANDOM_SEED: int = 42

# ──────────────────────────────────────────────────────────────────────────────
# CONSTANTS
# ──────────────────────────────────────────────────────────────────────────────

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset(
    {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
)

# ──────────────────────────────────────────────────────────────────────────────
# LOGGING
# ──────────────────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# CORE FUNCTIONS
# ──────────────────────────────────────────────────────────────────────────────


def get_all_images(source_dir: Path) -> Tuple[List[Path], Dict[str, int]]:
    """Scan *source_dir* for images in all immediate sub-folders.

    Returns
    -------
    images : list[Path]
        Every image path found (unsorted).
    class_counts : dict[str, int]
        Mapping of class-folder name → image count.
    """
    images: List[Path] = []
    class_counts: Dict[str, int] = {}

    # Iterate over immediate sub-directories, scanning recursively within each
    subdirs = sorted(
        [d for d in source_dir.iterdir() if d.is_dir()],
        key=lambda p: p.name,
    )

    if not subdirs:
        log.error("No sub-folders found in %s", source_dir)
        sys.exit(1)

    log.info("Scanning dataset…\n")

    for subdir in subdirs:
        count = 0
        # Recursively walk all nested directories (handles images/, train/, splits, etc.)
        for entry in subdir.rglob("*"):
            if entry.is_file() and entry.suffix.lower() in SUPPORTED_EXTENSIONS:
                images.append(entry)
                count += 1
        class_counts[subdir.name] = count

    return images, class_counts


def shuffle_images(images: List[Path], seed: int) -> List[Path]:
    """Deterministically shuffle *images* in-place using *seed*.

    Returns the same list for convenience.
    """
    random.seed(seed)
    random.shuffle(images)
    return images


def distribute_images(
    images: Sequence[Path], num_people: int
) -> List[List[Path]]:
    """Split *images* among *num_people* as evenly as possible.

    The difference between any two annotators is at most one image.

    Returns
    -------
    list[list[Path]]
        Index *i* holds the image list for Person_{i+1}.
    """
    total = len(images)
    base, remainder = divmod(total, num_people)

    buckets: List[List[Path]] = []
    start = 0
    for i in range(num_people):
        size = base + (1 if i < remainder else 0)
        buckets.append(list(images[start : start + size]))
        start += size

    return buckets


def _resolve_filename(dest_dir: Path, original_name: str, seen: Dict[str, int]) -> str:
    """Return a unique filename inside *dest_dir* given *original_name*.

    If *original_name* has already been used (tracked via *seen*), append an
    incrementing suffix before the extension:

        image001.jpg → image001_1.jpg → image001_2.jpg …
    """
    stem = Path(original_name).stem
    ext = Path(original_name).suffix  # includes the dot

    key = original_name.lower()  # case-insensitive collision check
    if key not in seen:
        seen[key] = 0
        return original_name

    seen[key] += 1
    new_name = f"{stem}_{seen[key]}{ext}"
    # In the unlikely event the new name also collides, keep incrementing
    while new_name.lower() in seen:
        seen[key] += 1
        new_name = f"{stem}_{seen[key]}{ext}"
    seen[new_name.lower()] = 0
    return new_name


def copy_images(
    buckets: List[List[Path]],
    output_dir: Path,
    images_per_split: int,
) -> Tuple[int, int, List[Dict]]:
    """Copy images into the Person_X/Split_Y directory tree.

    Parameters
    ----------
    buckets : list[list[Path]]
        Per-person image lists (from :func:`distribute_images`).
    output_dir : Path
        Root output directory.
    images_per_split : int
        Maximum images per split folder.

    Returns
    -------
    copied : int
        Number of images successfully copied.
    errors : int
        Number of images that failed to copy.
    person_summaries : list[dict]
        Per-person metadata used for the final summary.
    """
    copied = 0
    errors = 0
    person_summaries: List[Dict] = []

    total_images = sum(len(b) for b in buckets)

    log.info("\nCreating folders & copying images…\n")

    with tqdm(total=total_images, desc="Copying images", unit="img") as pbar:
        for person_idx, person_images in enumerate(buckets, start=1):
            person_name = f"Person_{person_idx}"
            person_dir = output_dir / person_name

            num_splits = math.ceil(len(person_images) / images_per_split) if person_images else 0
            split_info: List[Tuple[str, int]] = []

            # Filename collision tracker scoped per person (each person has
            # independent folder trees, so collisions only matter within the
            # same person's splits).  We still track globally across splits of
            # the *same* person in case the same original name lands in
            # different splits — but since each file goes to exactly one split,
            # we scope per-split for correctness.
            for split_idx in range(num_splits):
                split_name = f"Split_{split_idx + 1}"
                split_dir = person_dir / split_name
                split_dir.mkdir(parents=True, exist_ok=True)

                start = split_idx * images_per_split
                end = start + images_per_split
                split_images = person_images[start:end]

                seen: Dict[str, int] = {}  # per-split collision tracker

                for src_path in split_images:
                    dest_name = _resolve_filename(split_dir, src_path.name, seen)
                    dest_path = split_dir / dest_name

                    try:
                        shutil.copy2(src_path, dest_path)
                        copied += 1
                    except Exception as exc:
                        errors += 1
                        log.warning(
                            "\nWARNING: Could not copy %s\n  Reason: %s\n",
                            src_path,
                            exc,
                        )

                    pbar.update(1)

                split_info.append((split_name, len(split_images)))

            person_summaries.append(
                {
                    "name": person_name,
                    "total": len(person_images),
                    "splits": split_info,
                }
            )

    return copied, errors, person_summaries


def generate_summary(
    class_counts: Dict[str, int],
    person_summaries: List[Dict],
    copied: int,
    errors: int,
    elapsed: float,
) -> None:
    """Print a detailed, human-readable summary to stdout."""
    total = sum(class_counts.values())

    log.info("\n")
    log.info("=" * 60)
    log.info("  SUMMARY")
    log.info("=" * 60)
    log.info("")

    # Class breakdown
    log.info("Source dataset:")
    for cls, count in class_counts.items():
        log.info("  %-30s %s", cls, f"{count:,}")
    log.info("  %-30s %s", "TOTAL", f"{total:,}")
    log.info("")

    # Per-person breakdown
    for ps in person_summaries:
        log.info("-" * 50)
        log.info("  %s  --  %s images", ps["name"], f"{ps['total']:,}")
        log.info("-" * 50)
        for split_name, split_count in ps["splits"]:
            log.info("    %-20s %s", split_name, f"{split_count:,}")
        log.info("")

    # Totals
    log.info("-" * 50)
    log.info("  Images copied   : %s", f"{copied:,}")
    if errors:
        log.info("  Copy errors     : %s", f"{errors:,}")
    log.info("  Time elapsed    : %.1f s", elapsed)
    log.info("")
    log.info("=" * 60)
    log.info("  Finished Successfully!")
    log.info("=" * 60)


# ──────────────────────────────────────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────────────────────────────────────


def main() -> None:
    """Entry-point: orchestrates the full pipeline."""
    source_dir = Path(SOURCE_DIR)
    output_dir = Path(OUTPUT_DIR)

    # ── Validate source ──────────────────────────────────────────────────
    if not source_dir.exists() or not source_dir.is_dir():
        log.error("ERROR: Source directory does not exist: %s", source_dir)
        sys.exit(1)

    # ── Step 1: Scan ─────────────────────────────────────────────────────
    images, class_counts = get_all_images(source_dir)
    total = len(images)

    log.info("\nFound:")
    for cls, count in class_counts.items():
        log.info("  %-30s %s", cls, f"{count:,}")
    log.info("  %-30s %s", "TOTAL", f"{total:,}")

    if total == 0:
        log.error("\nNo images found. Exiting.")
        sys.exit(1)

    # ── Step 2: Shuffle ──────────────────────────────────────────────────
    log.info("\nShuffling with seed=%d …", RANDOM_SEED)
    shuffle_images(images, RANDOM_SEED)

    # ── Step 3: Distribute ───────────────────────────────────────────────
    log.info("Distributing %s images among %d annotators …", f"{total:,}", NUM_PEOPLE)
    buckets = distribute_images(images, NUM_PEOPLE)

    # Quick sanity log
    sizes = [len(b) for b in buckets]
    log.info(
        "  Distribution range: %s – %s images per person",
        f"{min(sizes):,}",
        f"{max(sizes):,}",
    )

    # ── Step 4: Copy ─────────────────────────────────────────────────────
    output_dir.mkdir(parents=True, exist_ok=True)

    start_time = time.time()
    copied, errors, person_summaries = copy_images(
        buckets, output_dir, IMAGES_PER_SPLIT
    )
    elapsed = time.time() - start_time

    # ── Step 5: Summary ──────────────────────────────────────────────────
    generate_summary(class_counts, person_summaries, copied, errors, elapsed)


if __name__ == "__main__":
    main()
