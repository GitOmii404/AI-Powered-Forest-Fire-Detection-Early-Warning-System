"""
Forest Fire Prevention Algorithm (FFPA) & Enhanced Decision Tree Algorithm (EDTA)

This module implements a hybrid danger assessment model:
1. Rule-Based Classification: Uses score-based heuristics dynamically loaded from config.py
   to compute a preliminary risk level ("SAFE", "SUSPECT", "WARNING").
2. Decision-Tree Refinement (EDTA): If the preliminary result is "SUSPECT", the module calls
   a persisted scikit-learn DecisionTreeClassifier trained on realistic synthetic forest fire data.
   - If EDTA predicts Fire (1), the reading is promoted to "WARNING".
   - If EDTA predicts No Fire (0), the reading remains "SUSPECT".

Algorithm Mechanics (EDTA):
- Features: Temperature, Humidity, Smoke ppm, Wind Speed, Flame (0 or 1)
- Model: scikit-learn DecisionTreeClassifier
- Persistence: Serialized to disk using joblib. Automatically trains and reports metrics
  (Accuracy, Precision, Recall, F1 Score, Confusion Matrix) on startup if no model exists.
"""

import logging
import os
from datetime import UTC, datetime

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

from app.core.config import settings

logger = logging.getLogger(__name__)

# Global model caches
_synthetic_model = None
_real_model = None


def get_real_model_path() -> str:
    """Returns the absolute path to the real fire risk model artifact."""
    backend_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    repo_root = os.path.dirname(backend_root)

    # Check path relative to workspace/repo root or backend root
    path_from_repo = os.path.join(repo_root, settings.REAL_RISK_MODEL_PATH)
    if os.path.exists(path_from_repo):
        return path_from_repo

    path_from_backend = os.path.join(backend_root, settings.REAL_RISK_MODEL_PATH)
    if os.path.exists(path_from_backend):
        return path_from_backend

    return path_from_repo


def get_real_model():
    """
    Attempts to load the trained real-data Gradient Boosting fire risk model.
    Returns the loaded model, or None if the file does not exist.
    """
    global _real_model
    if _real_model is not None:
        return _real_model

    real_path = get_real_model_path()
    if os.path.exists(real_path):
        try:
            logger.info("Loading real fire risk model from %s...", real_path)
            artifact = joblib.load(real_path)
            if isinstance(artifact, dict) and "model" in artifact:
                _real_model = artifact["model"]
            else:
                _real_model = artifact
            return _real_model
        except Exception as e:
            logger.error("Failed to load real model from %s: %e", real_path, e)
            return None
    return None


def get_synthetic_model() -> DecisionTreeClassifier:
    """
    Retrieves or generates the synthetic EDTA decision tree model.
    Logs an explicit warning that this model is trained on synthetic thresholds.
    """
    global _synthetic_model
    if _synthetic_model is not None:
        return _synthetic_model

    backend_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    model_path = os.path.join(backend_root, settings.PREVENTION_MODEL_PATH)

    if not os.path.exists(model_path):
        logger.info("Persisted synthetic EDTA model not found at %s. Initiating synthetic training...", model_path)
        _synthetic_model = train_and_persist_model(model_path, settings.PREVENTION_TRAIN_SAMPLES)
    else:
        logger.info("Loading persisted synthetic decision tree model from %s...", model_path)
        _synthetic_model = joblib.load(model_path)

    return _synthetic_model


def get_model():
    """
    Retrieves the active risk model. Prefers the real-data model if available,
    falling back to the synthetic EDTA decision tree.
    """
    real = get_real_model()
    if real is not None:
        return real
    return get_synthetic_model()

def _generate_synthetic_data(num_samples: int):
    """
    Generates a realistic synthetic dataset for forest fire risk classification.
    Features: Temperature, Humidity, Smoke ppm, Wind Speed, Flame (0 or 1)
    Labels: 0 (No Fire), 1 (Fire)
    """
    np.random.seed(42)  # For reproducibility

    # Compile three profiles: Safe, Suspect/Borderline, and Active Fire
    num_safe = int(num_samples * 0.5)
    num_suspect = int(num_samples * 0.3)
    num_fire = num_samples - num_safe - num_suspect

    # 1. Safe profile
    temp_safe = np.random.uniform(15.0, 31.0, num_safe)
    hum_safe = np.random.uniform(30.0, 70.0, num_safe)
    smoke_safe = np.random.uniform(0.0, 30.0, num_safe)
    wind_safe = np.random.uniform(2.0, 18.0, num_safe)
    flame_safe = np.zeros(num_safe, dtype=int)
    labels_safe = np.zeros(num_safe, dtype=int)

    # 2. Suspect profile (elevated parameters, borderline conditions)
    temp_suspect = np.random.uniform(30.0, 39.0, num_suspect)
    hum_suspect = np.random.uniform(14.0, 32.0, num_suspect)
    smoke_suspect = np.random.uniform(25.0, 78.0, num_suspect)
    wind_suspect = np.random.uniform(12.0, 34.0, num_suspect)
    flame_suspect = np.random.choice([0, 1], size=num_suspect, p=[0.95, 0.05])

    labels_suspect = np.zeros(num_suspect, dtype=int)
    for i in range(num_suspect):
        # A suspect reading is labeled as fire if there's high temperature combined with
        # low humidity and smoke, or if flame is observed.
        if (temp_suspect[i] > 35.0 and hum_suspect[i] < 20.0 and smoke_suspect[i] > 40.0) or flame_suspect[i] == 1:
            labels_suspect[i] = 1

    # 3. Active Fire profile
    temp_fire = np.random.uniform(40.0, 95.0, num_fire)
    hum_fire = np.random.uniform(2.0, 18.0, num_fire)
    smoke_fire = np.random.uniform(80.0, 1000.0, num_fire)
    wind_fire = np.random.uniform(15.0, 50.0, num_fire)
    flame_fire = np.random.choice([0, 1], size=num_fire, p=[0.15, 0.85])
    labels_fire = np.ones(num_fire, dtype=int)

    # Concatenate features and labels
    temp = np.concatenate([temp_safe, temp_suspect, temp_fire])
    hum = np.concatenate([hum_safe, hum_suspect, hum_fire])
    smoke = np.concatenate([smoke_safe, smoke_suspect, smoke_fire])
    wind = np.concatenate([wind_safe, wind_suspect, wind_fire])
    flame = np.concatenate([flame_safe, flame_suspect, flame_fire])

    X = np.stack([temp, hum, smoke, wind, flame], axis=1)
    y = np.concatenate([labels_safe, labels_suspect, labels_fire])

    return X, y

def train_and_persist_model(model_path: str, num_samples: int) -> DecisionTreeClassifier:
    """
    Generates synthetic data, trains a Decision Tree, reports performance, and persists it.
    """
    logger.info(f"Generating {num_samples} synthetic training samples...")
    X, y = _generate_synthetic_data(num_samples)

    # Split
    X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=0.2, random_state=42)

    logger.info("Training Enhanced Decision Tree Classifier...")
    clf = DecisionTreeClassifier(max_depth=5, random_state=42)
    clf.fit(X_train, y_train)

    # Validate
    y_pred = clf.predict(X_val)

    # Calculate performance metrics
    accuracy = accuracy_score(y_val, y_pred)
    precision = precision_score(y_val, y_pred)
    recall = recall_score(y_val, y_pred)
    f1 = f1_score(y_val, y_pred)
    cm = confusion_matrix(y_val, y_pred)

    # Report metrics
    report = f"""
================ EDTA Training Report ================
Model Persisted: {model_path}
Training Samples: {len(X_train)} | Validation Samples: {len(X_val)}
Accuracy: {accuracy:.4f}
Precision: {precision:.4f}
Recall: {recall:.4f}
F1 Score: {f1:.4f}
Confusion Matrix:
{cm}
======================================================
"""
    logger.info(report)
    print(report)  # Print to console for immediate visibility during startup/testing

    # Ensure directory exists
    os.makedirs(os.path.dirname(model_path), exist_ok=True)

    # Persist
    joblib.dump(clf, model_path)
    logger.info(f"Model saved to {model_path}")
    return clf

def evaluate_fire_risk(
    temperature: float,
    humidity: float,
    smoke_ppm: float,
    wind_speed: float,
    flame: bool = False,
    precipitation: float = 0.0,
    precip_7d_sum: float = 0.0,
    days_since_rain: float = 0.0,
) -> str:
    """
    Evaluates the risk of a forest fire based on environmental telemetry.

    Stage 1: Rule-based heuristic scoring dynamically loaded from config.py.
    Stage 2: If the rule score returns SUSPECT, refines the prediction using:
             - Real-data Gradient Boosting model (if present)
             - Synthetic EDTA Decision Tree fallback (with logged warning)
             In production with REQUIRE_REAL_RISK_MODEL=True, refuses execution if real model is absent.
    """
    danger_score = 0

    # 1. Temperature Check
    if temperature >= settings.PREVENTION_TEMP_WARNING:
        danger_score += settings.PREVENTION_WEIGHT_TEMP_WARNING
    elif temperature >= settings.PREVENTION_TEMP_SUSPECT:
        danger_score += settings.PREVENTION_WEIGHT_TEMP_SUSPECT

    # 2. Humidity Check
    if humidity <= settings.PREVENTION_HUMIDITY_WARNING:
        danger_score += settings.PREVENTION_WEIGHT_HUMIDITY_WARNING
    elif humidity <= settings.PREVENTION_HUMIDITY_SUSPECT:
        danger_score += settings.PREVENTION_WEIGHT_HUMIDITY_SUSPECT

    # 3. Smoke Check
    if smoke_ppm >= settings.PREVENTION_SMOKE_WARNING:
        danger_score += settings.PREVENTION_WEIGHT_SMOKE_WARNING
    elif smoke_ppm >= settings.PREVENTION_SMOKE_SUSPECT:
        danger_score += settings.PREVENTION_WEIGHT_SMOKE_SUSPECT

    # 4. Wind Speed Check
    if wind_speed >= settings.PREVENTION_WIND_WARNING:
        danger_score += settings.PREVENTION_WEIGHT_WIND_WARNING
    elif wind_speed >= settings.PREVENTION_WIND_SUSPECT:
        danger_score += settings.PREVENTION_WEIGHT_WIND_SUSPECT

    # 5. Classify threat level based on accumulated score
    if danger_score >= settings.PREVENTION_SCORE_WARNING_THRESHOLD:
        return "WARNING"
    elif danger_score >= settings.PREVENTION_SCORE_SUSPECT_THRESHOLD:
        # Stage 2: Refine SUSPECT verdict using ML model
        real_clf = get_real_model()
        if real_clf is not None:
            now = datetime.now(UTC)
            num_features = getattr(real_clf, "n_features_in_", 8)
            if num_features == 5:
                features = [[temperature, humidity, smoke_ppm, wind_speed, int(flame)]]
            else:
                features = [[
                    temperature,
                    humidity,
                    wind_speed,
                    precipitation,
                    precip_7d_sum,
                    days_since_rain,
                    now.month,
                    now.timetuple().tm_yday,
                ]]
            prediction = real_clf.predict(features)[0]
            return "WARNING" if prediction == 1 else "SUSPECT"
        else:
            if settings.ENV.lower() == "production" and settings.REQUIRE_REAL_RISK_MODEL:
                raise RuntimeError(
                    f"Production risk evaluation blocked: real fire risk model not found at '{get_real_model_path()}' "
                    "and REQUIRE_REAL_RISK_MODEL=True."
                )

            logger.warning(
                "SUSPECT risk evaluated using SYNTHETIC EDTA decision tree. "
                "Real model not found at '%s'. Do not silently use synthetic data in production.",
                get_real_model_path(),
            )
            synth_clf = get_synthetic_model()
            features = [[temperature, humidity, smoke_ppm, wind_speed, int(flame)]]
            prediction = synth_clf.predict(features)[0]
            return "WARNING" if prediction == 1 else "SUSPECT"
    else:
        return "SAFE"
