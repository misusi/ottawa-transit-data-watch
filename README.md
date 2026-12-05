# Ottawa Transit Data Watch

[![CI](https://github.com/misusi/ottawa-transit-data-watch/actions/workflows/ci.yml/badge.svg)](https://github.com/misusi/ottawa-transit-data-watch/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/downloads/)
[![Ruff](https://img.shields.io/badge/lint-ruff-green.svg)](https://docs.astral.sh/ruff/)
[![mypy](https://img.shields.io/badge/type--mypy-strict-green.svg)](https://mypy-lang.org/)

A scheduled data-quality pipeline over [OC Transpo's public GTFS feed](https://www.octranspo.com/en/plan-your-trip/travel-tools/developers/):
it validates the feed against explicit data contracts, publishes a cleaned dataset and a live health dashboard,
and **fails loudly when the source degrades** instead of quietly serving bad data.

**Live dashboard:** _coming soon_ · **Cleaned dataset:** _coming soon_

---

## Why this exists

Transit agencies publish GTFS bundles that are *structurally* valid but *analytically* hazardous. Feed URLs
move between agencies. Feeds are republished daily, and a downstream job that silently accepts a stale or
half-broken bundle will produce confidently wrong numbers — departure times that wrap around midnight, shapes
that no longer join to their trips, stops counted twice because they live inside a station.

This project treats a public feed the way you would treat a production system: a **data contract** per dataset,
an explicit **freshness SLA**, and a pipeline that goes red and says why.

## What it does

```
fetch (httpx, conditional on Last-Modified)
   └─> validate (pandera contracts + freshness SLA + referential integrity)
          └─> transform (pandas -> DuckDB -> Parquet)
                 └─> publish (cleaned dataset + live status dashboard + data-quality report)
```

| Stage | Tooling | Notes |
|---|---|---|
| Fetch | `httpx` | ~34 MB bundle, republished daily. Cached, never committed. |
| Validate | `pandera` | One schema contract per table, plus freshness and referential-integrity checks. |
| Transform | `pandas`, `duckdb`, `pyarrow` | Parquet output, partitioned by date. |
| Publish | `streamlit`, `plotly` | Live status dashboard, per-dataset health. |
| Orchestrate | GitHub Actions | Scheduled run; a failure auto-files an issue. |
| Test | `pytest`, `pytest-cov`, `hypothesis` | Unit tests per contract + integration test on a committed fixture. |

## What the data actually looks like

The interesting part. The feed is **cleaner than most people expect** — no duplicate `stop_id`s, no orphaned
foreign keys, no nulls in the key columns. What it *does* have are hazards that only show up when you analyse
it:

| # | Finding | Why it matters |
|---|---|---|
| 1 | **84,241 of 3,500,183 `stop_times` rows have an hour ≥ 24** (max `28:00:00`) | Legal per the GTFS spec, and a trap for anyone parsing times naively — `28:30` is not a valid clock time. |
| 2 | **`arrival_time == departure_time` on every one of the 3.5M rows** | No dwell time is published, so anything modelling dwell time is modelling fiction. |
| 3 | **All 699 `shape_id`s are fragmented** across 869,883 rows | One shape split over many rows. Joining shapes naively multiplies rows. |
| 4 | **5,024 rows have a null `shape_dist_traveled`** | Required by the GTFS spec when shapes are published. |
| 5 | **`stop_timezone` is empty for all 5,841 stops** | Times are therefore ambiguous: a service that runs at `01:30` is on *someone's* local time. |
| 6 | **The feed only covers a 16-day window** (`feed_start_date` 2026-12-04 → `feed_end_date` 2026-12-20) | Freshness cannot be checked with the HTTP `Last-Modified` header alone. The contract has to read `feed_info`. |
| 7 | **One service has expired but still runs Monday–Friday** (`SEPT26-CFDFri-Weekday-03`) | A single-day validity window on a weekday service. A "current services" query that ignores the window returns it. |
| 8 | **44 stops have no `location_type`**, and `wheelchair_boarding` is populated for only those same 44 | A required field is missing, and the optional accessibility field is only ever set alongside it. |
| 9 | **249 duplicate `stop_code` values**, 3 null | `stop_code` is meant to be the stable public identifier. |
| 10 | **243 stops carry a `parent_station`**, and 61 rows are stations (`location_type = 1`) | "5,841 stops" is not 5,841 places. Counting without resolving hierarchy over-counts. |
| 11 | **`tts_stop_name` is null for every row** | Screen-reader text is published as an empty column rather than omitted. |
| 12 | **The feed URL is served from Azure Front Door** | The source is itself a cloud-hosted static asset — which is what makes the daily-republish SLA realistic. |

Each of these becomes a contract. A contract that fails **fails the pipeline** — that is the whole point.

## Status

| | |
|---|---|
| ✅ Done | Repo, tooling, CI on every push, typed & linted source, test suite, feed download + inventory, 16 findings catalogued |
| 🔄 In progress | Data contracts, validation pipeline, freshness SLA, scheduled run with auto-filed issues |
| ⏳ Planned | DuckDB/Parquet publish, live Streamlit dashboard, Azure deployment (Blob, Key Vault, App Service, Application Insights), monthly data-quality report |

## How to run

```bash
uv sync

# check which feed URLs are live right now
uv run python -m ottawa_transit_data_watch probe

# download the feed and print what is in it
uv run python -m ottawa_transit_data_watch fetch
```

## How to test

```bash
uv run pytest                       # unit + integration tests, with coverage
uv run ruff check .                 # lint
uv run ruff format --check .        # format
uv run mypy src                     # type check
```

## Local development

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pre-commit install           # same gates as CI, before you push
```

| Variable | Default | Purpose |
|---|---|---|
| `OTWD_GTFS_URL_CANDIDATES` | official feed + Mobility Database mirror | Ordered fallback list of feed URLs |
| `OTWD_FRESHNESS_MAX_HOURS` | `48` | Freshness SLA, in hours |

Raw feed bundles are ~34 MB and change daily: they are cached under `data/raw/` and **never committed**. The
cleaned output under `data/processed/` *is* committed, because it is the published artifact.

## Deployment

| | |
|---|---|
| Pipeline schedule | GitHub Actions (`schedule`, daily off-the-hour) |
| Failure handling | The run turns red and an issue is auto-filed with the run link |
| Cleaned dataset | GitHub Releases / Azure Blob Storage |
| Status dashboard | Streamlit Community Cloud / Azure App Service |
| Infrastructure | Azure, defined in `infra/main.bicep` — Blob Storage, Key Vault, Container Apps, Application Insights |

## Data source and attribution

| | |
|---|---|
| Publisher | Ottawa-Carleton Regional Transit Commission (OC Transpo) |
| Feed | [GTFS static schedule](https://oct-gtfs-emasagcnfmcgeham.z01.azurefd.net/public-access/GTFSExport.zip) — published daily, ~34 MB, no authentication required |
| Feed contact | `octranspo-dev@ottawa.ca` |
| Catalogue | [Mobility Database](https://mobilitydatabase.org/feeds) — source ID 2154; also mirrors the feed |
| Format | [GTFS Schedule Reference](https://gtfs.org/documentation/schedule/reference/) |

This project does **not** redistribute OC Transpo's bundle. The raw feed is downloaded at runtime, cached under
`data/raw/`, and excluded from version control. What is published is *derived* output: validated and normalised
tables, plus aggregate statistics. The raw bundle stays with its publisher.

If you fork this, check the current [developer terms of use](https://www.octranspo.com/en/plan-your-trip/travel-tools/developers/)
before republishing anything derived from the feed, and credit OC Transpo and Mobility Database as the source.

## Roadmap

- [ ] Data contracts for all nine tables (`agency`, `calendar`, `calendar_dates`, `feed_info`, `routes`, `shapes`, `stop_times`, `stops`, `trips`)
- [ ] Freshness SLA enforced against `feed_info.feed_start_date`, not just the HTTP header
- [ ] Midnight-crossing time normalisation into seconds-since-midnight
- [ ] Shape de-fragmentation and `shape_dist_traveled` gap detection
- [ ] Stop hierarchy resolution (`parent_station`)
- [ ] Great Expectations checkpoint suite layered over the contracts
- [ ] Second dataset: Environment Canada bulk weather observations
- [ ] Third dataset: City of Ottawa open data
- [ ] Monthly published data-quality report

## Contributing

Issues are the point. Every data-quality problem is filed as an issue before it becomes a contract, so the
reasoning is recorded alongside the fix. See [the finding list](#what-the-data-actually-looks-like) for what has
been found so far.

## License

MIT — see [LICENSE](LICENSE).
