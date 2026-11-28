import os
from io import BytesIO

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.database import Base
from app.core.dependencies import get_db, reset_rate_limit_state
from app.main import app as fastapi_app
from app.models.detection import Detection
from app.services.cv_service import cv_service

# Setup testing db
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_cv_ignis.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    db.query(Detection).delete()
    db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)
    if os.path.exists("./test_cv_ignis.db"):
        try:
            os.remove("./test_cv_ignis.db")
        except OSError:
            pass


@pytest.fixture
def db_session():
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture(autouse=True)
def override_db(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass
    fastapi_app.dependency_overrides[get_db] = _override_get_db
    yield
    fastapi_app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def reset_cv_state():
    """Ensure CV state is cleanly isolated between tests."""
    cv_service.reset_state()
    cv_service._yolo_model = None
    cv_service.camera_active = False
    yield
    cv_service.reset_state()
    cv_service._yolo_model = None
    cv_service.camera_active = False


client = TestClient(fastapi_app, headers={"X-API-Key": settings.API_KEY})


class MockBox:
    def __init__(self, cls_id: int, xyxy: list, conf: float):
        self.cls = [cls_id]
        self.xyxy = [xyxy]
        self.conf = [conf]


class MockResult:
    def __init__(self, boxes: list):
        self.boxes = boxes


class MockYOLOModel:
    def __init__(self, names: dict = None, boxes: list = None):
        self.names = names or {0: "fire", 1: "smoke"}
        self.boxes = boxes or []

    def __call__(self, frame, **kwargs):
        return [MockResult(self.boxes)]


def test_fallback_when_weights_missing():
    """When trained weights do not exist, cv_service should gracefully fallback to HSV."""
    cv_service._yolo_model = None
    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    frame[:, :, 1] = 120  # Green

    annotated_frame, detections, fps = cv_service.process_frame(frame, "yolo")
    assert annotated_frame is not None
    assert isinstance(detections, list)
    assert fps >= 0.0


def test_required_model_missing_raises_error(monkeypatch):
    """When DETECTION_FIRE_MODEL_REQUIRED is True and weights are missing, accessing model raises FileNotFoundError."""
    cv_service._yolo_model = None
    monkeypatch.setattr(settings, "DETECTION_FIRE_MODEL_REQUIRED", True)
    monkeypatch.setattr(settings, "DETECTION_MODEL_NAME", "non_existent_weights_path.pt")

    with pytest.raises(FileNotFoundError):
        _ = cv_service.yolo_model


def test_yolo_detection_with_mock_fire_model():
    """Verify that a trained YOLO model using fire/smoke classes directly populates detections."""
    mock_boxes = [
        MockBox(cls_id=0, xyxy=[10, 10, 50, 50], conf=0.89),
        MockBox(cls_id=1, xyxy=[60, 60, 90, 90], conf=0.75),
    ]
    mock_model = MockYOLOModel(names={0: "fire", 1: "smoke"}, boxes=mock_boxes)
    cv_service.yolo_model = mock_model

    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    detections, fps, label = cv_service.run_yolo_detector(frame)

    assert label == "YOLO"
    assert len(detections) == 2
    assert detections[0]["class"] == "fire"
    assert detections[0]["source"] == "yolo"
    assert detections[0]["confidence"] == 0.89
    assert detections[1]["class"] == "smoke"
    assert detections[1]["source"] == "yolo"


def test_consecutive_positive_frames_logic():
    """
    Test false alarm reduction:
    Frame 1 (fire): fire not reported (consecutive=1, threshold=2).
    Frame 2 (fire): fire IS reported (consecutive=2, threshold=2).
    Frame 3 (no fire): fire not reported (consecutive reset to 0).
    Frame 4 (fire): fire not reported (consecutive=1).
    """
    mock_boxes = [MockBox(cls_id=0, xyxy=[10, 10, 50, 50], conf=0.88)]
    mock_model = MockYOLOModel(names={0: "fire", 1: "smoke"}, boxes=mock_boxes)
    cv_service.yolo_model = mock_model
    cv_service.reset_state()

    frame_fire = np.zeros((100, 100, 3), dtype=np.uint8)
    frame_clear = np.zeros((100, 100, 3), dtype=np.uint8)

    # Frame 1: positive fire, but should NOT be reported yet
    _, det1, _ = cv_service.process_frame(frame_fire, "yolo", enforce_consecutive=True)
    assert not any(d["class"] == "fire" for d in det1)
    assert cv_service.consecutive_fire_frames == 1

    # Frame 2: second consecutive positive -> now reported
    _, det2, _ = cv_service.process_frame(frame_fire, "yolo", enforce_consecutive=True)
    assert any(d["class"] == "fire" for d in det2)
    assert cv_service.consecutive_fire_frames == 2

    # Frame 3: clear frame -> resets counter
    # Temporarily remove boxes to simulate clear frame
    mock_model.boxes = []
    _, det3, _ = cv_service.process_frame(frame_clear, "yolo", enforce_consecutive=True)
    assert not any(d["class"] == "fire" for d in det3)
    assert cv_service.consecutive_fire_frames == 0

    # Frame 4: fire reappears -> counter is 1, not reported
    mock_model.boxes = mock_boxes
    _, det4, _ = cv_service.process_frame(frame_fire, "yolo", enforce_consecutive=True)
    assert not any(d["class"] == "fire" for d in det4)
    assert cv_service.consecutive_fire_frames == 1


def test_process_frame_gmm():
    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    annotated_frame, detections, fps = cv_service.process_frame(frame, "gmm")
    assert annotated_frame is not None
    assert isinstance(detections, list)
    assert fps >= 0.0


def test_color_based_fire_detector():
    # Make a dummy red image representing active fire
    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    frame[:, :, 2] = 250  # Bright Red BGR

    detections = cv_service.detect_fire_smoke_by_color(frame)
    assert len(detections) > 0
    assert any(d["class"] == "fire" for d in detections)
    assert all(d["source"] == "color_fallback" for d in detections)


def test_api_upload_image(db_session):
    # Create bright red 100x100 BGR image
    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    frame[:, :, 2] = 240

    _, img_encoded = cv2.imencode('.jpg', frame)
    img_bytes = BytesIO(img_encoded.tobytes())

    response = client.post(
        "/api/v1/detections/upload-image?detector=yolo",
        files={"file": ("test.jpg", img_bytes, "image/jpeg")}
    )

    assert response.status_code == 200
    res_data = response.json()
    assert "image_url" in res_data
    assert "detections" in res_data
    assert res_data["has_fire"] is True

    # Assert written to DB
    assert db_session.query(Detection).count() > 0


def test_camera_stream_control(monkeypatch):
    # Set MOCK_CAMERA to avoid Windows hardware camera blocking
    monkeypatch.setenv("MOCK_CAMERA", "1")

    res_start = client.post("/api/v1/detections/start-camera?detector=yolo")
    assert res_start.status_code == 200
    assert res_start.json()["status"] in ["started", "already_active"]
    assert cv_service.camera_active is True

    res_stop = client.post("/api/v1/detections/stop-camera")
    assert res_stop.status_code == 200
    assert res_stop.json()["status"] in ["stopped", "inactive"]
    assert cv_service.camera_active is False


def test_upload_image_exceeds_max_size(monkeypatch):
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_BYTES", 500)
    oversized_data = b"x" * 600

    response = client.post(
        "/api/v1/detections/upload-image?detector=yolo",
        files={"file": ("large.jpg", BytesIO(oversized_data), "image/jpeg")}
    )
    assert response.status_code == 413
    assert "exceeds allowed maximum limit" in response.json()["detail"]


def test_upload_video_exceeds_max_size(monkeypatch):
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_BYTES", 1000)
    oversized_video = b"0" * 2000

    response = client.post(
        "/api/v1/detections/upload-video?detector=yolo",
        files={"file": ("large.mp4", BytesIO(oversized_video), "video/mp4")}
    )
    assert response.status_code == 413
    assert "exceeds allowed maximum limit" in response.json()["detail"]


def test_upload_rate_limiting(monkeypatch):
    reset_rate_limit_state()
    monkeypatch.setattr(settings, "RATE_LIMIT_UPLOAD_PER_MINUTE", 2)

    frame = np.zeros((20, 20, 3), dtype=np.uint8)
    _, encoded = cv2.imencode('.jpg', frame)
    data = encoded.tobytes()

    # 1st request succeeds
    r1 = client.post(
        "/api/v1/detections/upload-image?detector=yolo",
        files={"file": ("1.jpg", BytesIO(data), "image/jpeg")}
    )
    assert r1.status_code == 200

    # 2nd request succeeds
    r2 = client.post(
        "/api/v1/detections/upload-image?detector=yolo",
        files={"file": ("2.jpg", BytesIO(data), "image/jpeg")}
    )
    assert r2.status_code == 200

    # 3rd request exceeds limit
    r3 = client.post(
        "/api/v1/detections/upload-image?detector=yolo",
        files={"file": ("3.jpg", BytesIO(data), "image/jpeg")}
    )
    assert r3.status_code == 429
    assert "Upload rate limit exceeded" in r3.json()["detail"]
    reset_rate_limit_state()


def test_rest_api_key_query_param_rejected():
    """Verify REST endpoints reject API keys passed via query param, requiring X-API-Key header."""
    unauthenticated_client = TestClient(fastapi_app)
    # Query param should be rejected with 401
    resp = unauthenticated_client.get(f"/api/v1/nodes?api_key={settings.API_KEY}")
    assert resp.status_code == 401
    assert "Provide valid 'X-API-Key' header" in resp.json()["detail"]

    # Header succeeds
    resp_valid = unauthenticated_client.get("/api/v1/nodes", headers={"X-API-Key": settings.API_KEY})
    assert resp_valid.status_code == 200

