import asyncio
import logging
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.alert import Alert
from app.models.notification_log import NotificationLog
from app.models.recipient import Recipient
from app.services.websocket_manager import manager

logger = logging.getLogger(__name__)


@dataclass
class DeliveryResult:
    success: bool
    status: str  # "sent", "delivered", "failed", "queued"
    provider_message_id: Optional[str] = None
    error: Optional[str] = None
    channel: str = "log"


class NotificationProvider(ABC):
    """Abstract interface for all alerting and notification delivery channels."""

    @abstractmethod
    def send(self, recipient: str, message: str) -> DeliveryResult:
        """Sends a notification to a specific recipient address or phone number."""
        pass


class LogProvider(NotificationProvider):
    """Default fallback provider: logs messages without external network calls."""

    def __init__(self, channel: str = "log"):
        self.channel = channel

    def send(self, recipient: str, message: str) -> DeliveryResult:
        logger.info(
            f"[ALERT-NOTIFICATION] [{self.channel.upper()}] Sent to {recipient}: {message}"
        )
        return DeliveryResult(
            success=True,
            status="sent",
            provider_message_id=f"log-{uuid.uuid4().hex[:12]}",
            channel=self.channel
        )


class TwilioSmsProvider(NotificationProvider):
    """Twilio SMS delivery provider using Twilio REST API."""

    def __init__(self):
        self.channel = "sms"

    def send(self, recipient: str, message: str) -> DeliveryResult:
        is_dry_run = settings.NOTIFICATION_DRY_RUN
        from_number = settings.TWILIO_FROM_NUMBER or "+15005550006"

        if is_dry_run:
            logger.info(
                f"[DRY RUN] [SMS] Would dispatch to {recipient} from {from_number}: {message}"
            )
            return DeliveryResult(
                success=True,
                status="sent",
                provider_message_id=f"dry-run-sms-{uuid.uuid4().hex[:10]}",
                channel="sms"
            )

        if not settings.TWILIO_ACCOUNT_SID or not settings.TWILIO_AUTH_TOKEN:
            err = "Twilio SMS credentials (ACCOUNT_SID or AUTH_TOKEN) not configured."
            logger.warning(f"[TWILIO-SMS] {err}")
            return DeliveryResult(success=False, status="failed", error=err, channel="sms")

        url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(
                    url,
                    data={"To": recipient, "From": from_number, "Body": message},
                    auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
                )

            if response.status_code in (200, 201):
                data = response.json()
                msg_id = data.get("sid", f"tw-{uuid.uuid4().hex[:10]}")
                logger.info(f"[TWILIO-SMS] Successfully delivered to {recipient} (SID: {msg_id})")
                return DeliveryResult(success=True, status="sent", provider_message_id=msg_id, channel="sms")
            else:
                err = f"Twilio API error HTTP {response.status_code}: {response.text}"
                logger.error(f"[TWILIO-SMS] {err}")
                return DeliveryResult(success=False, status="failed", error=err, channel="sms")
        except Exception as e:
            err = f"Twilio request exception: {e}"
            logger.error(f"[TWILIO-SMS] {err}")
            return DeliveryResult(success=False, status="failed", error=err, channel="sms")


class WhatsAppProvider(NotificationProvider):
    """Twilio WhatsApp API delivery provider."""

    def __init__(self):
        self.channel = "whatsapp"

    def send(self, recipient: str, message: str) -> DeliveryResult:
        is_dry_run = settings.NOTIFICATION_DRY_RUN
        from_num = settings.TWILIO_WHATSAPP_NUMBER or "+14155238886"

        to_formatted = recipient if recipient.startswith("whatsapp:") else f"whatsapp:{recipient}"
        from_formatted = from_num if from_num.startswith("whatsapp:") else f"whatsapp:{from_num}"

        if is_dry_run:
            logger.info(
                f"[DRY RUN] [WHATSAPP] Would dispatch to {to_formatted} from {from_formatted}: {message}"
            )
            return DeliveryResult(
                success=True,
                status="sent",
                provider_message_id=f"dry-run-wa-{uuid.uuid4().hex[:10]}",
                channel="whatsapp"
            )

        if not settings.TWILIO_ACCOUNT_SID or not settings.TWILIO_AUTH_TOKEN:
            err = "Twilio WhatsApp credentials (ACCOUNT_SID or AUTH_TOKEN) not configured."
            logger.warning(f"[TWILIO-WHATSAPP] {err}")
            return DeliveryResult(success=False, status="failed", error=err, channel="whatsapp")

        url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(
                    url,
                    data={"To": to_formatted, "From": from_formatted, "Body": message},
                    auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
                )

            if response.status_code in (200, 201):
                data = response.json()
                msg_id = data.get("sid", f"wa-{uuid.uuid4().hex[:10]}")
                logger.info(f"[TWILIO-WHATSAPP] Successfully delivered to {to_formatted} (SID: {msg_id})")
                return DeliveryResult(success=True, status="sent", provider_message_id=msg_id, channel="whatsapp")
            else:
                err = f"Twilio API error HTTP {response.status_code}: {response.text}"
                logger.error(f"[TWILIO-WHATSAPP] {err}")
                return DeliveryResult(success=False, status="failed", error=err, channel="whatsapp")
        except Exception as e:
            err = f"Twilio WhatsApp exception: {e}"
            logger.error(f"[TWILIO-WHATSAPP] {err}")
            return DeliveryResult(success=False, status="failed", error=err, channel="whatsapp")


class AlertService:
    """
    Manages alert lifecycle, real notification delivery via provider interface,
    retries with exponential backoff, and level-1 -> level-2 escalation tracking.
    """

    def __init__(self):
        self._custom_providers: Dict[str, NotificationProvider] = {}

    def get_provider(self, channel: str = "sms") -> NotificationProvider:
        """Resolves active provider implementation based on configuration or test overrides."""
        if channel in self._custom_providers:
            return self._custom_providers[channel]

        provider_type = settings.NOTIFICATION_PROVIDER.lower()
        if provider_type == "twilio_sms":
            return TwilioSmsProvider() if channel == "sms" else LogProvider(channel)
        elif provider_type == "twilio_whatsapp":
            return WhatsAppProvider() if channel == "whatsapp" else LogProvider(channel)
        elif provider_type == "twilio":
            return WhatsAppProvider() if channel == "whatsapp" else TwilioSmsProvider()
        else:
            return LogProvider(channel)

    def set_provider(self, channel: str, provider: NotificationProvider):
        """Allows test suites to inject custom/mock notification providers."""
        self._custom_providers[channel] = provider

    def reset_providers(self):
        """Resets all injected providers back to defaults."""
        self._custom_providers.clear()

    def trigger_alert(
        self,
        db: Session,
        node_id: str,
        severity: str,
        message: str,
        coordinates: tuple = (0.0, 0.0),
        temperature: float = 20.0
    ) -> Alert:
        """
        Triggers an alert event:
        1. Checks for existing active un-resolved alert for this node.
        2. Creates and persists Alert in database.
        3. Enqueues and dispatches Level-1 notifications with delivery tracking.
        4. Broadcasts alert event over WebSocket clients.
        """
        existing = db.query(Alert).filter(
            Alert.node_id == node_id,
            Alert.is_resolved == False  # noqa: E712
        ).first()

        if existing:
            return existing

        db_alert = Alert(
            node_id=node_id,
            severity=severity,
            message=message,
            is_resolved=False,
            is_acknowledged=False,
            created_at=datetime.now(timezone.utc)
        )
        db.add(db_alert)
        db.commit()
        db.refresh(db_alert)
        logger.info(f"[ALERT-SERVICE] Saved alert to SQL: {db_alert.id} ({severity})")

        # Dispatch Level-1 notifications to active recipients
        self.dispatch_alert_notifications(db_alert.id, db, target_level=1)

        # Broadcast immediate alert warning over WebSockets
        self._broadcast_alert(db_alert)

        return db_alert

    def dispatch_alert_notifications(
        self,
        alert_id: int,
        db: Session,
        target_level: int = 1
    ) -> List[NotificationLog]:
        """
        Queries active recipients for target escalation tier, creates NotificationLog entries,
        and executes delivery with retries.
        """
        alert = db.query(Alert).filter(Alert.id == alert_id).first()
        if not alert:
            logger.warning(f"[ALERT-SERVICE] Cannot dispatch: Alert {alert_id} not found.")
            return []

        recipients = db.query(Recipient).filter(
            Recipient.active == True,  # noqa: E712
            Recipient.escalation_level == target_level
        ).all()

        logs_created = []

        # If no recipients registered in DB for this tier:
        if not recipients:
            if target_level == 1:
                # Fallback to default system recipient
                fallback_phone = settings.DEFAULT_RECIPIENT_PHONE
                channel = "sms" if settings.NOTIFICATION_PROVIDER != "twilio_whatsapp" else "whatsapp"
                log = NotificationLog(
                    alert_id=alert_id,
                    recipient=f"Default Responder ({fallback_phone})",
                    channel=channel,
                    status="queued",
                    escalation_level=1,
                    attempt=1
                )
                db.add(log)
                db.commit()
                db.refresh(log)
                self._deliver_with_retry(log.id, fallback_phone, channel, alert.message, db=db)
                logs_created.append(log)
            else:
                logger.info(
                    f"[ALERT-SERVICE] Alert {alert_id} escalation reached Level {target_level}, "
                    f"but no Level-{target_level} recipients are configured."
                )
            return logs_created

        for recipient in recipients:
            channels = ["sms", "whatsapp"] if recipient.channel == "both" else [recipient.channel]
            for ch in channels:
                log = NotificationLog(
                    alert_id=alert_id,
                    recipient=f"{recipient.name} ({recipient.phone})",
                    channel=ch,
                    status="queued",
                    escalation_level=target_level,
                    attempt=1
                )
                db.add(log)
                db.commit()
                db.refresh(log)
                logs_created.append(log)

                # Execute delivery with retry
                self._deliver_with_retry(log.id, recipient.phone, ch, alert.message, db=db)

        # If level-1, schedule background escalation check
        if target_level == 1:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self._schedule_escalation(alert_id, settings.ESCALATION_MINUTES))
            except RuntimeError:
                pass

        return logs_created

    def _deliver_with_retry(
        self,
        log_id: int,
        recipient: str,
        channel: str,
        message: str,
        db: Optional[Session] = None
    ):
        """Dispatches notification attempt with exponential backoff on transient errors."""
        close_db = False
        active_db = db
        if active_db is None:
            active_db = SessionLocal()
            close_db = True
        try:
            log = active_db.query(NotificationLog).filter(NotificationLog.id == log_id).first()
            if not log:
                return

            provider = self.get_provider(channel)
            max_retries = max(1, settings.NOTIFICATION_MAX_RETRIES)
            backoff_factor = settings.NOTIFICATION_BACKOFF_FACTOR

            for attempt in range(1, max_retries + 1):
                log.attempt = attempt
                result = provider.send(recipient, message)

                if result.success:
                    log.status = result.status
                    log.provider_message_id = result.provider_message_id
                    log.error = None
                    active_db.commit()
                    return
                else:
                    log.error = result.error
                    if attempt < max_retries:
                        active_db.commit()
                        sleep_s = backoff_factor ** (attempt - 1)
                        time.sleep(sleep_s)
                    else:
                        log.status = "failed"
                        active_db.commit()
        finally:
            if close_db:
                active_db.close()

    async def _schedule_escalation(self, alert_id: int, minutes: float):
        """Asynchronous timer that escalates to Level 2 if unacknowledged within threshold."""
        try:
            await asyncio.sleep(minutes * 60)
            db = SessionLocal()
            try:
                alert = db.query(Alert).filter(Alert.id == alert_id).first()
                if alert and not alert.is_acknowledged and not alert.is_resolved:
                    logger.warning(
                        f"[ESCALATION] Alert {alert_id} not acknowledged within {minutes}m. "
                        f"Escalating to Level-2 supervisor team!"
                    )
                    self.dispatch_alert_notifications(alert_id, db, target_level=2)
            finally:
                db.close()
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"[ESCALATION] Error during alert escalation check: {e}")

    def check_and_escalate_unacknowledged_alerts(
        self,
        db: Session,
        escalation_minutes: Optional[float] = None
    ) -> List[int]:
        """
        Synchronous/testable routine: scans unacknowledged alerts that crossed escalation threshold
        and dispatches to Level-2 recipients if not yet notified.
        """
        if escalation_minutes is None:
            escalation_minutes = settings.ESCALATION_MINUTES

        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(minutes=escalation_minutes)

        alerts = db.query(Alert).filter(
            Alert.is_resolved == False,  # noqa: E712
            Alert.is_acknowledged == False  # noqa: E712
        ).all()

        escalated_ids = []
        for alert in alerts:
            alert_created = alert.created_at
            if alert_created and alert_created.tzinfo is None:
                alert_created = alert_created.replace(tzinfo=timezone.utc)

            if alert_created and alert_created <= cutoff:
                has_level2 = db.query(NotificationLog).filter(
                    NotificationLog.alert_id == alert.id,
                    NotificationLog.escalation_level >= 2
                ).first()

                if not has_level2:
                    logger.warning(
                        f"[ESCALATION] Alert {alert.id} unacknowledged for >{escalation_minutes}m. "
                        f"Escalating to Level 2."
                    )
                    self.dispatch_alert_notifications(alert.id, db, target_level=2)
                    escalated_ids.append(alert.id)

        return escalated_ids

    def acknowledge_alert(
        self,
        alert_id: int,
        db: Session,
        acknowledged_by: str = "Operator"
    ) -> Optional[Alert]:
        """Marks alert acknowledged by an operator, preventing further escalation."""
        alert = db.query(Alert).filter(Alert.id == alert_id).first()
        if not alert:
            return None

        now = datetime.now(timezone.utc)
        alert.is_acknowledged = True
        alert.acknowledged_at = now
        alert.acknowledged_by = acknowledged_by
        alert.updated_at = now
        db.commit()
        db.refresh(alert)

        # Broadcast acknowledgment event over WebSockets
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(manager.broadcast({
                "type": "alert_acknowledged",
                "alert_id": alert.id,
                "node_id": alert.node_id,
                "acknowledged_at": alert.acknowledged_at.isoformat(),
                "acknowledged_by": alert.acknowledged_by
            }))
        except RuntimeError:
            pass

        return alert

    def _broadcast_alert(self, alert: Alert):
        """Dispatches real-time WebSocket alert event."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(manager.broadcast({
                "type": "alert_event",
                "id": alert.id,
                "node_id": alert.node_id,
                "severity": alert.severity,
                "message": alert.message,
                "is_acknowledged": alert.is_acknowledged,
                "timestamp": alert.created_at.isoformat() if alert.created_at else None
            }))
        except RuntimeError:
            pass


alert_service = AlertService()
