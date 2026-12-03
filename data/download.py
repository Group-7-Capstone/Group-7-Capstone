"""Pull raw data from NYC Open Data into the local cache.
Each pull is stored as a Parquet file (see `data/base.py`). Receipt of
each pull is logged in the `_provenance` table with the dataset ID, the
exact query, and the pull timestamp. A pull already in the cache is
served from there instead of hitting the API again, unless `force=True`.
"""

import json
import os
import shutil
import tempfile
import zipfile
from collections.abc import Iterator
from datetime import datetime, timezone

import pyarrow as pa
import pyarrow.parquet as pq
import requests
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from sodapy import Socrata
from tqdm import tqdm
from urllib3.util.retry import Retry

from data.base import (
    NYCWALKS_DIR,
    PROVENANCE_TABLE,
    get_connection,
    lion_release_dir,
    parquet_path,
)

load_dotenv()

SOCRATA_DOMAIN = "data.cityofnewyork.us"
# Every DCP LION release, e.g. "22c" (listed on nyc.gov/content/planning/pages/
# resources/datasets/lion, which blocks scripted access; the files don't).
LION_URL = (
    "https://s-media.nyc.gov/agencies/dcp/assets/files/zip/data-tools/bytes/lion/"
    "nyclion_{release}.zip"
)
# MIT City Form Lab "NYC Walks" pedestrian network with modeled 2018-19 peak-hour
# volumes (cityform.mit.edu/projects/nycwalks). No license is stated; cite the paper.
NYCWALKS_URL = (
    "https://www.dropbox.com/scl/fi/x3fgckcb120d4ugn561mv/SHP.zip"
    "?rlkey=tc4peg7avj3ibpese9tc0bx2d&dl=1"
)
NYCWALKS_SOURCE = (
    "MIT City Form Lab NYC Walks (Sevtsuk et al., Nature Cities, "
    "doi:10.1038/s44284-025-00383-y)"
)


def _client() -> Socrata:
    token = os.getenv("SOCRATA_APP_TOKEN")
    retry = Retry(
        total=5,
        read=5,
        connect=5,
        backoff_factor=2,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET"]),
    )
    adapter = {"prefix": "https://", "adapter": HTTPAdapter(max_retries=retry)}
    return Socrata(SOCRATA_DOMAIN, token, session_adapter=adapter, timeout=90)


def _cached_pull(table_name: str, dataset_id: str, where: str) -> int | None:
    """Return the cached row count, or None if this exact pull isn't cached."""
    path = parquet_path(table_name)
    if not path.exists():
        return None
    con = get_connection()
    try:
        hit = con.execute(
            f"SELECT 1 FROM {PROVENANCE_TABLE} "
            "WHERE table_name = ? AND dataset_id = ? AND query = ?",
            [table_name, dataset_id, where],
        ).fetchone()
        if hit is None:
            return None
        return con.execute(
            "SELECT COUNT(*) FROM read_parquet(?)", [path.as_posix()]
        ).fetchone()[0]
    finally:
        con.close()


def _fetch_pages(
    client: Socrata, dataset_id: str, where: str, table_name: str, limit: int = 50000
) -> Iterator[list[dict]]:
    """Yield pages of a SODA query, paging by `:id` rather than `$offset`.

    Socrata's offset pagination re-scans and discards every prior row on each
    page, so cost grows with the offset; for the multi-million-row pulls here
    that turns a few minutes into hours. Keyset paging on `:id` stays O(n).
    """
    cursor: str | None = None
    with tqdm(desc=f"{table_name} rows", unit=" rows") as pbar:
        while True:
            page_where = where if cursor is None else f"({where}) AND :id > '{cursor}'"
            page = client.get(
                dataset_id, select="*,:id", where=page_where, order=":id", limit=limit
            )
            if not page:
                break
            cursor = page[-1][":id"]
            for row in page:
                row.pop(":id", None)
            yield page
            pbar.update(len(page))
            if len(page) < limit:
                break


def _page_table(page: list[dict]) -> pa.Table:
    """Build an all-string Arrow table with every column seen in the page.

    SODA omits a row's null fields, so columns come from the union of all
    rows' keys, not just the first row. Values stay as SODA's strings;
    nested values (e.g. points) are JSON-encoded.
    """
    columns = list(dict.fromkeys(k for row in page for k in row))
    rows = [
        {
            k: v if v is None or isinstance(v, str) else json.dumps(v)
            for k, v in row.items()
        }
        for row in page
    ]
    return pa.Table.from_pylist(
        rows, schema=pa.schema([(c, pa.string()) for c in columns])
    )


def fetch_soda(
    dataset_id: str, table_name: str, where: str, force: bool = False
) -> int:
    """Pull a filtered SODA dataset into the local cache and return its row count.

    `where` is the explicit, logged pull parameter (e.g. a violation-code
    filter) required by AGENTS.md before pulling any large dataset.

    Each page is written straight to its own Parquet part file, so only one
    page is ever held in memory. SODA omits null fields from its JSON, so
    pages can have different columns; DuckDB merges the parts by column name
    into the table's single Parquet file. Read the data with
    `data.reader.read_table` or SQL on the table name.
    """
    if not force:
        cached = _cached_pull(table_name, dataset_id, where)
        if cached is not None:
            return cached

    parts_dir = parquet_path(table_name).with_suffix(".parts")
    shutil.rmtree(parts_dir, ignore_errors=True)
    parts_dir.mkdir()
    try:
        n_parts = 0
        for page in _fetch_pages(_client(), dataset_id, where, table_name):
            pq.write_table(
                _page_table(page),
                parts_dir / f"{n_parts:06d}.parquet",
            )
            n_parts += 1
        if n_parts == 0:
            raise ValueError(f"{dataset_id} returned no rows for: {where}")

        con = get_connection()
        try:
            con.execute(
                "COPY (SELECT * FROM read_parquet("
                f"'{(parts_dir / '*.parquet').as_posix()}', union_by_name = true)) "
                f"TO '{parquet_path(table_name).as_posix()}' "
                "(FORMAT parquet, COMPRESSION zstd)"
            )
            con.execute(
                f"DELETE FROM {PROVENANCE_TABLE} WHERE table_name = ?", [table_name]
            )
            con.execute(
                f"INSERT INTO {PROVENANCE_TABLE} VALUES (?, ?, ?, ?)",
                [table_name, dataset_id, where, datetime.now(timezone.utc)],
            )
            return con.execute(
                "SELECT COUNT(*) FROM read_parquet(?)",
                [parquet_path(table_name).as_posix()],
            ).fetchone()[0]
        finally:
            con.close()
    finally:
        shutil.rmtree(parts_dir, ignore_errors=True)


def _download_zip(url: str, out_dir) -> None:
    """Stream the zip at `url` and unzip it into `out_dir`, replacing what's there."""
    shutil.rmtree(out_dir, ignore_errors=True)
    with tempfile.TemporaryFile() as tmp:
        with requests.get(url, stream=True, timeout=120) as response:
            response.raise_for_status()
            for chunk in response.iter_content(chunk_size=1 << 20):
                tmp.write(chunk)
        tmp.seek(0)
        with zipfile.ZipFile(tmp) as archive:
            archive.extractall(out_dir)


def _log_provenance(table_name: str, dataset_id: str, query: str) -> None:
    """Replace `table_name`'s row in `_provenance` with this pull, timestamped now."""
    con = get_connection()
    try:
        con.execute(
            f"DELETE FROM {PROVENANCE_TABLE} WHERE table_name = ?", [table_name]
        )
        con.execute(
            f"INSERT INTO {PROVENANCE_TABLE} VALUES (?, ?, ?, ?)",
            [table_name, dataset_id, query, datetime.now(timezone.utc)],
        )
    finally:
        con.close()


def download_lion(release: str, force: bool = False) -> None:
    """Download and unzip a DCP LION release (e.g. "22c") into `lion_release_dir`.

    Logs the release URL in `_provenance` as table `lion_<release>`. A release
    already unzipped is kept unless `force=True`.
    """
    out_dir = lion_release_dir(release)
    if out_dir.exists() and not force:
        return
    url = LION_URL.format(release=release)
    _download_zip(url, out_dir)
    _log_provenance(f"lion_{release}", "DCP LION", url)


def download_nycwalks(force: bool = False) -> None:
    """Download and unzip the NYC Walks network shapefile into `NYCWALKS_DIR`.

    Only the SHP zip (~56 MB) is fetched, not the calibrated .pckl models. Logs the
    URL in `_provenance` as table `nycwalks`. Kept unless `force=True`.
    """
    if NYCWALKS_DIR.exists() and not force:
        return
    _download_zip(NYCWALKS_URL, NYCWALKS_DIR)
    _log_provenance("nycwalks", NYCWALKS_SOURCE, NYCWALKS_URL)


# DOT Automated Traffic Volume Counts: 15-minute vehicle counts by direction on LION
# street segments, from short (usually 1-2 week) count studies since 2000.
TRAFFIC_COUNTS_ID = "7ym2-wayt"
# Every row has a year from 2000 on, so this keeps the whole dataset (~1.9M rows).
TRAFFIC_COUNTS_WHERE = "yr >= 2000"


def download_traffic_counts(force: bool = False) -> int:
    """Pull every Automated Traffic Volume Count into table `traffic_counts`."""
    return fetch_soda(
        TRAFFIC_COUNTS_ID, "traffic_counts", TRAFFIC_COUNTS_WHERE, force=force
    )


# DOT Vision Zero View layers with a date and a location (NYC Open Data), for the
# co-treatment check (#90). Table name -> dataset ID. All rows are pulled.
VISION_ZERO_DATASETS = {
    "vz_sip_intersections": "shr7-eqdc",  # Street Improvement Projects, intersections
    "vz_sip_corridors": "if4c-w48d",  # Street Improvement Projects, corridors
    "vz_lpi_signals": "xc4v-ntf4",  # Leading Pedestrian Interval signals
    "vz_speed_humps": "jknp-skuy",
    "vz_turn_calming": "sm2x-35i7",  # Turn traffic calming
    "vz_enhanced_crossings": "6ax4-q5k4",
    "vz_raised_crosswalks": "uh2s-ftgh",
}
VISION_ZERO_WHERE = ":id IS NOT NULL"  # every row; layers differ in geometry columns


def download_vision_zero(force: bool = False) -> dict[str, int]:
    """Pull every `VISION_ZERO_DATASETS` table; returns row counts by table."""
    return {
        table: fetch_soda(dataset_id, table, VISION_ZERO_WHERE, force=force)
        for table, dataset_id in VISION_ZERO_DATASETS.items()
    }
