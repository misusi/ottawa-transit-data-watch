from __future__ import annotations

import sys

from ottawa_transit_data_watch.fetch import download_feed, extract_feed, load_tables, probe_feed


def _cmd_probe() -> int:
    """Check which candidate GTFS feed URLs are live right now."""
    print("Probing candidate GTFS feed URLs...\n")
    for probe in probe_feed():
        if probe.ok:
            size_mb = (probe.size_bytes or 0) / 1_048_576
            modified = probe.last_modified.isoformat() if probe.last_modified else "unknown"
            print(f"  OK    {probe.status_code}  {size_mb:>7.1f} MB  updated {modified}")
            print(f"        {probe.url}")
        else:
            print(f"  FAIL  {probe.error}")
            print(f"        {probe.url}")
    return 0


def _cmd_fetch() -> int:
    """Download the feed, unzip it, and report what is inside."""
    live = [p for p in probe_feed() if p.ok]
    if not live:
        print("No candidate feed URL responded. Run 'probe' to see the details.")
        return 1

    url = live[0].url
    print(f"Downloading {url} ...")
    archive = download_feed(url)
    print(f"  saved {archive} ({archive.stat().st_size / 1_048_576:.1f} MB)")

    extract_feed(archive)
    tables = load_tables()
    print(f"\n{len(tables)} tables:")
    for name, frame in tables.items():
        print(f"  {name:<16} rows={len(frame):>9,} cols={len(frame.columns):>3}")

    print("\nNow go and look at the data. Every problem you find becomes a GitHub issue,")
    print("and every issue becomes a data contract.")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Command line entry point: `python -m ottawa_transit_data_watch <command>`."""
    args = list(sys.argv[1:] if argv is None else argv)
    command = args[0] if args else "probe"

    if command == "probe":
        return _cmd_probe()
    if command == "fetch":
        return _cmd_fetch()

    print(f"Unknown command: {command!r}. Try 'probe' or 'fetch'.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
