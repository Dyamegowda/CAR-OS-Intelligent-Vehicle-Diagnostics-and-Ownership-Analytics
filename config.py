import os
import tempfile

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "caros-dev-secret-2024-change-in-production")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(BASE_DIR, 'instance', 'caros.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "connect_args": {"check_same_thread": False},
    }
    ML_MODELS_DIR = os.path.join(BASE_DIR, "ml", "saved_models")
    DRIVER_LICENSE_UPLOAD_FOLDER = os.path.join(BASE_DIR, "instance", "uploads", "driver_licenses")
    MAX_DRIVER_LICENSE_BYTES = 5 * 1024 * 1024  # 5 MB


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    DRIVER_LICENSE_UPLOAD_FOLDER = os.path.join(tempfile.gettempdir(), "caros_test_driver_licenses")


class ProductionConfig(Config):
    DEBUG = False


config_map = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "vercel_demo": ProductionConfig,
    "default": DevelopmentConfig,
}
