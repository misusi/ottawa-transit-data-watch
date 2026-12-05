from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pandas as pd

from ottawa_transit_data_watch.config import Settings


@dataclass(frozen=True)
class FeedProbe:
    """The result of checking one candidate feed URL."""

    url: str
    ok: bool
    status_code: int | None = None
    size_bytes: int | None = None
    last_modified: datetime | None = None
    error: str | None = None


def probe_feed(urls: list[str] | None = None, timeout: float = 30.0) -> list[FeedProbe]:
    """HEAD each candidate feed URL and report what came back.

    Run this first. It answers "which URL is live today?" in one command, which is a
    question worth asking every few weeks because GTFS hosts move.
    """
    settings = Settings()
    candidates = urls or settings.gtfs_url_candidates
    probes: list[FeedProbe] = []

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for url in candidates:
            try:
                response = client.head(url)
            except httpx.HTTPError as exc:
                probes.append(FeedProbe(url=url, ok=False, error=f"{type(exc).__name__}: {exc}"))
                continue

            if response.status_code >= 400:
                probes.append(
                    FeedProbe(
                        url=url,
                        ok=False,
                        status_code=response.status_code,
                        error=f"HTTP {response.status_code}",
                    )
                )
                continue

            size = response.headers.get("content-length")
            modified = response.headers.get("last-modified")
            probes.append(
                FeedProbe(
                    url=url,
                    ok=True,
                    status_code=response.status_code,
                    size_bytes=int(size) if size else None,
                    last_modified=(
                        datetime.strptime(modified, "%a, %d %b %Y %H:%M:%S %Z").replace(tzinfo=UTC)
                        if modified
                        else None
                    ),
                )
            )
    return probes


def download_feed(
    url: str,
    cache_dir: Path = Path("data/raw"),
    timeout: float = 120.0,
) -> Path:
    """Download the GTFS bundle into the cache directory.

    The bundle is ~36 MB and changes daily, so it is never committed and never cached
    across days: the filename is stamped with the fetch time and the caller decides
    whether to reuse a previous copy.
    """
    settings = Settings()
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / "gtfs.zip"

    with httpx.stream(
        "GET", url, follow_redirects=True, timeout=settings.download_timeout_seconds
    ) as response:
        response.raise_for_status()
        with target.open("wb") as handle:
            for chunk in response.iter_bytes():
                handle.write(chunk)
    return target


def extract_feed(archive: Path, destination: Path = Path("data/raw/gtfs")) -> Path:
    """Unzip the bundle into the destination directory."""
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(destination)
    return destination


def load_tables(directory: Path = Path("data/raw/gtfs")) -> dict[str, pd.DataFrame]:
    """Load every CSV in the bundle into a DataFrame, keyed by table name.

    Everything is read as `str` on purpose. Coercing on load hides the type problems that
    the data contracts exist to find.
    """
    tables: dict[str, pd.DataFrame] = {}
    for path in sorted(directory.glob("*.txt")):
        tables[path.stem] = pd.read_csv(path, dtype=str, low_memory=False)
    return tables


def read_bundle(archive: Path) -> dict[str, pd.DataFrame]:
    """Load every table straight out of the zip, without touching the filesystem."""
    tables: dict[str, pd.DataFrame] = {}
    with zipfile.ZipFile(archive) as zf:
        for name in sorted(zf.namelist()):
            if not name.endswith(".txt"):
                continue
            with zf.open(name) as handle:
                tables[Path(name).stem] = pd.read_csv(io.BytesIO(handle.read()), dtype=str)
    return tables
