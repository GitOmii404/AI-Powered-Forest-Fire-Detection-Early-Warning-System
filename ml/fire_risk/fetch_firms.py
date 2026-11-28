#!/usr/bin/env python3
"""
Downloads historical VIIRS active fire detections from NASA FIRMS API.

Configurable for any bounding box and date range.
Defaults to Maharashtra, India (72.6°E to 80.9°E, 15.6°N to 22.0°N).
Requires a free NASA FIRMS MAP KEY (https://firms.modaps.eosdis.nasa.gov/api/map_key/).
"""

import argparse
import csv
import io
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

# Maharashtra approximate bounding box: min_lon, min_lat, max_lon, max_lat
DEFAULT_MAHARASHTRA_BBOX = "72.6,15.6,80.9,22.0"
DEFAULT_SOURCE = "VIIRS_SNPP_NRT"
FIRMS_API_BASE = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"


def parse_args():
    parser = argparse.ArgumentParser(description="Fetch historical VIIRS fire detections from NASA FIRMS")
    parser.add_argument(
        "--bbox",
        type=str,
        default=DEFAULT_MAHARASHTRA_BBOX,
        help=f"Bounding box as 'min_lon,min_lat,max_lon,max_lat' (default: {DEFAULT_MAHARASHTRA_BBOX})",
    )
    parser.add_argument(
        "--start-date",
        type=str,
        default=(datetime.now(UTC) - timedelta(days=90)).strftime("%Y-%m-%d"),
        help="Start date (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--end-date",
        type=str,
        default=datetime.now(UTC).strftime("%Y-%m-%d"),
        help="End date (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--source",
        type=str,
        default=DEFAULT_SOURCE,
        help="FIRMS sensor source (e.g. VIIRS_SNPP_NRT, VIIRS_NOAA20_NRT, MODIS_NRT, VIIRS_SNPP_SP)",
    )
    parser.add_argument(
        "--map-key",
        type=str,
        default=os.environ.get("FIRMS_MAP_KEY", ""),
        help="NASA FIRMS MAP KEY. Can also be set via FIRMS_MAP_KEY env var.",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(Path(__file__).parent / "data"),
        help="Output directory to cache data (default: ml/fire_risk/data)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if cached data exists",
    )
    return parser.parse_args()


def fetch_firms_chunk(map_key: str, source: str, bbox: str, chunk_start: str, day_count: int) -> list[dict]:
    """
    Fetches a chunk of up to 10 days of fire detections from NASA FIRMS area API.
    URL format: https://firms.modaps.eosdis.nasa.gov/api/area/csv/[MAP_KEY]/[SOURCE]/[EXTENT]/[DAYS]/[DATE]
    """
    url = f"{FIRMS_API_BASE}/{map_key}/{source}/{bbox}/{day_count}/{chunk_start}"
    req = urllib.request.Request(url, headers={"User-Agent": "IgnisControl/1.0"})

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            content = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 403 or e.code == 401:
            raise PermissionError("NASA FIRMS authentication failed. Verify your FIRMS_MAP_KEY.") from e
        raise RuntimeError(f"HTTP Error {e.code} querying FIRMS API: {e.reason}") from e
    except Exception as e:
        raise RuntimeError(f"Network error contacting NASA FIRMS: {e}") from e

    # Parse CSV response
    reader = csv.DictReader(io.StringIO(content))
    return list(reader)


def main():
    args = parse_args()
    map_key = args.map_key.strip()

    if not map_key:
        print("=" * 60, file=sys.stderr)
        print("ERROR: NASA FIRMS MAP KEY is required.", file=sys.stderr)
        print("=" * 60, file=sys.stderr)
        print("NASA FIRMS requires a free MAP KEY to query satellite data.", file=sys.stderr)
        print("1. Get your free key at: https://firms.modaps.eosdis.nasa.gov/api/map_key/", file=sys.stderr)
        print("2. Set the environment variable:", file=sys.stderr)
        print("   $env:FIRMS_MAP_KEY=\"your_key_here\"  # PowerShell", file=sys.stderr)
        print("   export FIRMS_MAP_KEY=\"your_key_here\" # Linux/macOS", file=sys.stderr)
        print("Or pass it via the CLI: --map-key your_key_here", file=sys.stderr)
        sys.exit(1)

    start_dt = datetime.strptime(args.start_date, "%Y-%m-%d")
    end_dt = datetime.strptime(args.end_date, "%Y-%m-%d")

    if start_dt > end_dt:
        print("ERROR: --start-date must be before or equal to --end-date", file=sys.stderr)
        sys.exit(1)

    output_dir = Path(args.output_dir).resolve()
    firms_dir = output_dir / "firms"
    firms_dir.mkdir(parents=True, exist_ok=True)

    consolidated_csv = output_dir / f"firms_{args.source}_{args.start_date}_{args.end_date}.csv"

    if consolidated_csv.exists() and not args.force:
        print(f"[CACHE HIT] Reusing cached FIRMS detections from: {consolidated_csv}")
        return

    print("=" * 60)
    print("IGNIS CONTROL — NASA FIRMS VIIRS Fire Data Harvester")
    print("=" * 60)
    print(f"Region (BBOX): {args.bbox}")
    print(f"Source Sensor: {args.source}")
    print(f"Date Range   : {args.start_date} to {args.end_date}")
    print(f"Cache Dir    : {firms_dir}")
    print("=" * 60)

    # NASA FIRMS Area API allows queries up to 10 days at a time
    current_dt = start_dt
    all_records = []
    chunk_index = 0

    while current_dt <= end_dt:
        days_remaining = (end_dt - current_dt).days + 1
        chunk_days = min(10, days_remaining)
        chunk_date_str = current_dt.strftime("%Y-%m-%d")
        chunk_file = firms_dir / f"chunk_{args.source}_{chunk_date_str}_{chunk_days}d.csv"

        if chunk_file.exists() and not args.force:
            print(f"[{chunk_index+1}] Loading cached chunk: {chunk_date_str} ({chunk_days} days)")
            with open(chunk_file, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                chunk_records = list(reader)
        else:
            print(f"[{chunk_index+1}] Querying NASA FIRMS: {chunk_date_str} ({chunk_days} days)...")
            try:
                chunk_records = fetch_firms_chunk(map_key, args.source, args.bbox, chunk_date_str, chunk_days)
            except (urllib.error.URLError, TimeoutError, RuntimeError) as e:
                print(f"Failed to fetch chunk {chunk_date_str}: {e}", file=sys.stderr)
                chunk_records = []

            # Save individual chunk
            if chunk_records:
                fieldnames = list(chunk_records[0].keys())
                with open(chunk_file, "w", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writeheader()
                    writer.writerows(chunk_records)

            # Politeness delay for NASA API
            time.sleep(1.0)

        all_records.extend(chunk_records)
        current_dt += timedelta(days=chunk_days)
        chunk_index += 1

    print(f"\nTotal raw detections collected: {len(all_records)}")

    # Write consolidated file
    if all_records:
        fieldnames = list(all_records[0].keys())
        with open(consolidated_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(all_records)
        print(f"[SUCCESS] Consolidated dataset written to: {consolidated_csv}")
    else:
        print("[NOTICE] No fire records found for the given criteria (or API returned empty).")
        # Write empty CSV with standard VIIRS headers
        standard_headers = ["latitude", "longitude", "bright_ti4", "scan", "track", "acq_date", "acq_time", "satellite", "confidence", "frp"]
        with open(consolidated_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(standard_headers)


if __name__ == "__main__":
    main()
