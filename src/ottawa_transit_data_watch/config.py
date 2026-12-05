from __future__ import annotations

from pydantic import BaseModel, Field


class Settings(BaseModel):
    """Runtime configuration for the pipeline.

    `gtfs_url_candidates` is a list rather than a single URL on purpose. GTFS feed URLs move
    between agencies -- OC Transpo's original `octranspo1.com` host now returns 502 and the
    old `gtfs.rideapart.com` host no longer resolves in DNS. Keeping an ordered list of
    candidates means a moved feed is a config change, not a code change.
    """

    gtfs_url_candidates: list[str] = Field(
        default=[
            # Official OC Transpo feed, served from Azure Front Door. ~36 MB, updated daily.
            "https://oct-gtfs-emasagcnfmcgeham.z01.azurefd.net/public-access/GTFSExport.zip",
            # Mobility Database mirror of the same feed -- a stable, catalogued fallback.
            # Note: it mirrors less frequently than the agency publishes, so the freshness
            # contract will (correctly) fail against it if the primary URL is unreachable.
            (
                "https://storage.googleapis.com/storage/v1/b/mdb-latest/o/"
                "ca-ontario-ottawa-carleton-regional-transit-commission-oc-transpo-gtfs-2154.zip"
                "?alt=media"
            ),
        ]
    )

    #: How old the feed is allowed to be, in hours, before the freshness contract fails.
    freshness_max_hours: int = Field(default=48, ge=1)

    #: HTTP timeout for feed downloads, in seconds. The bundle is ~36 MB.
    download_timeout_seconds: float = Field(default=120.0, gt=0)

    raw_dir: str = "data/raw"
    output_dir: str = "data/processed"
