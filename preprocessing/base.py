"""Shared step logic for preprocessing: reading street text from camera tickets,
finding the line features near each site, and caching built tables."""

import hashlib
import logging
from collections.abc import Callable
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from data.base import PROCESSED_DIR

log = logging.getLogger(__name__)

# A ticket direction code is either a prefix ("NB ...", "N/B ...", "NWB ...") or in
# parentheses ("(E/B)", "(W/     B)" when the fixed-width split falls inside it).
_CODE = r"[NS]?[EW]|[NS]"
DIRECTION_PREFIX = rf"^\s*({_CODE})\s*/?\s*B\b"
DIRECTION_PAREN = rf"\(\s*({_CODE})\s*/?\s*B\s*\)"

# Street name spellings mapped to one form. Applied to text with spaces removed (the
# ticket text splits words at random), so they must be the same on both sides, not
# correct English: longer forms first.
_NAME_FORMS = [
    ("AVENUE", "AV"),
    ("AVE", "AV"),
    ("BOULEVARD", "BV"),
    ("BLVD", "BV"),
    ("STREET", "ST"),
    ("PARKWAY", "PKWY"),
    ("PKY", "PKWY"),
    ("EXPRESSWAY", "EXPY"),
    ("EXPWY", "EXPY"),
    ("PLACE", "PL"),
    ("ROAD", "RD"),
    ("DRIVE", "DR"),
    ("LANE", "LN"),
    ("COURT", "CT"),
    ("TERRACE", "TER"),
    ("HIGHWAY", "HWY"),
    ("TURNPIKE", "TPKE"),
    ("BEACH", "B"),
    ("NORTH", "N"),
    ("SOUTH", "S"),
    ("EAST", "E"),
    ("WEST", "W"),
    ("FIRST", "1"),
    ("SECOND", "2"),
    ("THIRD", "3"),
    ("FOURTH", "4"),
    ("FIFTH", "5"),
    ("SIXTH", "6"),
    ("SEVENTH", "7"),
    ("EIGHTH", "8"),
    ("NINTH", "9"),
    ("TENTH", "10"),
]


# Street types after `_NAME_FORMS`; an ordinal suffix is dropped only before one,
# so "48TH ST" and LION's "48 STREET" both become "48ST".
_STREET_TYPES = "ST|AV|RD|DR|PL|BV|PKWY|LN|CT|TER|EXPY|HWY|TPKE|WAY|LOOP|WALK"


def normalize_street(text: pd.Series) -> pd.Series:
    """Street text in one comparable form: upper case, no spaces or punctuation,
    `_NAME_FORMS` applied and ordinal suffixes dropped ("E 137 TH ST" -> "E137ST")."""
    out = (
        text.str.upper()
        .str.replace(", NEW YORK, NY", "")
        .str.replace(r"[^A-Z0-9]", "", regex=True)
    )
    for long, short in _NAME_FORMS:
        out = out.str.replace(long, short)
    return out.str.replace(
        rf"(\d)(?:ST|ND|RD|TH)(?=(?:{_STREET_TYPES}))", r"\1", regex=True
    )


def sites_within(
    sites: pd.DataFrame, lines: gpd.GeoDataFrame, radius_ft: float
) -> tuple[np.ndarray, np.ndarray]:
    """Index pairs (site row, line row) for every line within `radius_ft` of a site.

    `sites` has projected `x`, `y` in the same feet-based CRS as `lines`.
    """
    points = gpd.GeoSeries(gpd.points_from_xy(sites["x"], sites["y"]), crs=lines.crs)
    return lines.sindex.query(points, predicate="dwithin", distance=radius_ft)


_ROOT = Path(__file__).resolve().parents[1]
# Raw inputs whose files fingerprint a cached table (size and modification time).
_RAW_DIRS = ["data/raw", "data/lion", "data/nycwalks", "data/camera_data"]
# Code that builds tables; any edit here invalidates every cache.
_CODE_DIRS = ["data", "preprocessing"]


def _fingerprint(parts: list) -> str:
    """Hash of `parts` (reprs), the raw input files and the building code."""
    h = hashlib.sha256()
    for part in parts:
        h.update(repr(part).encode())
    for d in _RAW_DIRS:
        for f in sorted((_ROOT / d).rglob("*")):
            if f.is_file():
                st = f.stat()
                h.update(f"{f.relative_to(_ROOT)}|{st.st_size}|{st.st_mtime_ns}".encode())
    for d in _CODE_DIRS:
        for f in sorted((_ROOT / d).glob("*.py")):
            h.update(f.read_bytes())
    return h.hexdigest()[:16]


def cached_frames(
    name: str, key_parts: list, build: Callable[[], tuple[pd.DataFrame, ...]],
    cache_dir: Path | None = None,
) -> tuple[pd.DataFrame, ...]:
    """Return `build()`'s tables, reusing a Parquet copy when nothing they depend on
    has changed.

    The key hashes `key_parts` (e.g. configs and arguments), every raw input file's
    size and modification time, and the source of `data/` and `preprocessing/`, so
    a change to data, settings or code triggers a rebuild. Copies live in the
    git-ignored `data/processed/`, one set per key (variants such as raw vs. LION
    camera locations coexist). Delete the folder to clear them.
    """
    cache_dir = cache_dir or PROCESSED_DIR
    key = _fingerprint(key_parts)
    paths = sorted(cache_dir.glob(f"{name}_{key}_*.parquet"))
    if paths:
        log.info("cached_frames: %s: reusing %s (%d tables)", name, key, len(paths))
        return tuple(pd.read_parquet(p) for p in paths)
    log.info("cached_frames: %s: building (no copy for %s)", name, key)
    frames = build()
    cache_dir.mkdir(parents=True, exist_ok=True)
    for i, frame in enumerate(frames):
        frame.reset_index(drop=True).to_parquet(cache_dir / f"{name}_{key}_{i}.parquet")
    return frames
