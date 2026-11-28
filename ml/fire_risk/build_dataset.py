#!/usr/bin/env python3
"""
Builds a supervised fire risk classification dataset combining NASA FIRMS active fires
with historical Open-Meteo daily weather records.

Features:
- Positives: Grid-cell-days with at least 1 confirmed VIIRS fire detection.
- Negatives: Sampled grid-cell-days without fire from fire-season months (Feb-May).
- Weather Features: Temperature max, relative humidity mean, wind speed max, daily precipitation.
- Engineered Features: Previous 7 days rainfall sum/mean, days since last significant rain (>1.0 mm).
"""

import argparse
import csv
import glob
import json
import os
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


def parse_args():
    parser = argparse.ArgumentParser(description="Build supervised training dataset from FIRMS and weather records")
    parser.add_argument(
        "--firms-file",
        type=str,
        default=None,
        help="Path to FIRMS detections CSV (defaults to scanning ml/fire_risk/data/firms_*.csv)",
    )
    parser.add_argument(
        "--weather-file",
        type=str,
        default=None,
        help="Path to weather records CSV (defaults to scanning ml/fire_risk/data/weather_*.csv)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=str(Path(__file__).parent / "data" / "dataset.csv"),
        help="Output CSV path for the merged dataset (default: ml/fire_risk/data/dataset.csv)",
    )
    parser.add_argument(
        "--grid-step",
        type=float,
        default=1.0,
        help="Spatial binning resolution in degrees (default: 1.0 degree)",
    )
    parser.add_argument(
        "--fire-season-months",
        type=str,
        default="2,3,4,5",
        help="Comma-separated month integers considered fire season (default: '2,3,4,5' -> Feb-May)",
    )
    parser.add_argument(
        "--negative-ratio",
        type=float,
        default=2.0,
        help="Ratio of sampled negative grid-cell-days per positive grid-cell-day (default: 2.0)",
    )
    parser.add_argument(
        "--rain-threshold",
        type=float,
        default=1.0,
        help="Precipitation threshold in mm defining a rain day for days-since-rain feature (default: 1.0 mm)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for negative sampling (default: 42)",
    )
    return parser.parse_args()


def find_latest_file(pattern: str) -> str | None:
    files = glob.glob(pattern)
    if not files:
        return None
    files.sort(key=os.path.getmtime, reverse=True)
    return files[0]


def load_firms_detections(filepath: str, grid_step: float) -> set[tuple[float, float, str]]:
    """
    Loads FIRMS records and maps detections to (cell_lat, cell_lon, date_str).
    Each coordinate is snapped to the nearest grid centroid.
    """
    positive_cells = set()
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                lat = float(row.get("latitude", 0.0))
                lon = float(row.get("longitude", 0.0))
                date_str = row.get("acq_date", "").strip()
                if not date_str:
                    continue

                # Snap to grid centroid
                cell_lat = round(round(lat / grid_step) * grid_step, 2)
                cell_lon = round(round(lon / grid_step) * grid_step, 2)
                positive_cells.add((cell_lat, cell_lon, date_str))
            except (ValueError, TypeError):
                continue
    return positive_cells


def process_weather_stations(
    filepath: str,
    positive_cells: set[tuple[float, float, str]],
    fire_season_months: set[int],
    rain_threshold: float,
    grid_step: float,
) -> tuple[list[dict], list[dict]]:
    """
    Processes daily weather records per station, computes lagged features (precip_7d, days_since_rain),
    and assigns binary labels based on FIRMS detections.
    """
    # Group records by station (cell_lat, cell_lon)
    stations = defaultdict(list)
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                lat = float(row["latitude"])
                lon = float(row["longitude"])
                date_str = row["date"].strip()
                temp = float(row["temperature_max"]) if row.get("temperature_max") else None
                rh = float(row["relative_humidity_mean"]) if row.get("relative_humidity_mean") else None
                wind = float(row["wind_speed_max"]) if row.get("wind_speed_max") else None
                precip = float(row["precipitation_sum"]) if row.get("precipitation_sum") else 0.0

                if temp is None or rh is None or wind is None:
                    continue

                cell_lat = round(round(lat / grid_step) * grid_step, 2)
                cell_lon = round(round(lon / grid_step) * grid_step, 2)

                stations[(cell_lat, cell_lon)].append({
                    "date_str": date_str,
                    "date": datetime.strptime(date_str, "%Y-%m-%d"),
                    "temperature": temp,
                    "relative_humidity": rh,
                    "wind_speed": wind,
                    "precipitation": precip,
                })
            except (ValueError, KeyError):
                continue

    positives = []
    negatives = []

    for (cell_lat, cell_lon), day_list in stations.items():
        # Sort chronologically to compute temporal lags
        day_list.sort(key=lambda x: x["date"])

        # Running precipitation history for past 7 days and days since rain
        precip_history = []
        days_since_rain_counter = 30  # Initial baseline assumption

        for day in day_list:
            d_str = day["date_str"]
            d_dt = day["date"]
            precip = day["precipitation"]

            # Compute previous 7 days sum and mean (excluding current day)
            if len(precip_history) > 0:
                recent_window = precip_history[-7:]
                precip_7d_sum = round(sum(recent_window), 2)
                precip_7d_mean = round(sum(recent_window) / len(recent_window), 2)
            else:
                precip_7d_sum = 0.0
                precip_7d_mean = 0.0

            # Days since rain feature
            days_since_rain_feature = min(days_since_rain_counter, 90)

            # Update counters for next day
            if precip >= rain_threshold:
                days_since_rain_counter = 0
            else:
                days_since_rain_counter += 1

            precip_history.append(precip)

            # Check if this grid-cell-day is a FIRMS fire detection
            is_fire = (cell_lat, cell_lon, d_str) in positive_cells

            row_data = {
                "date": d_str,
                "latitude": cell_lat,
                "longitude": cell_lon,
                "temperature": day["temperature"],
                "relative_humidity": day["relative_humidity"],
                "wind_speed": day["wind_speed"],
                "precipitation": round(day["precipitation"], 2),
                "precip_7d_sum": precip_7d_sum,
                "precip_7d_mean": precip_7d_mean,
                "days_since_rain": days_since_rain_feature,
                "month": d_dt.month,
                "day_of_year": d_dt.timetuple().tm_yday,
                "fire_occurred": 1 if is_fire else 0,
            }

            if is_fire:
                positives.append(row_data)
            else:
                # Sample negatives only from designated fire season months
                if d_dt.month in fire_season_months:
                    negatives.append(row_data)

    return positives, negatives


def main():
    args = parse_args()
    data_dir = Path(__file__).parent / "data"

    firms_file = args.firms_file or find_latest_file(str(data_dir / "firms_*.csv"))
    weather_file = args.weather_file or find_latest_file(str(data_dir / "weather_*.csv"))

    if not firms_file or not os.path.exists(firms_file):
        print(f"ERROR: FIRMS fire detection file not found at '{firms_file}'. Run fetch_firms.py first.", file=sys.stderr)
        sys.exit(1)

    if not weather_file or not os.path.exists(weather_file):
        print(f"ERROR: Weather records file not found at '{weather_file}'. Run fetch_weather.py first.", file=sys.stderr)
        sys.exit(1)

    fire_months = {int(m.strip()) for m in args.fire_season_months.split(",")}
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("IGNIS CONTROL — Fire Risk Dataset Builder")
    print("=" * 60)
    print(f"FIRMS File     : {firms_file}")
    print(f"Weather File   : {weather_file}")
    print(f"Grid Step      : {args.grid_step}°")
    print(f"Fire Months    : {sorted(fire_months)}")
    print(f"Negative Ratio : {args.negative_ratio}")
    print(f"Output File    : {output_path}")
    print("=" * 60)

    print("Loading FIRMS active fire detections...")
    positive_cells = load_firms_detections(firms_file, args.grid_step)
    print(f"Loaded {len(positive_cells)} unique (cell, date) positive fire locations.")

    print("Processing weather records and extracting lag features...")
    positives, candidate_negatives = process_weather_stations(
        filepath=weather_file,
        positive_cells=positive_cells,
        fire_season_months=fire_months,
        rain_threshold=args.rain_threshold,
        grid_step=args.grid_step,
    )

    num_positives = len(positives)
    num_cand_negatives = len(candidate_negatives)
    print(f"Identified {num_positives} positive samples and {num_cand_negatives} candidate fire-season negatives.")

    if num_positives == 0:
        print("[WARNING] Zero positive fire samples matched weather grid-cells. Dataset will be empty.", file=sys.stderr)
        return

    # Sample negatives
    random.seed(args.seed)
    target_negatives = int(num_positives * args.negative_ratio)
    if len(candidate_negatives) > target_negatives:
        sampled_negatives = random.sample(candidate_negatives, target_negatives)
    else:
        sampled_negatives = candidate_negatives

    combined_dataset = positives + sampled_negatives
    random.shuffle(combined_dataset)

    # Sort primarily by date for clean viewing
    combined_dataset.sort(key=lambda x: x["date"])

    fieldnames = [
        "date",
        "latitude",
        "longitude",
        "temperature",
        "relative_humidity",
        "wind_speed",
        "precipitation",
        "precip_7d_sum",
        "precip_7d_mean",
        "days_since_rain",
        "month",
        "day_of_year",
        "fire_occurred",
    ]

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(combined_dataset)

    total_unsampled_cells = num_positives + num_cand_negatives
    true_class_ratio = (
        round(num_positives / total_unsampled_cells, 6)
        if total_unsampled_cells > 0
        else 0.0
    )

    meta_path = output_path.with_name(f"{output_path.stem}_meta.json")
    metadata = {
        "num_positives": num_positives,
        "num_unsampled_negatives": num_cand_negatives,
        "total_unsampled_grid_cell_days": total_unsampled_cells,
        "num_sampled_negatives": len(sampled_negatives),
        "total_dataset_rows": len(combined_dataset),
        "negative_ratio": args.negative_ratio,
        "true_class_ratio": true_class_ratio,
        "fire_season_months": sorted(list(fire_months)),
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print("\n" + "=" * 60)
    print("DATASET CONSTRUCTION SUMMARY")
    print("=" * 60)
    print(f"Positive fire days         : {num_positives}")
    print(f"Sampled negative days      : {len(sampled_negatives)}")
    print(f"Total unsampled cell-days  : {total_unsampled_cells}")
    print(f"Computed true class ratio  : {true_class_ratio} ({round(true_class_ratio * 100, 2)}%)")
    print(f"Sampled dataset size       : {len(combined_dataset)}")
    print(f"Sampled Class Balance      : {round(num_positives / len(combined_dataset) * 100, 1)}% positive")
    print("=" * 60)
    print(f"[SUCCESS] Dataset successfully written to: {output_path}")
    print(f"[SUCCESS] Metadata successfully written to: {meta_path}")


if __name__ == "__main__":
    main()
