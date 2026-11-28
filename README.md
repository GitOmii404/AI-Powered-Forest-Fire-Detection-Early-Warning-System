# IGNIS CONTROL — Forest Guardian Command Center

IGNIS CONTROL is a hybrid AI-powered early warning command system designed to simulate, classify, and track forest fire threats. It integrates a stateful Virtual Wireless Sensor Network (WSN), a rule-based Prevention Engine (FFPA), a persisted machine learning Decision Tree Classifier (EDTA), a manual Triangular Fuzzy Logic Engine, a YOLOv11 and GMM Computer Vision Confirmation subsystem, and a Wind-based Fire Propagation Simulator.

---

## 🛰️ System Architecture

```mermaid
graph TD
    WSN[Virtual WSN Sensors] -->|Telemetry Broadcasts| FFPA[FFPA Heuristics Check]
    FFPA -->|SAFE verdict| DB[SQLite DB Logging]
    FFPA -->|SUSPECT verdict| EDTA[EDTA Decision Tree ML]
    FFPA -->|WARNING verdict| FUZZY[Fuzzy Risk Defuzzifier]
    EDTA -->|FIRE verdict| FUZZY
    EDTA -->|CLEAR verdict| DB
    FUZZY -->|High/Extreme Risk| CV[YOLOv11 CV Confirmation]
    FUZZY -->|Low/Medium Risk| DB
    CV -->|Fire/Smoke Confirmed| AL[Critical Alert DB Log]
    CV -->|Fire/Smoke Confirmed| PR[Fire Propagation Engine]
    AL -->|WebSocket Push| ReactApp[React Dashboard Visualizer]
    DB -->|WebSocket Push| ReactApp
```

---

## 🛠️ Integrated Subsystems

### 1. Hybrid Risk Pipeline (FFPA Heuristics & Real/Synthetic ML)
* **Stage 1 (FFPA Heuristics)**: Inspects telemetry for temperature, humidity, smoke, and wind peaks. Borderline levels are flagged as `SUSPECT` and routed to the ML classifier.
* **Stage 2 (ML Fire Risk Classifier)**:
  - **Real ML Model (`ml/fire_risk/models/fire_risk_gbm.joblib`)**: Gradient Boosting classifier trained on real NASA FIRMS VIIRS satellite fire observations and historical Open-Meteo weather records with lagged precipitation and days-since-rain features (pipeline in `/ml/fire_risk/`). Loaded automatically when present.
  - **Synthetic Fallback Model (`app/services/fire_decision_tree.joblib`)**: A Decision Tree trained on synthetic thresholded data (features: `[temp, hum, smoke, wind, flame]`). Used only as a fallback with explicit logged warnings. When `ENV=production` and `REQUIRE_REAL_RISK_MODEL=True`, the backend refuses to start without the real trained model file.
* **Stage 3 (Fuzzy Inference System)**: Defuzzifies inputs using triangular membership curves. Sensor weight distributions (Temp=0.25, Hum=0.25, Smoke=0.35, Wind=0.15) produce risk index verdicts (`Low`, `Medium`, `High`, `Extreme`).

### 2. YOLOv11 & GMM Computer Vision
* **Custom YOLOv11 Fire/Smoke Detector**: Fine-tuned on dedicated fire and smoke bounding box annotations (training/evaluation pipeline in `/ml/fire_detector/`). Employs `fire` and `smoke` classes directly, requiring configurable consecutive positive frames to suppress single-frame false alarms.
* **HSV Heuristic Fallback**: A rule-based color segmentation fallback with density and texture variance gating, used as a secondary check or when trained weights are absent. Clearly designated as a fallback signal and never presented as YOLO.
* **GMM Research Module**: Employs OpenCV background subtraction (`MOG2`) to segment active motion contours for comparative analysis.

### 3. Physics-Based Fire Propagation
* **Wind Alignment Vector**: Calculates cosine alignments between wind vectors and coordinates:
  $$F_{\text{wind}} = 1 + 0.05 \times W_{\text{speed}} \times \cos(\theta_{\text{wind}} - \theta_{AB})$$
* **Distance Attenuation**: Models propagation front decay via inverse-square distance:
  $$F_d = \frac{12}{d^2}$$

---

## 🚀 Execution & Launch

### Docker Orchestration (Recommended)
Launch the entire integrated environment (Backend, Frontend, static files) with hot-reload volumes:
```bash
docker-compose up --build
```
* **Frontend Dashboard**: [http://localhost:3000](http://localhost:3000)
* **FastAPI Docs Gateway**: [http://localhost:8000/docs](http://localhost:8000/docs)

---

### Local Development Setup

#### 1. Python Backend (Python 3.11 Target)
Ignis Control targets **Python 3.11** (see `.python-version` and CI matrix). Navigate to the `/backend` directory, create a virtual environment, and execute Uvicorn:
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

#### 2. React Frontend
Navigate to `/frontend` directory, install packages, and launch Vite:
```bash
cd frontend
npm install
npm run dev
```

---

## 📡 API Routing Gateways

### REST Endpoints
* `GET /api/v1/nodes/` — List all deployable virtual sensor nodes.
* `POST /api/v1/nodes/scenario?scenario=<name>` — Trigger simulation scenario weather (Normal, Heat Wave, Dry Weather, Smoke Build-up, Fire Ignition, Heavy Rain, Strong Wind).
* `GET /api/v1/alerts/` — Fetch historical log anomalies.
* `POST /api/v1/detections/upload-image` — Upload image file for YOLO/GMM evaluation.
* `POST /api/v1/detections/start-camera` — Start webcam frame capturing.
* `GET /api/v1/propagation/history` — Fetch fire propagation step logs.

### WebSocket Feeds
* `WS /api/v1/ws` — Real-time telemetry broadcasts and emergency alerts.

---

## 🧪 Testing, Linting & DevOps
* **GitHub Actions Workflow**: Runs lint checks and verify build compilations automatically upon pushes or pull requests (located in `.github/workflows/ci.yml`).
* **Python Lints**: Executed via Ruff:
  ```bash
  cd backend
  pip install ruff
  ruff check app/
  ```
* **Integration Tests**: Run the full test suite covering all WSN, prevention, fuzzy, CV, and propagation modules:
  ```bash
  cd backend
  python -m pytest tests/
  ```
