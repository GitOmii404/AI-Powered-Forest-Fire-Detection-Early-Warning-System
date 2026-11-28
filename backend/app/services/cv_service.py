import asyncio
import logging
import os
import threading
import time
from datetime import datetime

import cv2
import numpy as np
from ultralytics import YOLO

from app.core.config import settings
from app.services.websocket_manager import manager

logger = logging.getLogger(__name__)


class CVService:
    """
    Computer Vision threat confirmation service.

    Supports:
    1. Custom fine-tuned YOLO fire and smoke detection model.
    2. Heuristic HSV color-thresholding fallback when trained weights are missing.
    3. Gaussian Mixture Model (GMM) motion segmentation for academic comparison.
    4. Consecutive-frame positive verification to suppress transient false alarms.
    """

    def __init__(self):
        self._yolo_model = None
        self._gmm_subtractor = None

        # Camera states
        self.camera_active = False
        self._camera_thread = None
        self.active_detector = "yolo"  # "yolo" or "gmm"

        # Frame history for false alarm suppression
        self.consecutive_fire_frames = 0

    def reset_state(self):
        """Resets consecutive frame counter and runtime states."""
        self.consecutive_fire_frames = 0

    @property
    def yolo_model(self):
        """
        Loads the trained YOLO fire/smoke model from DETECTION_MODEL_NAME.
        If weights are not found and DETECTION_FIRE_MODEL_REQUIRED is True, raises FileNotFoundError.
        Otherwise logs a warning and returns None (triggering HSV color fallback).
        """
        if self._yolo_model is None:
            weights_path = settings.DETECTION_MODEL_NAME
            if not os.path.exists(weights_path):
                if settings.DETECTION_FIRE_MODEL_REQUIRED:
                    raise FileNotFoundError(
                        f"Fire/smoke detection weights not found at '{weights_path}'. "
                        "Train the model via /ml/fire_detector/train.py or set "
                        "DETECTION_FIRE_MODEL_REQUIRED=False."
                    )
                logger.warning(
                    f"Fire/smoke detection weights not found at '{weights_path}'. "
                    "YOLO detector will fallback to heuristic color detection."
                )
                return None

            logger.info(f"Loading custom fire/smoke YOLO model from {weights_path}...")
            self._yolo_model = YOLO(weights_path)
        return self._yolo_model

    @yolo_model.setter
    def yolo_model(self, model):
        self._yolo_model = model

    @property
    def gmm_subtractor(self):
        if self._gmm_subtractor is None:
            logger.info("Initializing Gaussian Mixture Model (GMM) Subtractor...")
            self._gmm_subtractor = cv2.createBackgroundSubtractorMOG2(
                history=500, varThreshold=25, detectShadows=True
            )
        return self._gmm_subtractor

    def _compute_texture_variance(self, roi_bgr: np.ndarray) -> float:
        """
        Computes the intensity variance within an ROI.
        Real fire has high variance due to flickering luminance;
        uniform surfaces like wood, soil, or fabric have low variance.
        """
        if roi_bgr.size == 0:
            return 0.0
        gray = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2GRAY)
        return float(np.var(gray))

    def _fire_pixel_density(self, hsv_roi: np.ndarray) -> float:
        """
        Returns the fraction of pixels in the ROI that match strict fire colors.
        """
        if hsv_roi.size == 0:
            return 0.0
        mask1 = cv2.inRange(hsv_roi, np.array([0, 150, 200]), np.array([10, 255, 255]))
        mask2 = cv2.inRange(hsv_roi, np.array([170, 150, 200]), np.array([180, 255, 255]))
        fire_pixels = cv2.countNonZero(cv2.bitwise_or(mask1, mask2))
        total_pixels = hsv_roi.shape[0] * hsv_roi.shape[1]
        return fire_pixels / total_pixels if total_pixels > 0 else 0.0

    def detect_fire_smoke_by_color(self, frame: np.ndarray) -> list:
        """
        Heuristic HSV color-based segmentation to find candidate fire and smoke contours.

        NOTE: This is a rule-based fallback / secondary signal, NOT a machine learning
        model. It performs color thresholding, density filtering, and texture variance
        checks. Used when trained YOLO weights are not available.
        """
        detections = []
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        frame_area = frame.shape[0] * frame.shape[1]

        # 1. Fire color boundaries — bright red/orange
        lower_red1 = np.array([0, 150, 200])
        upper_red1 = np.array([10, 255, 255])
        lower_red2 = np.array([170, 150, 200])
        upper_red2 = np.array([180, 255, 255])
        lower_orange = np.array([10, 180, 220])
        upper_orange = np.array([20, 255, 255])

        mask_red1 = cv2.inRange(hsv, lower_red1, upper_red1)
        mask_red2 = cv2.inRange(hsv, lower_red2, upper_red2)
        mask_orange = cv2.inRange(hsv, lower_orange, upper_orange)
        fire_mask = cv2.bitwise_or(mask_red1, mask_red2)
        fire_mask = cv2.bitwise_or(fire_mask, mask_orange)

        # 2. Smoke color boundaries — achromatic gray
        lower_smoke = np.array([0, 0, 120])
        upper_smoke = np.array([180, 30, 200])
        smoke_mask = cv2.inRange(hsv, lower_smoke, upper_smoke)

        # Morphological clean up
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
        fire_mask = cv2.morphologyEx(fire_mask, cv2.MORPH_CLOSE, kernel)
        fire_mask = cv2.morphologyEx(fire_mask, cv2.MORPH_OPEN, kernel)
        smoke_mask = cv2.morphologyEx(smoke_mask, cv2.MORPH_CLOSE, kernel)
        smoke_mask = cv2.morphologyEx(smoke_mask, cv2.MORPH_OPEN, kernel)

        # Fire Contours
        contours_fire, _ = cv2.findContours(fire_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours_fire:
            area = cv2.contourArea(cnt)
            if area < 150:
                continue

            x, y, w, h = cv2.boundingRect(cnt)
            if frame_area > 40000 and (w * h) > frame_area * 0.8:
                continue

            roi_hsv = hsv[y:y+h, x:x+w]
            density = self._fire_pixel_density(roi_hsv)
            if density < 0.20:
                continue

            roi_bgr = frame[y:y+h, x:x+w]
            variance = self._compute_texture_variance(roi_bgr)
            # High-density pure flame (density >= 0.8) or natural flickering fire texture (variance >= 800)
            if variance < 800 and density < 0.80:
                continue

            raw_conf = 0.50 + (density * 0.3) + min(area / 100000.0, 0.15)
            confidence = float(min(round(raw_conf, 2), 0.95))

            detections.append({
                "class": "fire",
                "box": [x, y, x + w, y + h],
                "confidence": confidence,
                "source": "color_fallback",
            })

        # Smoke Contours
        contours_smoke, _ = cv2.findContours(smoke_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours_smoke:
            area = cv2.contourArea(cnt)
            if area < 1000:
                continue

            x, y, w, h = cv2.boundingRect(cnt)
            if (w * h) > frame_area * 0.6:
                continue

            roi_hsv = hsv[y:y+h, x:x+w]
            smoke_pixels = cv2.countNonZero(cv2.inRange(roi_hsv, lower_smoke, upper_smoke))
            total_pixels = w * h
            smoke_density = smoke_pixels / total_pixels if total_pixels > 0 else 0.0
            if smoke_density < 0.30:
                continue

            raw_conf = 0.40 + (smoke_density * 0.35) + min(area / 200000.0, 0.15)
            confidence = float(min(round(raw_conf, 2), 0.90))

            detections.append({
                "class": "smoke",
                "box": [x, y, x + w, y + h],
                "confidence": confidence,
                "source": "color_fallback",
            })

        return detections

    def run_yolo_detector(self, frame: np.ndarray) -> tuple[list, float, str]:
        """
        Runs inference using the fine-tuned fire/smoke YOLO model.
        Extracts fire and smoke classes directly from model predictions.
        Falls back to HSV color detection if trained weights are not available.
        """
        t_start = time.time()
        detections = []
        detector_label = "YOLO"

        model = self.yolo_model
        if model is None:
            # Fallback when weights are absent
            raw_detections = self.detect_fire_smoke_by_color(frame)
            detections.extend(raw_detections)
            detector_label = "HSV Fallback"
        else:
            # Inspect model classes
            names = model.names or {}
            class_map = {idx: str(name).lower() for idx, name in names.items()}
            has_fire_classes = any("fire" in c or "smoke" in c for c in class_map.values())

            if not has_fire_classes:
                if settings.DETECTION_FIRE_MODEL_REQUIRED:
                    raise ValueError(
                        f"Loaded model at '{settings.DETECTION_MODEL_NAME}' does not have fire or smoke classes. "
                        f"Classes present: {names}"
                    )
                logger.warning(
                    f"Model at '{settings.DETECTION_MODEL_NAME}' has no fire/smoke classes. "
                    "Falling back to HSV color detection."
                )
                raw_detections = self.detect_fire_smoke_by_color(frame)
                detections.extend(raw_detections)
                detector_label = "HSV Fallback"
            else:
                # Run YOLO inference
                results = model(frame, conf=settings.DETECTION_CONF_THRESHOLD, verbose=False)
                for r in results:
                    for box in r.boxes:
                        cls_id = int(box.cls[0])
                        cls_name = class_map.get(cls_id, str(cls_id))
                        if "fire" in cls_name or "smoke" in cls_name:
                            xy = box.xyxy[0]
                            coords = [int(v) for v in (xy.tolist() if hasattr(xy, "tolist") else xy)]
                            conf = float(box.conf[0])
                            detections.append({
                                "class": cls_name,
                                "box": coords,
                                "confidence": round(conf, 4),
                                "source": "yolo",
                            })

        elapsed = time.time() - t_start
        fps = 1.0 / elapsed if elapsed > 0 else 0.0
        return detections, round(fps, 2), detector_label

    def run_gmm_detector(self, frame: np.ndarray) -> tuple[list, float, str]:
        """
        Runs Gaussian Mixture Model (GMM) motion/color detector for research comparison.
        """
        t_start = time.time()
        fg_mask = self.gmm_subtractor.apply(frame)

        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(fg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        detections = []
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area > 200:
                x, y, w, h = cv2.boundingRect(cnt)
                roi_hsv = hsv[y:y+h, x:x+w]

                lower_red1 = np.array([0, 100, 100])
                upper_red1 = np.array([15, 255, 255])
                fire_pixels = cv2.countNonZero(cv2.inRange(roi_hsv, lower_red1, upper_red1))

                lower_gray = np.array([0, 0, 70])
                upper_gray = np.array([180, 40, 220])
                smoke_pixels = cv2.countNonZero(cv2.inRange(roi_hsv, lower_gray, upper_gray))

                total_pixels = w * h
                if fire_pixels / total_pixels > 0.05:
                    detections.append({
                        "class": "fire (GMM)",
                        "box": [x, y, x + w, y + h],
                        "confidence": float(round(0.50 + (fire_pixels / total_pixels) * 0.5, 2)),
                        "source": "gmm",
                    })
                elif smoke_pixels / total_pixels > 0.10:
                    detections.append({
                        "class": "smoke (GMM)",
                        "box": [x, y, x + w, y + h],
                        "confidence": float(round(0.40 + (smoke_pixels / total_pixels) * 0.5, 2)),
                        "source": "gmm",
                    })

        elapsed = time.time() - t_start
        fps = 1.0 / elapsed if elapsed > 0 else 0.0
        return detections, round(fps, 2), "GMM Research"

    def _draw_annotations(
        self,
        frame: np.ndarray,
        detections: list,
        fps: float,
        detector_label: str,
        is_candidate_fire: bool = False,
    ) -> np.ndarray:
        annotated = frame.copy()
        for d in detections:
            x1, y1, x2, y2 = d["box"]
            conf_pct = int(d["confidence"] * 100)
            cls_name = d["class"]

            if d.get("source") == "color_fallback":
                lbl = f"{cls_name} (HSV Fallback) {conf_pct}%"
            else:
                lbl = f"{cls_name} {conf_pct}%"

            if "fire" in cls_name.lower():
                color = (0, 0, 255)
            elif "smoke" in cls_name.lower():
                color = (128, 128, 128)
            else:
                color = (0, 255, 0)

            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
            cv2.putText(
                annotated,
                lbl,
                (x1, max(15, y1 - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                2,
            )

        # Honest overlay without "(YOLO11 Production)"
        cv2.putText(
            annotated,
            f"FPS: {fps:.2f} ({detector_label})",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 255),
            2,
        )

        if is_candidate_fire:
            cv2.putText(
                annotated,
                f"Candidate fire ({self.consecutive_fire_frames}/{settings.DETECTION_CONSECUTIVE_FRAMES_THRESHOLD})",
                (10, 55),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (0, 165, 255),
                2,
            )

        return annotated

    def process_frame(
        self,
        frame: np.ndarray,
        detector_type: str = None,
        enforce_consecutive: bool = False,
    ) -> tuple[np.ndarray, list, float]:
        """
        Main processing method for an image frame.

        Parameters:
        - frame: BGR input image.
        - detector_type: 'yolo' or 'gmm' (default: active_detector).
        - enforce_consecutive: If True, requires DETECTION_CONSECUTIVE_FRAMES_THRESHOLD
          consecutive positive frames before reporting fire (to suppress single-frame false alarms).
          If False (e.g. single image uploads), reports detections immediately.
        """
        dtype = detector_type or self.active_detector

        if dtype == "gmm":
            raw_detections, fps, label = self.run_gmm_detector(frame)
        else:
            raw_detections, fps, label = self.run_yolo_detector(frame)

        raw_has_fire = any("fire" in d["class"].lower() for d in raw_detections)
        threshold = max(1, settings.DETECTION_CONSECUTIVE_FRAMES_THRESHOLD)

        if raw_has_fire:
            self.consecutive_fire_frames += 1
        else:
            self.consecutive_fire_frames = 0

        is_candidate_only = False
        if enforce_consecutive:
            if raw_has_fire and self.consecutive_fire_frames < threshold:
                # Fire detected in frame, but consecutive threshold not yet reached
                is_candidate_only = True
                final_detections = [d for d in raw_detections if "fire" not in d["class"].lower()]
            else:
                final_detections = raw_detections
        else:
            final_detections = raw_detections

        annotated_frame = self._draw_annotations(
            frame=frame,
            detections=final_detections,
            fps=fps,
            detector_label=label,
            is_candidate_fire=is_candidate_only,
        )

        return annotated_frame, final_detections, fps

    def start_webcam_stream(self, detector_type: str = "yolo"):
        """Starts the background camera loop."""
        if self.camera_active:
            return {"status": "already_active", "detector": self.active_detector}

        self.camera_active = True
        self.active_detector = detector_type
        self.consecutive_fire_frames = 0
        self._camera_thread = threading.Thread(target=self._camera_loop, daemon=True)
        self._camera_thread.start()
        logger.info(f"Camera stream thread started using {detector_type} detector.")
        return {"status": "started", "detector": detector_type}

    def stop_webcam_stream(self):
        """Stops the camera stream thread."""
        if not self.camera_active:
            return {"status": "inactive"}

        self.camera_active = False
        if self._camera_thread:
            self._camera_thread.join(timeout=2.0)
        self.consecutive_fire_frames = 0
        logger.info("Camera stream thread stopped.")
        return {"status": "stopped"}

    def _camera_loop(self):
        """
        Background loop for camera frames.
        Enforces consecutive-frame fire validation to suppress one-frame false alarms.
        """
        is_mock = False
        cap = None

        if os.environ.get("MOCK_CAMERA", "false").lower() in ["1", "true", "yes"]:
            is_mock = True
        else:
            try:
                cap = cv2.VideoCapture(0)
                if not cap.isOpened():
                    logger.warning("No physical camera detected. Falling back to synthetic forest generator.")
                    is_mock = True
            except Exception:
                is_mock = True

        frame_counter = 0
        webcam_filename = "webcam_frame.jpg"
        webcam_filepath = os.path.join(settings.DETECTION_OUTPUT_DIR, webcam_filename)
        os.makedirs(settings.DETECTION_OUTPUT_DIR, exist_ok=True)

        while self.camera_active:
            if is_mock or cap is None:
                # Generate synthetic forest frame
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                frame[:, :, 1] = 90
                frame[:, :, 0] = 30
                frame[:, :, 2] = 40

                for i in range(10):
                    cv2.circle(frame, (i * 70 + 30, 420), 40, (15, 120, 20), -1)
                    cv2.rectangle(frame, (i * 70 + 25, 420), (i * 70 + 35, 480), (19, 42, 60), -1)

                fire_center_x = int(320 + 150 * np.sin(frame_counter * 0.1))
                fire_center_y = int(300 + 30 * np.cos(frame_counter * 0.2))
                cv2.circle(frame, (fire_center_x, fire_center_y), 30, (0, 165, 255), -1)
                cv2.circle(frame, (fire_center_x, fire_center_y + 10), 15, (0, 0, 255), -1)

                smoke_center_x = fire_center_x + int(10 * np.sin(frame_counter * 0.3))
                smoke_center_y = fire_center_y - 60
                cv2.circle(frame, (smoke_center_x, smoke_center_y), 45, (150, 150, 150), -1)

                time.sleep(0.04)
            else:
                ret, frame = cap.read()
                if not ret:
                    time.sleep(0.1)
                    continue

            frame_counter += 1

            # Streaming feeds enforce consecutive frame verification
            annotated_frame, detections, fps = self.process_frame(
                frame, self.active_detector, enforce_consecutive=True
            )

            cv2.imwrite(webcam_filepath, annotated_frame)

            try:
                loop = asyncio.get_running_loop()
                loop.create_task(manager.broadcast({
                    "type": "camera_stream",
                    "detector": self.active_detector,
                    "image_url": f"/static/annotated/{webcam_filename}?t={time.time()}",
                    "detections": detections,
                    "fps": fps,
                    "timestamp": datetime.utcnow().isoformat(),
                }))
            except RuntimeError:
                pass

        if cap is not None and not is_mock:
            cap.release()


cv_service = CVService()
