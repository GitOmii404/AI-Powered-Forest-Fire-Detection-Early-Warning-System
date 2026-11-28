import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.sensor_data import SensorData

logger = logging.getLogger(__name__)


def cleanup_old_sensor_data(db: Session, retention_days: Optional[int] = None) -> int:
    """
    Purges sensor_data records that are older than retention_days.
    If retention_days is not provided, defaults to settings.SENSOR_RETENTION_DAYS.
    Returns the count of deleted records.
    """
    if retention_days is None:
        retention_days = settings.SENSOR_RETENTION_DAYS

    # Use naive UTC to match SQLite/SQLAlchemy default DateTime stored naively
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=retention_days)

    try:
        deleted_count = (
            db.query(SensorData)
            .filter(SensorData.created_at < cutoff)
            .delete(synchronize_session=False)
        )
        db.commit()
        if deleted_count > 0:
            logger.info(
                f"[RETENTION] Cleaned up {deleted_count} sensor_data records older than "
                f"{retention_days} days (cutoff: {cutoff.isoformat()})."
            )
        else:
            logger.debug(
                f"[RETENTION] No sensor_data records older than {retention_days} days to clean up."
            )
        return deleted_count
    except Exception as e:
        db.rollback()
        logger.error(f"[RETENTION] Failed to clean up expired sensor data: {e}", exc_info=True)
        raise


class RetentionService:
    """
    Background scheduler for database data retention policies.
    Runs periodically according to RETENTION_CHECK_INTERVAL_HOURS.
    """

    def __init__(self):
        self._running: bool = False
        self._task: Optional[asyncio.Task] = None

    def start(self, loop: Optional[asyncio.AbstractEventLoop] = None):
        """Starts the retention scheduler background task."""
        if self._running:
            return

        self._running = True
        target_loop = loop
        if target_loop is None:
            try:
                target_loop = asyncio.get_running_loop()
            except RuntimeError:
                target_loop = None

        if target_loop and target_loop.is_running():
            self._task = target_loop.create_task(self._retention_loop())
        else:
            logger.warning("[RETENTION] No running event loop found to schedule retention task.")

    def stop(self):
        """Stops the retention scheduler task."""
        self._running = False
        if self._task:
            self._task.cancel()
            self._task = None
        logger.info("[RETENTION] Retention service stopped.")

    async def _retention_loop(self):
        """Background loop executing the data purge job."""
        logger.info(
            f"[RETENTION] Starting retention worker (Retention: {settings.SENSOR_RETENTION_DAYS} days, "
            f"Interval: {settings.RETENTION_CHECK_INTERVAL_HOURS} hours)."
        )

        while self._running:
            try:
                # Perform cleanup
                db: Session = SessionLocal()
                try:
                    cleanup_old_sensor_data(db)
                finally:
                    db.close()
            except Exception as e:
                logger.error(f"[RETENTION] Error executing cleanup job: {e}")

            # Sleep until next cycle (convert hours to seconds, minimum 60s)
            interval_seconds = max(60.0, settings.RETENTION_CHECK_INTERVAL_HOURS * 3600.0)
            try:
                await asyncio.sleep(interval_seconds)
            except asyncio.CancelledError:
                break


retention_service = RetentionService()

