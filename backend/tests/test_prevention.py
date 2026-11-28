import logging
import os

import pytest

from app.core.config import settings
from app.services import prevention
from app.services.prevention import evaluate_fire_risk, get_real_model_path, get_synthetic_model


class MockRealModel:
    def __init__(self, prediction: int = 1):
        self.prediction = prediction
        self.n_features_in_ = 8

    def predict(self, features):
        return [self.prediction]


@pytest.fixture(autouse=True)
def clean_model_cache():
    prevention._real_model = None
    prevention._synthetic_model = None
    yield
    prevention._real_model = None
    prevention._synthetic_model = None


def test_model_training_and_persistence():
    # Check that synthetic EDTA model loads/trains and is saved on disk
    model = get_synthetic_model()
    assert model is not None

    backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    model_path = os.path.join(backend_root, settings.PREVENTION_MODEL_PATH)
    assert os.path.exists(model_path)


def test_evaluate_fire_risk_safe():
    # Standard forest parameters (safe levels)
    result = evaluate_fire_risk(
        temperature=20.0,
        humidity=60.0,
        smoke_ppm=5.0,
        wind_speed=5.0,
        flame=False
    )
    assert result == "SAFE"


def test_evaluate_fire_risk_suspect_weather(caplog):
    # Elevated temperature and lower humidity combined
    with caplog.at_level(logging.WARNING):
        result = evaluate_fire_risk(
            temperature=settings.PREVENTION_TEMP_SUSPECT + 1.0,    # 15 pts
            humidity=settings.PREVENTION_HUMIDITY_SUSPECT - 1.0,   # 20 pts
            smoke_ppm=5.0,                                         # 0 pts
            wind_speed=5.0,                                         # 0 pts
            flame=False
        )
    # Total score = 35 (>= 30 Suspect threshold, < 60 Warning threshold).
    # Since real model is missing, falls back to synthetic EDTA tree with a logged warning
    assert result == "SUSPECT"
    assert any("SYNTHETIC EDTA decision tree" in record.message for record in caplog.records)


def test_evaluate_fire_risk_suspect_with_flame_promoted():
    # Elevated weather puts it in SUSPECT category (score = 35)
    # Synthetic EDTA predicts Fire (1) because flame is True -> Promoted to WARNING
    result = evaluate_fire_risk(
        temperature=settings.PREVENTION_TEMP_SUSPECT + 1.0,    # 15 pts
        humidity=settings.PREVENTION_HUMIDITY_SUSPECT - 1.0,   # 20 pts
        smoke_ppm=5.0,
        wind_speed=5.0,
        flame=True
    )
    assert result == "WARNING"


def test_evaluate_fire_risk_warning_smoke():
    # Very high smoke density
    result = evaluate_fire_risk(
        temperature=22.0,
        humidity=50.0,
        smoke_ppm=settings.PREVENTION_SMOKE_WARNING + 5.0,     # 60 pts
        wind_speed=5.0,
        flame=False
    )
    # Total score = 60 (>= 60 Warning threshold) -> Returns "WARNING" immediately via rules
    assert result == "WARNING"


def test_evaluate_fire_risk_warning_extreme_weather():
    # Extreme weather parameters (high temperature + dry weather + high wind speed)
    result = evaluate_fire_risk(
        temperature=settings.PREVENTION_TEMP_WARNING + 1.0,      # 30 pts
        humidity=settings.PREVENTION_HUMIDITY_WARNING - 1.0,     # 40 pts
        smoke_ppm=10.0,
        wind_speed=settings.PREVENTION_WIND_WARNING + 2.0,       # 20 pts
        flame=False
    )
    # Total score = 90 (>= 60 Warning threshold) -> Returns "WARNING"
    assert result == "WARNING"


def test_suspect_evaluates_with_real_model(monkeypatch):
    """When a real model is loaded, the SUSPECT branch queries it directly."""
    mock_real = MockRealModel(prediction=1)
    monkeypatch.setattr(prevention, "get_real_model", lambda: mock_real)

    result = evaluate_fire_risk(
        temperature=settings.PREVENTION_TEMP_SUSPECT + 1.0,
        humidity=settings.PREVENTION_HUMIDITY_SUSPECT - 1.0,
        smoke_ppm=5.0,
        wind_speed=5.0,
        flame=False
    )
    # Real model predicted 1 -> promoted to WARNING
    assert result == "WARNING"

    # Test real model predicting 0 -> remains SUSPECT
    mock_real.prediction = 0
    result_suspect = evaluate_fire_risk(
        temperature=settings.PREVENTION_TEMP_SUSPECT + 1.0,
        humidity=settings.PREVENTION_HUMIDITY_SUSPECT - 1.0,
        smoke_ppm=5.0,
        wind_speed=5.0,
        flame=False
    )
    assert result_suspect == "SUSPECT"


def test_production_refuses_synthetic_fallback(monkeypatch):
    """In production with REQUIRE_REAL_RISK_MODEL=True, missing real model raises RuntimeError."""
    monkeypatch.setattr(settings, "ENV", "production")
    monkeypatch.setattr(settings, "REQUIRE_REAL_RISK_MODEL", True)
    monkeypatch.setattr(prevention, "get_real_model", lambda: None)

    with pytest.raises(RuntimeError) as exc_info:
        _ = evaluate_fire_risk(
            temperature=settings.PREVENTION_TEMP_SUSPECT + 1.0,
            humidity=settings.PREVENTION_HUMIDITY_SUSPECT - 1.0,
            smoke_ppm=5.0,
            wind_speed=5.0,
            flame=False
        )

    assert "Production risk evaluation blocked" in str(exc_info.value)


def test_get_real_model_path():
    path = get_real_model_path()
    assert path is not None
    assert "fire_risk_gbm.joblib" in path


@pytest.mark.asyncio
async def test_lifespan_refuses_production_without_real_model(monkeypatch):
    """
    FastAPI lifespan refuses to start when ENV=production and
    REQUIRE_REAL_RISK_MODEL=True if real model is absent.
    """
    from app.main import app as test_app
    from app.main import lifespan

    monkeypatch.setattr(settings, "ENV", "production")
    monkeypatch.setattr(settings, "REQUIRE_REAL_RISK_MODEL", True)
    monkeypatch.setattr(prevention, "get_real_model_path", lambda: "non_existent_model.joblib")

    with pytest.raises(RuntimeError) as exc:
        async with lifespan(test_app):
            pass
    assert "Production startup failed" in str(exc.value)


def test_resolve_true_class_ratio_cli_override():
    import sys
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
    from ml.fire_risk.train import resolve_true_class_ratio

    ratio, source = resolve_true_class_ratio("dummy_dataset.csv", 0.045)
    assert ratio == 0.045
    assert source == "cli_argument"


def test_resolve_true_class_ratio_from_metadata(tmp_path):
    import json
    import sys
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
    from ml.fire_risk.train import resolve_true_class_ratio

    dataset_file = tmp_path / "dataset.csv"
    dataset_file.write_text("date,fire_occurred\n2023-01-01,1\n")

    meta_file = tmp_path / "dataset_meta.json"
    meta_file.write_text(json.dumps({
        "num_positives": 50,
        "total_unsampled_grid_cell_days": 2000,
        "true_class_ratio": 0.025
    }))

    ratio, source = resolve_true_class_ratio(str(dataset_file), None)
    assert ratio == 0.025
    assert "metadata" in source


def test_resolve_true_class_ratio_missing_raises_error(tmp_path):
    import sys
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
    from ml.fire_risk.train import resolve_true_class_ratio

    isolated_dataset = tmp_path / "isolated.csv"
    isolated_dataset.write_text("date,fire_occurred\n2023-01-01,0\n")

    with pytest.raises(ValueError) as exc:
        resolve_true_class_ratio(str(isolated_dataset), None)
    assert "Cannot compute true class ratio" in str(exc.value)

