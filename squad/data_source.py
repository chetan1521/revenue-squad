"""Locate or download the monthly source file and the zone lookup."""

from __future__ import annotations

import re
import urllib.request
from pathlib import Path

from squad.config import DATA_DIR, TRIP_URL, ZONE_URL
from squad.errors import SourceUnavailable

_MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def validate_month(month: str) -> str:
    if not _MONTH.match(month):
        raise SourceUnavailable(f"month must be YYYY-MM, got '{month}'")
    return month


def _download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "revenue-squad/1.0"})
        with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
    except Exception as e:  # noqa: BLE001 - any failure here means no source
        tmp.unlink(missing_ok=True)
        raise SourceUnavailable(f"could not download {url}: {e}") from e
    tmp.replace(dest)
    return dest


def ensure_month(month: str, data_dir: Path = DATA_DIR) -> Path:
    validate_month(month)
    path = data_dir / f"yellow_tripdata_{month}.parquet"
    return path if path.exists() else _download(TRIP_URL.format(month=month), path)


def ensure_zones(data_dir: Path = DATA_DIR) -> Path:
    path = data_dir / "taxi_zone_lookup.csv"
    return path if path.exists() else _download(ZONE_URL, path)
