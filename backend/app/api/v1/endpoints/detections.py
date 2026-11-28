import json
import logging
import os
import uuid
from typing import List, Optional

import cv2
import numpy as np
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.dependencies import check_upload_rate_limit, get_db
from app.models.detection import Detection
from app.schemas.detection import DetectionCreate, DetectionResponse
from app.services.cv_service import cv_service

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/", response_model=List[DetectionResponse])
def get_detections(
    limit: int = Query(50, ge=1, le=200, description="Max detections to return"),
    offset: int = Query(0, ge=0, description="Detections to skip"),
    db: Session = Depends(get_db)
):
    """
    Get historical AI model detections of smoke and fire in camera feeds with limit/offset pagination.
    """
    return db.query(Detection).order_by(Detection.created_at.desc()).offset(offset).limit(limit).all()

@router.post("/", response_model=DetectionResponse, status_code=status.HTTP_201_CREATED)
def create_detection(detection: DetectionCreate, db: Session = Depends(get_db)):
    """
    Register a new AI image detection event manually.
    """
    new_detection = Detection(
        node_id=detection.node_id,
        image_url=detection.image_url,
        has_fire=detection.has_fire,
        has_smoke=detection.has_smoke,
        confidence=detection.confidence,
        bounding_boxes=detection.bounding_boxes
    )
    db.add(new_detection)
    db.commit()
    db.refresh(new_detection)
    return new_detection

@router.post("/upload-image", dependencies=[Depends(check_upload_rate_limit)])
async def upload_image(
    file: UploadFile = File(...),
    detector: str = "yolo",
    node_id: Optional[str] = "manual-upload",
    db: Session = Depends(get_db)
):
    """
    Accepts an image upload, processes it using YOLOv11 or GMM,
    saves the annotated image, and persists the detection event in the database.
    """
    if detector not in ["yolo", "gmm"]:
        raise HTTPException(status_code=400, detail="Invalid detector type. Choose 'yolo' or 'gmm'")

    contents = await file.read()
    if len(contents) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Image upload size exceeds allowed maximum limit of {settings.MAX_UPLOAD_SIZE_BYTES} bytes."
        )

    try:
        # Decode uploaded image bytes
        nparr = np.frombuffer(contents, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if img is None:
            raise HTTPException(status_code=400, detail="Failed to decode image file.")

        # Process frame
        annotated_img, detections, fps = cv_service.process_frame(img, detector)

        # Save annotated image
        os.makedirs(settings.DETECTION_OUTPUT_DIR, exist_ok=True)
        filename = f"annotated_{uuid.uuid4().hex}.jpg"
        filepath = os.path.join(settings.DETECTION_OUTPUT_DIR, filename)
        cv2.imwrite(filepath, annotated_img)

        # Analyze detections
        has_fire = any("fire" in d["class"] for d in detections)
        has_smoke = any("smoke" in d["class"] for d in detections)
        max_conf = max([d["confidence"] for d in detections]) if detections else 0.0
        boxes = [d["box"] for d in detections]

        # Log event in SQL
        db_detection = Detection(
            node_id=node_id,
            image_url=f"/static/annotated/{filename}",
            has_fire=has_fire,
            has_smoke=has_smoke,
            confidence=round(max_conf, 2),
            bounding_boxes=json.dumps(boxes)
        )
        db.add(db_detection)
        db.commit()
        db.refresh(db_detection)

        return {
            "id": db_detection.id,
            "detector": detector,
            "image_url": db_detection.image_url,
            "detections": detections,
            "fps": fps,
            "has_fire": has_fire,
            "has_smoke": has_smoke,
            "created_at": db_detection.created_at.isoformat()
        }
    except Exception as e:
        logger.error(f"Error processing image upload: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Image upload process failed: {str(e)}")

def process_video_background(temp_in: str, path_out: str, detector: str, node_id: str, db_url: str):
    """
    Synchronous background worker to process video frame by frame and log stats in SQLite.
    """
    from app.core.database import SessionLocal

    cap = cv2.VideoCapture(temp_in)
    if not cap.isOpened():
        logger.error(f"Failed to open video {temp_in}")
        return

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(path_out, fourcc, fps, (width, height))

    total_detections = []

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        annotated_frame, frame_detections, _ = cv_service.process_frame(frame, detector, enforce_consecutive=True)
        total_detections.extend(frame_detections)
        out.write(annotated_frame)

    cap.release()
    out.release()

    # Clean up temp file
    if os.path.exists(temp_in):
        os.remove(temp_in)

    # Persist summary event in DB
    has_fire = any("fire" in d["class"] for d in total_detections)
    has_smoke = any("smoke" in d["class"] for d in total_detections)
    max_conf = max([d["confidence"] for d in total_detections]) if total_detections else 0.0

    db = SessionLocal()
    try:
        db_detection = Detection(
            node_id=node_id,
            image_url=f"/static/annotated/{os.path.basename(path_out)}",
            has_fire=has_fire,
            has_smoke=has_smoke,
            confidence=round(max_conf, 2),
            bounding_boxes=json.dumps([])
        )
        db.add(db_detection)
        db.commit()
    finally:
        db.close()

@router.post("/upload-video", dependencies=[Depends(check_upload_rate_limit)])
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    detector: str = "yolo",
    node_id: Optional[str] = "manual-upload"
):
    """
    Accepts a video file, schedules background frame-by-frame annotation processing,
    and returns immediately with the eventual public URL.
    """
    if detector not in ["yolo", "gmm"]:
        raise HTTPException(status_code=400, detail="Invalid detector type. Choose 'yolo' or 'gmm'")

    os.makedirs(settings.DETECTION_OUTPUT_DIR, exist_ok=True)

    # Pre-allocate output filename
    video_id = uuid.uuid4().hex
    out_filename = f"annotated_{video_id}.mp4"
    out_filepath = os.path.join(settings.DETECTION_OUTPUT_DIR, out_filename)

    # Save input stream to temp folder while enforcing maximum upload size
    temp_filename = f"temp_{video_id}_{file.filename}"
    temp_filepath = os.path.join(settings.DETECTION_OUTPUT_DIR, temp_filename)

    total_bytes = 0
    chunk_size = 1024 * 1024  # 1MB
    try:
        with open(temp_filepath, "wb") as buffer:
            while True:
                chunk = await file.read(chunk_size)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > settings.MAX_UPLOAD_SIZE_BYTES:
                    buffer.close()
                    if os.path.exists(temp_filepath):
                        os.remove(temp_filepath)
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail=(
                            f"Video upload size exceeds allowed maximum limit of "
                            f"{settings.MAX_UPLOAD_SIZE_BYTES} bytes."
                        )
                    )
                buffer.write(chunk)
    except HTTPException:
        raise
    except Exception as e:
        if os.path.exists(temp_filepath):
            os.remove(temp_filepath)
        raise HTTPException(status_code=500, detail=f"Failed to save video: {e}")

    # Dispatch frame processor asynchronously
    background_tasks.add_task(
        process_video_background,
        temp_filepath,
        out_filepath,
        detector,
        node_id,
        settings.DATABASE_URL
    )

    return {
        "status": "processing",
        "video_url": f"/static/annotated/{out_filename}",
        "message": "Video processing started in background."
    }

@router.post("/start-camera")
def start_camera(detector: str = "yolo"):
    """
    Starts the live laptop webcam stream (or fallbacks to synthetic frame loops if no camera is connected).
    """
    return cv_service.start_webcam_stream(detector)

@router.post("/stop-camera")
def stop_camera():
    """
    Shuts down the active webcam loop and releases the hardware capturing device.
    """
    return cv_service.stop_webcam_stream()
