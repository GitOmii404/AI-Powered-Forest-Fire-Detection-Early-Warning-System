#!/usr/bin/env python3
"""
Evaluation script for trained YOLO11 Fire & Smoke models.

Evaluates:
(a) The held-out test split defined in data.yaml (Precision, Recall, mAP50, mAP50-95).
(b) The hard_negatives/ directory with non-fire scenes (False Positive Rate per image).
Outputs results to eval_report.json.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from ultralytics import YOLO

VALID_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


def parse_args():
    parser = argparse.ArgumentParser(description="Evaluate fire/smoke YOLO11 weights")
    parser.add_argument(
        "--weights",
        type=str,
        default=str(Path(__file__).parent / "runs" / "weights" / "best.pt"),
        help="Path to trained weights best.pt (default: ml/fire_detector/runs/weights/best.pt)",
    )
    parser.add_argument(
        "--data",
        type=str,
        default=str(Path(__file__).parent / "data.yaml"),
        help="Path to data.yaml dataset definition",
    )
    parser.add_argument(
        "--hard-negatives-dir",
        type=str,
        default=str(Path(__file__).parent / "hard_negatives"),
        help="Directory containing hard negative images with no fire (default: ml/fire_detector/hard_negatives)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=str(Path(__file__).parent / "eval_report.json"),
        help="Output JSON report path (default: ml/fire_detector/eval_report.json)",
    )
    parser.add_argument(
        "--conf",
        type=float,
        default=0.25,
        help="Confidence threshold for detections (default: 0.25)",
    )
    parser.add_argument(
        "--imgsz",
        type=int,
        default=640,
        help="Image size for validation/inference (default: 640)",
    )
    parser.add_argument(
        "--device",
        type=str,
        default=None,
        help="Target device ('cpu', '0', etc.)",
    )
    return parser.parse_args()


def evaluate_test_split(model: YOLO, data_path: Path, conf: float, imgsz: int, device: str | None = None) -> dict:
    """Runs model validation on the held-out test split."""
    if not data_path.exists():
        return {
            "error": f"data.yaml not found at '{data_path}'",
            "precision": None,
            "recall": None,
            "map50": None,
            "map50_95": None,
        }

    val_kwargs = {
        "data": str(data_path),
        "split": "test",
        "conf": conf,
        "imgsz": imgsz,
        "verbose": False,
    }
    if device is not None:
        val_kwargs["device"] = device

    print(f"Running validation on held-out test split ({data_path})...")
    metrics = model.val(**val_kwargs)

    report = {
        "precision": float(round(metrics.box.mp, 4)),
        "recall": float(round(metrics.box.mr, 4)),
        "map50": float(round(metrics.box.map50, 4)),
        "map50_95": float(round(metrics.box.map, 4)),
        "per_class": {},
    }

    # Extract per-class stats if available
    class_names = model.names
    for idx, name in class_names.items():
        try:
            p_val = float(metrics.box.p[idx]) if len(metrics.box.p) > idx else None
            r_val = float(metrics.box.r[idx]) if len(metrics.box.r) > idx else None
            ap50_val = float(metrics.box.ap50[idx]) if len(metrics.box.ap50) > idx else None
            report["per_class"][name] = {
                "precision": round(p_val, 4) if p_val is not None else None,
                "recall": round(r_val, 4) if r_val is not None else None,
                "map50": round(ap50_val, 4) if ap50_val is not None else None,
            }
        except (IndexError, KeyError, AttributeError):
            pass

    return report


def evaluate_hard_negatives(model: YOLO, hard_negatives_dir: Path, conf: float, imgsz: int, device: str | None = None) -> dict:
    """Evaluates false-positive rate on a directory of known negative images."""
    if not hard_negatives_dir.exists():
        return {
            "total_images": 0,
            "images_with_false_positives": 0,
            "false_positive_rate_per_image": 0.0,
            "total_false_detections": 0,
            "by_class": {},
            "warning": f"Directory '{hard_negatives_dir}' does not exist.",
            "per_image_details": [],
        }

    image_paths = [
        p for p in hard_negatives_dir.iterdir()
        if p.is_file() and p.suffix.lower() in VALID_IMAGE_EXTENSIONS
    ]

    total_images = len(image_paths)
    if total_images == 0:
        return {
            "total_images": 0,
            "images_with_false_positives": 0,
            "false_positive_rate_per_image": 0.0,
            "total_false_detections": 0,
            "by_class": {},
            "warning": f"No image files found in '{hard_negatives_dir}'. Place test negative images here.",
            "per_image_details": [],
        }

    print(f"Evaluating {total_images} hard negative images from '{hard_negatives_dir}'...")

    images_with_fp = 0
    total_fp_count = 0
    class_fp_counts = {}
    details = []

    for img_path in sorted(image_paths):
        pred_kwargs = {
            "source": str(img_path),
            "conf": conf,
            "imgsz": imgsz,
            "verbose": False,
        }
        if device is not None:
            pred_kwargs["device"] = device

        results = model.predict(**pred_kwargs)
        image_fps = []

        for r in results:
            for box in r.boxes:
                cls_id = int(box.cls[0])
                cls_name = model.names.get(cls_id, str(cls_id))
                score = float(box.conf[0])
                xyxy = [round(float(v), 1) for v in box.xyxy[0].tolist()]

                image_fps.append({
                    "class": cls_name,
                    "confidence": round(score, 4),
                    "box": xyxy,
                })
                class_fp_counts[cls_name] = class_fp_counts.get(cls_name, 0) + 1
                total_fp_count += 1

        if len(image_fps) > 0:
            images_with_fp += 1

        details.append({
            "image": img_path.name,
            "false_positive_count": len(image_fps),
            "detections": image_fps,
        })

    fp_rate = round(images_with_fp / total_images, 4) if total_images > 0 else 0.0

    return {
        "total_images": total_images,
        "images_with_false_positives": images_with_fp,
        "false_positive_rate_per_image": fp_rate,
        "total_false_detections": total_fp_count,
        "by_class": class_fp_counts,
        "per_image_details": details,
    }


def main():
    args = parse_args()
    weights_path = Path(args.weights).resolve()
    data_path = Path(args.data).resolve()
    hard_negatives_dir = Path(args.hard_negatives_dir).resolve()
    output_path = Path(args.output).resolve()

    print("=" * 60)
    print("IGNIS CONTROL — YOLO11 Fire & Smoke Evaluation Pipeline")
    print("=" * 60)
    print(f"Weights     : {weights_path}")
    print(f"Data config : {data_path}")
    print(f"Hard neg dir: {hard_negatives_dir}")
    print(f"Confidence  : {args.conf}")
    print(f"Output JSON : {output_path}")
    print("=" * 60)

    if not weights_path.exists():
        print(f"ERROR: Model weights not found at '{weights_path}'.", file=sys.stderr)
        print("Please train the model using train.py or place valid weights before evaluation.", file=sys.stderr)
        sys.exit(1)

    print(f"Loading weights from {weights_path}...")
    model = YOLO(str(weights_path))

    test_metrics = evaluate_test_split(model, data_path, args.conf, args.imgsz, args.device)
    hard_neg_metrics = evaluate_hard_negatives(model, hard_negatives_dir, args.conf, args.imgsz, args.device)

    report = {
        "weights_path": str(weights_path),
        "confidence_threshold": args.conf,
        "image_size": args.imgsz,
        "model_classes": model.names,
        "evaluated_at": datetime.now(UTC).isoformat(),
        "held_out_test_split": test_metrics,
        "hard_negatives_benchmark": hard_neg_metrics,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("\n" + "=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)
    if "error" in test_metrics:
        print(f"Test Split       : [SKIPPED] {test_metrics['error']}")
    else:
        print(f"Test Split mAP50 : {test_metrics.get('map50')}")
        print(f"Test Split Prec  : {test_metrics.get('precision')}")
        print(f"Test Split Recall: {test_metrics.get('recall')}")
    print("-" * 60)
    print(f"Hard Negative Imgs: {hard_neg_metrics.get('total_images')}")
    print(f"Images with FP    : {hard_neg_metrics.get('images_with_false_positives')}")
    print(f"FP Rate per Image : {hard_neg_metrics.get('false_positive_rate_per_image')}")
    print(f"Total FP Count    : {hard_neg_metrics.get('total_false_detections')}")
    print("=" * 60)
    print(f"[SUCCESS] Complete report saved to: {output_path}")


if __name__ == "__main__":
    main()
