"""Configuration. Secrets and DB credentials come from environment variables only."""
import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret-change-me-before-any-real-use")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-only-jwt-secret-change-me-before-any-real-use-0000")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=int(os.environ.get("JWT_ACCESS_MINUTES", 60)))
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///gamesense_dev.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",")
    RATELIMIT_STORAGE_URI = "memory://"
    RATELIMIT_ENABLED = True
    LOGIN_RATE_LIMIT = "10 per minute"
    # Generated report PDFs live here (private: never served as static files, only through the authorised download endpoint).
    REPORT_DIR = os.environ.get("REPORT_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "storage", "reports"))
    # Base URL printed in the report QR code (the public "verify this report" page). Contains no student data.
    PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "http://localhost:5173")


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    RATELIMIT_ENABLED = False
    JWT_SECRET_KEY = "test-jwt-secret-that-is-long-enough-32b"
    SECRET_KEY = "test-secret"
