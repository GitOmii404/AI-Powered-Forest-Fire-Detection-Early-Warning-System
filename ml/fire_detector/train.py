#!/usr/bin/env python3
"""
Fine-tuning script for Ultralytics YOLO11 on custom Fire & Smoke datasets.
"""

import argparse
import shutil
import sys
from pathlib import Path

from ultralytics import YOLO


def parse_args():
    parser = argparse.ArgumentParser(description="Fine-tune YOLO11 on fire and smoke dataset")
    parser.add_argument(
        "--data",
        type=str,
        default=str(Path(__file__).parent / "data.yaml"),
        help="Path to data.yaml dataset definition",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="yolo11n.pt",
        help="Base pretrained YOLO model (e.g. yolo11n.pt, yolo11s.pt)",
    )
    parser.add_argument(
        "--epochs",
        type=int,
        default=50,
        help="Number of training epochs (default: 50)",
    )
    parser.add_argument(
        "--imgsz",
        type=int,
        default=640,
        help="Input image resolution (default: 640)",
    )
    parser.add_argument(
        "--batch",
        type=int,
        default=16,
        help="Batch size (default: 16; reduce if GPU memory is constrained)",
    )
    parser.add_argument(
        "--device",
        type=str,
        default=None,
        help="CUDA device index (e.g. '0', '0,1') or 'cpu'. Defaults to auto GPU selection.",
    )
    parser.add_argument(
        "--project",
        type=str,
        default=str(Path(__file__).parent / "runs"),
        help="Root output directory for runs (default: ml/fire_detector/runs)",
    )
    parser.add_argument(
        "--name",
        type=str,
        default="train",
        help="Run name within the project directory (default: train)",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    data_path = Path(args.data).resolve()
    project_dir = Path(args.project).resolve()
    canonical_weights_dir = project_dir / "weights"
    canonical_weights_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("IGNIS CONTROL — YOLO11 Fire & Smoke Fine-Tuning")
    print("=" * 60)
    print(f"Data config : {data_path}")
    print(f"Base model  : {args.model}")
    print(f"Epochs      : {args.epochs}")
    print(f"Batch size  : {args.batch}")
    print(f"Image size  : {args.imgsz}")
    print(f"Project dir : {project_dir}")
    print("=" * 60)

    if not data_path.exists():
        print(f"ERROR: Dataset definition file '{data_path}' does not exist.", file=sys.stderr)
        print("Please configure data.yaml and ensure dataset images are available.", file=sys.stderr)
        sys.exit(1)

    print(f"Initializing YOLO model with {args.model}...")
    model = YOLO(args.model)

    train_kwargs = {
        "data": str(data_path),
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "project": str(project_dir),
        "name": args.name,
        "exist_ok": True,
        "save": True,
        "plots": True,
    }
    if args.device is not None:
        train_kwargs["device"] = args.device

    print("Beginning fine-tuning...")
    results = model.train(**train_kwargs)

    run_weights = project_dir / args.name / "weights" / "best.pt"
    target_weights = canonical_weights_dir / "best.pt"

    if run_weights.exists():
        shutil.copy2(run_weights, target_weights)
        print(f"\n[SUCCESS] Best model weights saved to: {run_weights}")
        print(f"[SUCCESS] Canonical weights available at: {target_weights}")
    else:
        print(f"\n[WARNING] Training completed but best.pt was not found at {run_weights}")

    return results


if __name__ == "__main__":
    main()
