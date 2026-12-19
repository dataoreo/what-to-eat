"""Shared MySQL connection configuration for the app, ETL, and timer job."""

import os
import logging
from pathlib import Path
from time import perf_counter

import certifi
import mysql.connector
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOGGER = logging.getLogger(__name__)


def get_database_settings():
    """Load local .env or use Azure app settings, validating config and TLS."""
    is_azure = bool(os.getenv("WEBSITE_SITE_NAME") or os.getenv("FUNCTIONS_WORKER_RUNTIME"))
    if not is_azure:
        load_dotenv(PROJECT_ROOT / ".env", override=False)

    required = ("DB_HOST", "DB_USER", "DB_PASSWORD", "DB_NAME")
    missing = [name for name in required if not os.getenv(name, "").strip()]
    if missing:
        target = "Azure Portal > App Service > 설정 > 환경 변수" if is_azure else "프로젝트 루트의 .env"
        raise RuntimeError(
            f"MySQL 연결 설정이 누락되었습니다: {', '.join(missing)}. "
            f"{target}에 값을 설정해 주세요."
        )

    host = os.environ["DB_HOST"].strip()
    if is_azure and host.lower() in {"localhost", "127.0.0.1", "::1"}:
        raise RuntimeError(
            "Azure 환경의 DB_HOST가 로컬 주소입니다. "
            "DB_HOST를 what-to-eat-db.mysql.database.azure.com 으로 설정해 주세요."
        )

    try:
        port = int(os.getenv("DB_PORT", "3306"))
    except ValueError as exc:
        raise RuntimeError("DB_PORT는 1~65535 사이의 숫자여야 합니다.") from exc
    if not 1 <= port <= 65535:
        raise RuntimeError("DB_PORT는 1~65535 사이의 숫자여야 합니다.")

    settings = {
        "host": host,
        "port": port,
        "user": os.environ["DB_USER"].strip(),
        "password": os.environ["DB_PASSWORD"],
        "database": os.environ["DB_NAME"].strip(),
        "charset": "utf8mb4",
    }
    if host.lower().endswith(".mysql.database.azure.com"):
        settings.update(ssl_ca=certifi.where(), ssl_verify_cert=True, ssl_verify_identity=True)
    return settings


def get_connection():
    """Open a MySQL connection with the shared settings."""
    started = perf_counter()
    settings = get_database_settings()
    try:
        connection = mysql.connector.connect(**settings, connection_timeout=10)
    except Exception:
        LOGGER.exception("MySQL connection failed after %.0f ms", (perf_counter() - started) * 1000)
        raise
    LOGGER.info("MySQL connection established in %.0f ms", (perf_counter() - started) * 1000)
    return connection
