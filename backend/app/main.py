import asyncio
import json
import logging
import os
import socket
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.logging_config import setup_logging
from app.services.ingestion import ingestion_service
from app.services.retention import retention_service
from app.services.simulation import simulation_service

# Pre-initialize logging configurations
setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup tasks
    if settings.ENV.lower() == "production":
        if not settings.WS_TOKEN or not settings.WS_TOKEN.strip():
            logger.critical("Startup aborted: ENV=production and WS_TOKEN is empty.")
            raise RuntimeError("Production startup failed: WS_TOKEN must be configured when ENV=production.")

        if not settings.API_KEY or not settings.API_KEY.strip():
            logger.critical("Startup aborted: ENV=production and API_KEY is empty.")
            raise RuntimeError("Production startup failed: API_KEY must be configured when ENV=production.")

        if settings.REQUIRE_REAL_RISK_MODEL:
            from app.services.prevention import get_real_model_path
            real_path = get_real_model_path()
            if not os.path.exists(real_path):
                logger.critical(
                    f"Startup aborted: ENV=production and REQUIRE_REAL_RISK_MODEL=True, "
                    f"but real fire risk model was not found at '{real_path}'."
                )
                raise RuntimeError(
                    f"Production startup failed: Required real fire risk model not found at '{real_path}'. "
                    "Train the model via /ml/fire_risk/train.py or set REQUIRE_REAL_RISK_MODEL=False."
                )

    # In development or SQLite, create tables dynamically.
    # In production with PostgreSQL, tables are strictly managed via Alembic migrations.
    if settings.ENV.lower() == "development" or settings.DATABASE_URL.startswith("sqlite"):
        logger.info("Development / SQLite mode: Verifying database tables via Base.metadata.create_all...")
        Base.metadata.create_all(bind=engine)
    else:
        logger.info(
            "Production mode: Skipping automatic create_all. "
            "Database schema is strictly managed via Alembic migrations."
        )

    current_loop = asyncio.get_running_loop()

    # Ingestion service startup
    if settings.MQTT_INGESTION_ENABLED:
        logger.info("Starting MQTT telemetry ingestion service...")
        ingestion_service.start(main_loop=current_loop)

    # Simulation service startup (gated behind SIMULATION_ENABLED)
    if settings.SIMULATION_ENABLED:
        logger.info("Starting virtual sensor network simulator...")
        simulation_service.start()
    else:
        logger.info("Virtual sensor simulator disabled (SIMULATION_ENABLED=False).")

    # Retention service startup (purges expired telemetry data periodically)
    logger.info("Starting sensor data retention background scheduler...")
    retention_service.start(loop=current_loop)

    yield

    # Shutdown tasks
    logger.info("Shutting down sensor data retention scheduler...")
    retention_service.stop()

    if settings.SIMULATION_ENABLED:
        logger.info("Shutting down simulator...")
        simulation_service.stop()

    if settings.MQTT_INGESTION_ENABLED:
        logger.info("Shutting down MQTT ingestion service...")
        ingestion_service.stop()


is_production = settings.ENV.lower() == "production"

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=None if is_production else f"{settings.API_V1_STR}/openapi.json",
    docs_url=None if is_production else "/docs",
    redoc_url=None if is_production else "/redoc",
    lifespan=lifespan
)

# Apply CORS middleware for local frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure as needed for security
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount endpoints
app.include_router(api_router, prefix=settings.API_V1_STR)

# Serve static files for computer vision uploads and visualizer outputs
os.makedirs(settings.DETECTION_OUTPUT_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/health")
@app.get(f"{settings.API_V1_STR}/health")
def health_check():
    """
    Production health check probing:
    - Database reachability (SELECT 1)
    - MQTT Broker connectivity / reachability
    - ML model readiness (Risk classifier & YOLO CV detector)
    """
    health_data = {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": "unknown",
        "broker": "unknown",
        "models": {
            "risk_model": "unknown",
            "cv_model": "unknown",
        },
    }
    is_healthy = True

    # 1. Database reachability probe
    try:
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
            health_data["database"] = "reachable"
        finally:
            db.close()
    except Exception as e:
        is_healthy = False
        health_data["database"] = f"unhealthy: {str(e)}"

    # 2. MQTT Broker connectivity probe
    if not settings.MQTT_INGESTION_ENABLED:
        health_data["broker"] = "disabled"
    else:
        broker_connected = (
            ingestion_service.client is not None
            and getattr(ingestion_service.client, "is_connected", lambda: False)()
        )
        if broker_connected:
            health_data["broker"] = "connected"
        else:
            try:
                with socket.create_connection(
                    (settings.MQTT_BROKER_HOST, settings.MQTT_BROKER_PORT),
                    timeout=1.0,
                ):
                    health_data["broker"] = "reachable"
            except Exception:
                health_data["broker"] = "disconnected"

    # 3. Model readiness probes
    try:
        from app.services.prevention import get_real_model_path
        real_path = get_real_model_path()
        if real_path and os.path.exists(real_path):
            health_data["models"]["risk_model"] = f"real_ml ({os.path.basename(real_path)})"
        else:
            health_data["models"]["risk_model"] = "synthetic_fallback"
    except Exception as e:
        health_data["models"]["risk_model"] = f"error: {str(e)}"

    try:
        if os.path.exists(settings.DETECTION_MODEL_NAME):
            health_data["models"]["cv_model"] = f"custom_yolo ({os.path.basename(settings.DETECTION_MODEL_NAME)})"
        else:
            health_data["models"]["cv_model"] = "fallback_hsv"
    except Exception as e:
        health_data["models"]["cv_model"] = f"error: {str(e)}"

    if not is_healthy:
        health_data["status"] = "unhealthy"
        return Response(
            content=json.dumps(health_data),
            media_type="application/json",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    return health_data


@app.get("/")
def read_root():
    return {
        "status": "online",
        "project": settings.PROJECT_NAME,
        "api_docs": "/docs",
        "health": "/health"
    }
