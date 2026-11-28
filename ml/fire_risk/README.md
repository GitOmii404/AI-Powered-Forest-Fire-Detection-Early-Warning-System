# Real Fire Risk Model Pipeline (NASA FIRMS + Open-Meteo)

This module builds, trains, and evaluates a real-world Gradient Boosting fire danger classifier using satellite active fire observations and historical meteorological data.

---

## 1. Scientific Methodology & Data Pipeline

```mermaid
flowchart LR
    A["NASA FIRMS API\n(VIIRS 375m Active Fires)"] --> C["build_dataset.py\n(Lag Features & Negatives)"]
    B["Open-Meteo API\n(Historical Daily Weather)"] --> C
    C --> D["train.py\n(Time-Split Gradient Boosting)"]
    D --> E["fire_risk_gbm.joblib\n(Model Artifact)"]
    D --> F["model_report.json\n(PR-AUC & Calibration)"]
```

1. **NASA FIRMS Active Fires (`fetch_firms.py`)**:
   - Queries historical VIIRS 375 m active fire detections (SNPP or NOAA-20/21) across a geographical bounding box (default: Maharashtra, India: `72.6,15.6,80.9,22.0`).
   - Requires a free NASA FIRMS MAP KEY: [Get free key](https://firms.modaps.eosdis.nasa.gov/api/map_key/).
2. **Open-Meteo Historical Weather (`fetch_weather.py`)**:
   - Downloads daily surface weather (maximum temperature, mean relative humidity, max wind speed, precipitation sum) across spatial grid centroids in the target region.
   - Completely open access (no API key needed).
3. **Dataset Engineering (`build_dataset.py`)**:
   - **Positives**: Grid-cell-days with at least one confirmed satellite fire detection.
   - **Negatives**: Grid-cell-days with zero fire detections, sampled strictly from fire-season dry months (February through May).
   - **Feature Engineering**:
     - `precip_7d_sum`: Cumulative rainfall over the prior 7 days.
     - `days_since_rain`: Consecutive dry days (< 1.0 mm rain) prior to the observation.
     - `temperature`, `relative_humidity`, `wind_speed`, `precipitation`, `month`, `day_of_year`.
4. **Time-Split Gradient Boosting (`train.py`)**:
   - Uses `HistGradientBoostingClassifier` (LightGBM-style histogram boosting).
   - **Strict Time Split**: Trains on earlier historical years and evaluates exclusively on the latest held-out year to prevent temporal data leakage.
   - Computes Precision, Recall, Precision-Recall AUC (PR-AUC), ROC-AUC, and calibration curves.

---

## 2. Step-by-Step Execution

### Step 1: Set NASA FIRMS Key & Fetch Satellite Fires
```bash
# Set your free key
export FIRMS_MAP_KEY="your_firms_map_key" # Linux/macOS
$env:FIRMS_MAP_KEY="your_firms_map_key"   # PowerShell

python fetch_firms.py --start-date 2021-01-01 --end-date 2023-12-31
```

### Step 2: Fetch Historical Weather
```bash
python fetch_weather.py --start-date 2021-01-01 --end-date 2023-12-31 --grid-step 0.5
```

### Step 3: Build Dataset
```bash
python build_dataset.py --negative-ratio 2.0 --grid-step 0.5
```

### Step 4: Train and Evaluate Model
```bash
python train.py --threshold 0.5 --max-iter 150
```

The trained model is serialized to `ml/fire_risk/models/fire_risk_gbm.joblib` and evaluation metrics are written to `ml/fire_risk/model_report.json`.

---

## 3. Critical Limitations & Operational Scope

### Agricultural Burning in VIIRS Satellite Detections
- NASA FIRMS VIIRS 375 m detections observe mid-infrared thermal anomalies across all land covers.
- In regional agricultural belts (e.g., western and central India), a large portion of detected thermal signatures corresponds to **crop residue burning** (post-harvest stubble burning, sugarcane trash clearing), prescribed burning, or industrial kilns—not wild uncontrolled forest fires.
- Satellite observations are fire **occurrence proxies**, not verified forest burn scars or ground-truth structural damage.

### Regional Risk Prior vs. Ground-Level Detector
- The Gradient Boosted model trained here is a **regional environmental risk prior**, estimating the meteorological and climatological susceptibility of a geographic region to fire ignition and rapid spread based on weather parameters and precipitation deficit.
- It is **not a ground-level detector** of active fire fronts.
- In the Ignis Control architecture, the regional prior serves solely as Stage 1 (contextual background susceptibility), which is then verified by in-situ sensor telemetry (Stage 2) and visual computer vision confirmation (Stage 3).

### Probability Recalibration
- Datasets constructed via negative sampling inherently distort the observed positive base rate relative to nature.
- `train.py` executes a probability recalibration step (`--recalibrate`, using Isotonic Regression or Platt scaling) reweighted to the true estimated fire-season base rate (`--true-class-ratio`, default: 3%) on held-out temporal data.
- The pipeline reports the Brier Score loss before and after recalibration to quantify reliability and probabilistic accuracy.

### Satellite Resolution (~375 m)
- VIIRS 375 m pixel footprint: The satellite sensor detects mid-infrared thermal radiance emitted within a ~375 m x 375 m area at nadir.
- Even small fires will flag the entire 375 m pixel.

### Evaluation Honest Standard
- Random train/test splits artificially inflate metrics because weather and fire clusters are spatially and temporally autocorrelated.
- Only **time-held-out splits** reflect true operational early-warning forecast performance.
- In production, Ignis Control logs a warning when falling back to synthetic models, and refuses startup if `REQUIRE_REAL_RISK_MODEL=True` and `ENV=production`.

