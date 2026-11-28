# ML Fire & Smoke Detector (YOLO11)

This module contains the training, evaluation, and data specification pipelines for fine-tuning Ultralytics YOLO11 models specifically on fire and smoke detection datasets.

---

## 1. Dataset Preparation & Folder Layout

A generic YOLO model (e.g., pretrained on COCO) has no `fire` or `smoke` classes. To detect fire and smoke reliably, train on an annotated public dataset such as **D-Fire** or **Roboflow Fire/Smoke**.

### Recommended Datasets

1. **D-Fire Dataset**:
   - Contains over 21,000 images annotated with bounding boxes for `fire` and `smoke`.
   - Repository / source: [D-Fire on GitHub](https://github.com/gaiasd/DFireDataset)
2. **Roboflow Universe Fire & Smoke**:
   - Multiple open-access datasets exported directly in YOLO format (YOLOv8/YOLOv11 PyTorch TXT format).

### Expected Directory Layout

Place or link your dataset under `ml/fire_detector/datasets/d-fire/`:

```text
ml/fire_detector/
├── data.yaml
├── train.py
├── evaluate.py
├── train_colab.ipynb
├── hard_negatives/          <-- Challenging negative images without fire/smoke
│   └── README.md
├── runs/                    <-- Training outputs and saved weights
│   └── weights/
│       └── best.pt
└── datasets/
    └── d-fire/
        ├── images/
        │   ├── train/
        │   ├── val/
        │   └── test/
        └── labels/
            ├── train/
            ├── val/
            └── test/
```

### Download Instructions

> **Note**: Do not run automated downloads in sandboxed or headless build environments that restrict external network or disk quotas. Run downloads on your GPU training machine or Google Colab.

#### Option A: Clone D-Fire (Git)
```bash
cd ml/fire_detector/datasets
git clone https://github.com/gaiasd/DFireDataset.git d-fire
```

#### Option B: Roboflow Export (Python)
```python
# Run on your GPU workstation / Colab:
from roboflow import Roboflow
rf = Roboflow(api_key="YOUR_ROBOFLOW_API_KEY")
project = rf.workspace("roboflow-universe").project("fire-and-smoke-detection")
dataset = project.version(1).download("yolov11", location="./datasets/d-fire")
```

---

## 2. Dataset Configuration (`data.yaml`)

The dataset metadata is defined in `data.yaml`:

```yaml
path: ./datasets/d-fire
train: images/train
val: images/val
test: images/test

names:
  0: fire
  1: smoke
```

*Note: If your chosen dataset uses class 0 for smoke and class 1 for fire, ensure `names` in `data.yaml` matches your labels.*

---

## 3. Training (`train.py`)

Training requires a CUDA-compatible GPU. If running locally:

```bash
python train.py --epochs 50 --batch 16 --imgsz 640 --model yolo11n.pt --data data.yaml
```

### CLI Arguments
- `--data`: Path to `data.yaml` (default: `data.yaml`).
- `--model`: Base pretrained weights (default: `yolo11n.pt`).
- `--epochs`: Number of training epochs (default: `50`).
- `--batch`: Batch size (default: `16`).
- `--imgsz`: Input image resolution (default: `640`).
- `--device`: Target device, e.g. `0`, `0,1`, `cpu` (default: auto).
- `--project`: Output directory (default: `runs`).
- `--name`: Experiment run name (default: `train`).

The best checkpoint is copied to `runs/weights/best.pt`.

---

## 4. Hard Negatives & Evaluation (`evaluate.py`)

True fire detection requires high recall on flames, but also resilience against false positives from non-fire visual triggers.

### Hard Negatives
Place images with no fire or smoke into `ml/fire_detector/hard_negatives/`:
- Sunsets and sunrises
- Dense fog, steam, and low clouds
- Orange high-visibility jackets and clothing
- Vehicle brake and tail lights
- Red/orange autumn foliage
- Dust plumes and sandstorms
- Amber sodium streetlamps

### Run Evaluation

```bash
python evaluate.py \
  --weights runs/weights/best.pt \
  --data data.yaml \
  --hard-negatives-dir hard_negatives \
  --output eval_report.json \
  --conf 0.25
```

This runs two evaluation passes:
1. **Held-out Test Split**: Computes precision, recall, mAP50, and mAP50-95 on labeled fire/smoke ground truth.
2. **Hard Negatives Benchmark**: Measures the false-positive rate per image (fraction of negative images with at least one false alarm) and counts false detections.

Results are saved to `eval_report.json`.

---

## 5. Google Colab Training

Since model training requires a GPU, use `train_colab.ipynb`:
1. Upload `train_colab.ipynb` to Google Colab.
2. Select **Runtime > Change runtime type > T4 GPU**.
3. Run all cells to download the dataset, train `yolo11n`, and run `evaluate.py`.
4. Download the resulting `best.pt` and `eval_report.json` and place `best.pt` at `ml/fire_detector/runs/weights/best.pt`.

