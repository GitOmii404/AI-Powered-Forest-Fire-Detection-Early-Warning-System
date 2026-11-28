#!/usr/bin/env python3
"""
Downloads daily historical weather records from Open-Meteo Archive API.

Pulls:
- Maximum temperature at 2m (°C)
- Mean relative humidity at 2m (%)
- Maximum wind speed at 10m (km/h)
- Daily precipitation sum (mm)

No API key required.
Covers a spatial grid across the target bounding box (default: Maharashtra).
"""

import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

DEFAULT_MAHARASHTRA_BBOX = "72.6,15.6,80.9,22.0"
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"


def parse_args():
    parser = argparse.ArgumentParser(description="Fetch historical daily weather from Open-Meteo Archive API")
    parser.add_argument(
        "--bbox",
        type=str,
        default=DEFAULT_MAHARASHTRA_BBOX,
        help=f"Bounding box as 'min_lon,min_lat,max_lon,max_lat' (default: {DEFAULT_MAHARASHTRA_BBOX})",
    )
    parser.add_argument(
        "--grid-step",
        type=float,
        default=1.0,
        help="Spatial step size in degrees for sampling grid centroids (default: 1.0 degree)",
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
        "--output-dir",
        type=str,
        default=str(Path(__file__).parent / "data"),
        help="Directory to cache weather records (default: ml/fire_risk/data)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if cached data exists",
    )
    return parser.parse_args()


def generate_grid_points(bbox_str: str, step: float) -> list[tuple[float, float]]:
    """Generates a regular grid of (latitude, longitude) tuples inside the bounding box."""
    parts = [float(p.strip()) for p in bbox_str.split(",")]
    min_lon, min_lat, max_lon, max_lat = parts

    points = []
    lat = min_lat
    while lat <= max_lat:
        lon = min_lon
        while lon <= max_lon:
            points.append((round(lat, 2), round(lon, 2)))
            lon += step
        lat += step
    return points


def fetch_point_weather(lat: float, lon: float, start_date: str, end_date: str) -> list[dict]:
    """Queries Open-Meteo archive API for daily weather at a single coordinate."""
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date,
        "end_date": end_date,
        "daily": "temperature_2m_max,relative_humidity_2m_mean,wind_speed_10m_max,precipitation_sum",
        "timezone": "UTC",
    }
    url = f"{OPEN_METEO_ARCHIVE_URL}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "IgnisControl/1.0"})

    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    daily = data.get("daily", {})
    times = daily.get("time", [])
    temps = daily.get("temperature_2m_max", [])
    rhs = daily.get("relative_humidity_2m_mean", [])
    winds = daily.get("wind_speed_10m_max", [])
    precips = daily.get("precipitation_sum", [])

    records = []
    for i, t in enumerate(times):
        records.append({
            "latitude": lat,
            "longitude": lon,
            "date": t,
            "temperature_max": temps[i] if i < len(temps) else None,
            "relative_humidity_mean": rhs[i] if i < len(rhs) else None,
            "wind_speed_max": winds[i] if i < len(winds) else None,
            "precipitation_sum": precips[i] if i < len(precips) else None,
        })
    return records


def main():
    args = parse_args()
    output_dir = Path(args.output_dir).resolve()
    weather_cache_dir = output_dir / "weather"
    weather_cache_dir.mkdir(parents=True, exist_ok=True)

    consolidated_csv = output_dir / f"weather_{args.start_date}_{args.end_date}.csv"

    if consolidated_csv.exists() and not args.force:
        print(f"[CACHE HIT] Reusing cached weather records from: {consolidated_csv}")
        return

    grid_points = generate_grid_points(args.bbox, args.grid_step)

    print("=" * 60)
    print("IGNIS CONTROL — Open-Meteo Historical Weather Harvester")
    print("=" * 60)
    print(f"Region (BBOX) : {args.bbox}")
    print(f"Grid Step     : {args.grid_step}° ({len(grid_points)} sample stations)")
    print(f"Date Range    : {args.start_date} to {args.end_date}")
    print(f"Cache Dir     : {weather_cache_dir}")
    print("=" * 60)

    all_records = []
    for idx, (lat, lon) in enumerate(grid_points):
        point_cache = weather_cache_dir / f"weather_lat{lat:.2f}_lon{lon:.2f}_{args.start_date}_{args.end_date}.json"

        if point_cache.exists() and not args.force:
            print(f"[{idx+1}/{len(grid_points)}] Loading cached station (lat={lat}, lon={lon})...")
            with open(point_cache, "r", encoding="utf-8") as f:
                records = json.load(f)
        else:
            print(f"[{idx+1}/{len(grid_points)}] Querying Open-Meteo (lat={lat}, lon={lon})...")
            try:
                records = fetch_point_weather(lat, lon, args.start_date, args.end_date)
                with open(point_cache, "w", encoding="utf-8") as f:
                    json.dump(records, f)
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as e:
                print(f"Failed to fetch weather for ({lat}, {lon}): {e}", file=sys.stderr)
                records = []

            # Courtesy delay to respect free Open-Meteo rate limits
            time.sleep(0.3)

        all_records.extend(records)

    print(f"\nTotal daily weather records collected: {len(all_records)}")

    if all_records:
        fieldnames = ["latitude", "longitude", "date", "temperature_max", "relative_humidity_mean", "wind_speed_max", "precipitation_sum"]
        with open(consolidated_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(all_records)
        print(f"[SUCCESS] Consolidated weather records written to: {consolidated_csv}")
    else:
        print("[WARNING] No weather records were successfully downloaded.", file=sys.stderr)


if __name__ == "__main__":
    main()
