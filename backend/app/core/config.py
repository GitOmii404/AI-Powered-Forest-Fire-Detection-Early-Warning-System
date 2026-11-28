import os
from typing import Optional

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Ignis Control - Forest Fire Detection & Early Warning System"
    API_V1_STR: str = "/api/v1"
    DATABASE_URL: str = "sqlite:///./ignis_control.db"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    LOG_LEVEL: str = "INFO"
    ENV: str = "development"
    REQUIRE_REAL_RISK_MODEL: bool = False
    REAL_RISK_MODEL_PATH: str = "ml/fire_risk/models/fire_risk_gbm.joblib"

    # Virtual Sensor Network Settings
    SIMULATION_INTERVAL: float = 2.0
    SIMULATION_ENABLED: bool = True
    ACTIVE_SCENARIO: str = "Normal"

    # MQTT Real Telemetry Ingestion Settings
    MQTT_INGESTION_ENABLED: bool = True
    MQTT_BROKER_HOST: str = "localhost"
    MQTT_BROKER_PORT: int = 1883
    MQTT_USER: str = "ignis_backend"
    MQTT_PASSWORD: str = "ignis_backend_secret"
    NODE_HEARTBEAT_TIMEOUT: float = 60.0  # seconds before declaring an unresponsive node OFFLINE

    # Notification & Escalation Settings
    API_KEY: str = "ignis_secret_api_key"
    NOTIFICATION_PROVIDER: str = "log"  # "log", "twilio_sms", "twilio_whatsapp"
    NOTIFICATION_DRY_RUN: Optional[bool] = None
    TWILIO_ACCOUNT_SID: Optional[str] = None
    TWILIO_AUTH_TOKEN: Optional[str] = None
    TWILIO_FROM_NUMBER: Optional[str] = None
    TWILIO_WHATSAPP_NUMBER: Optional[str] = None
    ESCALATION_MINUTES: float = 15.0  # Minutes before escalating unacknowledged level-1 alert to level-2
    NOTIFICATION_MAX_RETRIES: int = 3
    NOTIFICATION_BACKOFF_FACTOR: float = 2.0
    DEFAULT_RECIPIENT_PHONE: str = "+1234567890"

    # WebSocket Security & Connection Controls
    WS_TOKEN: str = ""
    WS_MAX_CONNECTIONS: int = 100
    WS_HEARTBEAT_INTERVAL: float = 30.0

    # Data Retention Settings
    SENSOR_RETENTION_DAYS: int = 30
    RETENTION_CHECK_INTERVAL_HOURS: float = 24.0

    # Observability & Logging Format
    LOG_FORMAT: str = "standard"  # "standard" or "json"

    # Media & Upload Security Limits
    MAX_UPLOAD_SIZE_BYTES: int = 15 * 1024 * 1024  # 15 MB
    RATE_LIMIT_UPLOAD_PER_MINUTE: int = 30  # Max uploads per client IP per 60 seconds

    # Fire Spread Configurations
    FIRE_IGNITION_NODE: str = "node-1"
    FIRE_TEMP_INCREASE_RATE: float = 5.0      # °C per cycle
    FIRE_HUMIDITY_DECREASE_RATE: float = 3.0   # % per cycle
    FIRE_SMOKE_INCREASE_RATE: float = 45.0     # ppm per cycle
    FIRE_MAX_TEMP: float = 450.0
    FIRE_MAX_SMOKE: float = 1200.0
    FIRE_FLAME_TEMP_THRESHOLD: float = 60.0    # °C to ignite flame
    FIRE_FLAME_SMOKE_THRESHOLD: float = 100.0  # ppm to ignite flame
    FIRE_SPREAD_DELAY: float = 8.0             # seconds after ignition before spreading
    FIRE_SPREAD_RADIUS: float = 15.0           # distance units within which fire can spread
    BATTERY_DRAIN_RATE_NORMAL: float = 0.005    # % drained per cycle normally
    BATTERY_DRAIN_RATE_FIRE: float = 0.04       # % drained per cycle during active fire transmission

    # Initial Virtual Forest Sensor Nodes (placed in real Maharashtra coordinates layout)
    INITIAL_NODES: list = [
        {"id": "node-1", "name": "North Ridge Sector", "latitude": 19.1200, "longitude": 73.8500, "x": 10.0, "y": 20.0},
        {"id": "node-2", "name": "East Valley Sector", "latitude": 19.0800, "longitude": 73.9200, "x": 22.0, "y": 15.0},
        {"id": "node-3", "name": "South Ravine Sector", "latitude": 18.9800, "longitude": 73.8800, "x": 15.0, "y": 5.0},
        {"id": "node-4", "name": "West Plateau Sector", "latitude": 19.0400, "longitude": 73.7900, "x": 5.0, "y": 12.0},
        {"id": "node-5", "name": "Central Watchtower", "latitude": 19.0500, "longitude": 73.8600, "x": 13.0, "y": 13.0},
        {
            "id": "node-6",
            "name": "Northeast Flatlands",
            "latitude": 19.1500,
            "longitude": 73.9500,
            "x": 25.0,
            "y": 25.0
        },
        {"id": "node-7", "name": "Southeast Slope", "latitude": 19.0100, "longitude": 73.9300, "x": 24.0, "y": 7.0},
    ]

    # Scenario Definitions (Base values and ranges)
    SCENARIO_CONFIGS: dict = {
        "Normal": {
            "temp_range": (18.0, 26.0),
            "humidity_range": (40.0, 60.0),
            "smoke_range": (5.0, 15.0),
            "wind_speed_range": (4.0, 12.0),
            "wind_directions": ["N", "NE", "E", "SE", "S", "SW", "W", "NW"],
            "flame": False,
            "status": "SAFE"
        },
        "Heat Wave": {
            "temp_range": (38.0, 47.0),
            "humidity_range": (10.0, 20.0),
            "smoke_range": (10.0, 30.0),
            "wind_speed_range": (5.0, 15.0),
            "wind_directions": ["S", "SW", "W", "SE"],
            "flame": False,
            "status": "WARNING"
        },
        "Dry Weather": {
            "temp_range": (28.0, 35.0),
            "humidity_range": (5.0, 12.0),
            "smoke_range": (5.0, 20.0),
            "wind_speed_range": (5.0, 10.0),
            "wind_directions": ["E", "SE", "NE"],
            "flame": False,
            "status": "SAFE"
        },
        "Smoke Build-up": {
            "temp_range": (20.0, 28.0),
            "humidity_range": (35.0, 50.0),
            "smoke_range": (80.0, 150.0),
            "wind_speed_range": (2.0, 8.0),
            "wind_directions": ["N", "NW", "NE"],
            "flame": False,
            "status": "WARNING"
        },
        "Heavy Rain": {
            "temp_range": (8.0, 14.0),
            "humidity_range": (90.0, 100.0),
            "smoke_range": (0.0, 5.0),
            "wind_speed_range": (15.0, 28.0),
            "wind_directions": ["W", "SW", "NW"],
            "flame": False,
            "status": "SAFE"
        },
        "Strong Wind": {
            "temp_range": (12.0, 20.0),
            "humidity_range": (30.0, 45.0),
            "smoke_range": (5.0, 15.0),
            "wind_speed_range": (35.0, 65.0),
            "wind_directions": ["N", "NE", "E", "SE", "S", "SW", "W", "NW"],
            "flame": False,
            "status": "SAFE"
        },
        "Fire Ignition": {
            "temp_range": (22.0, 28.0),
            "humidity_range": (35.0, 50.0),
            "smoke_range": (10.0, 25.0),
            "wind_speed_range": (8.0, 18.0),
            "wind_directions": ["NE", "E", "SE"],
            "flame": False,
            "status": "SAFE"
        }
    }

    # Forest Fire Prevention Algorithm Config
    PREVENTION_TEMP_SUSPECT: float = 32.0       # °C
    PREVENTION_TEMP_WARNING: float = 40.0       # °C
    PREVENTION_HUMIDITY_SUSPECT: float = 25.0   # % (below this is risky)
    PREVENTION_HUMIDITY_WARNING: float = 15.0   # % (below this is warning)
    PREVENTION_SMOKE_SUSPECT: float = 35.0      # ppm
    PREVENTION_SMOKE_WARNING: float = 75.0      # ppm
    PREVENTION_WIND_SUSPECT: float = 20.0       # km/h
    PREVENTION_WIND_WARNING: float = 35.0       # km/h

    # Scoring Weights
    PREVENTION_WEIGHT_TEMP_SUSPECT: int = 15
    PREVENTION_WEIGHT_TEMP_WARNING: int = 30
    PREVENTION_WEIGHT_HUMIDITY_SUSPECT: int = 20
    PREVENTION_WEIGHT_HUMIDITY_WARNING: int = 40
    PREVENTION_WEIGHT_SMOKE_SUSPECT: int = 25
    PREVENTION_WEIGHT_SMOKE_WARNING: int = 60
    PREVENTION_WEIGHT_WIND_SUSPECT: int = 10
    PREVENTION_WEIGHT_WIND_WARNING: int = 20

    # Classification Score Boundaries
    PREVENTION_SCORE_SUSPECT_THRESHOLD: int = 30
    PREVENTION_SCORE_WARNING_THRESHOLD: int = 60

    # EDTA Machine Learning Configuration
    PREVENTION_MODEL_PATH: str = "app/services/fire_decision_tree.joblib"
    PREVENTION_TRAIN_SAMPLES: int = 2000

    # Fuzzy Risk Engine Membership Limits (Triangular: a, b, c)
    FUZZY_TEMP_LOW: tuple = (0.0, 15.0, 25.0)
    FUZZY_TEMP_MEDIUM: tuple = (20.0, 28.0, 35.0)
    FUZZY_TEMP_HIGH: tuple = (30.0, 38.0, 45.0)
    FUZZY_TEMP_EXTREME: tuple = (40.0, 50.0, 100.0)

    # Humidity maps low relative humidity to higher risk levels
    FUZZY_HUM_EXTREME: tuple = (0.0, 0.0, 15.0)      # very dry (extreme danger)
    FUZZY_HUM_HIGH: tuple = (10.0, 20.0, 30.0)       # dry (high danger)
    FUZZY_HUM_MEDIUM: tuple = (25.0, 45.0, 65.0)     # moderate (medium danger)
    FUZZY_HUM_LOW: tuple = (55.0, 75.0, 100.0)       # humid (low danger)

    FUZZY_SMOKE_LOW: tuple = (0.0, 10.0, 25.0)
    FUZZY_SMOKE_MEDIUM: tuple = (20.0, 50.0, 80.0)
    FUZZY_SMOKE_HIGH: tuple = (70.0, 150.0, 250.0)
    FUZZY_SMOKE_EXTREME: tuple = (200.0, 500.0, 2000.0)

    FUZZY_WIND_LOW: tuple = (0.0, 5.0, 15.0)
    FUZZY_WIND_MEDIUM: tuple = (10.0, 22.0, 35.0)
    FUZZY_WIND_HIGH: tuple = (30.0, 45.0, 60.0)
    FUZZY_WIND_EXTREME: tuple = (50.0, 70.0, 150.0)

    # Fuzzy Sensor Weights for Aggregation
    FUZZY_WEIGHT_TEMP: float = 0.25
    FUZZY_WEIGHT_HUMIDITY: float = 0.25
    FUZZY_WEIGHT_SMOKE: float = 0.35
    FUZZY_WEIGHT_WIND: float = 0.15
    # Computer Vision Settings
    DETECTION_MODEL_NAME: str = "ml/fire_detector/runs/weights/best.pt"
    DETECTION_FIRE_MODEL_REQUIRED: bool = False
    DETECTION_CONSECUTIVE_FRAMES_THRESHOLD: int = 2
    DETECTION_OUTPUT_DIR: str = "static/annotated"
    DETECTION_CONF_THRESHOLD: float = 0.25

    # Fire Propagation Engine Configurations
    PROPAGATION_BASE_RATE: float = 5.0
    PROPAGATION_THRESHOLD: float = 100.0

    @model_validator(mode="after")
    def compute_notification_dry_run(self) -> "Settings":
        """
        Collapses DRY_RUN into NOTIFICATION_DRY_RUN.
        Defaults to True unless ENV=production and a non-log provider is configured.
        """
        if self.NOTIFICATION_DRY_RUN is None:
            if self.ENV.lower() == "production" and self.NOTIFICATION_PROVIDER.lower() != "log":
                self.NOTIFICATION_DRY_RUN = False
            else:
                self.NOTIFICATION_DRY_RUN = True
        return self

    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()

