from datetime import datetime

from fastapi import Request
from sqlalchemy import text

from dependencies.database import get_db
from dependencies.logger import logger
from schemas.health import DependencyStatus, HealthResponse, ReadinessResponse


class HealthHandler:
    @staticmethod
    def check_health():
        logger.info('Health check requested')
        return HealthResponse(
            status='healthy',
            timestamp=datetime.now().isoformat(),
            service='Python Template API',
            version='1.0.0',
        )

    @staticmethod
    def check_readiness(req: Request):
        dependencies = DependencyStatus(
            database=HealthHandler._check_database(req),
            external_api=HealthHandler._check_external_services(),
        )

        all_ready = all([dependencies.database, dependencies.external_api])

        return ReadinessResponse(
            status='ready' if all_ready else 'not_ready',
            timestamp=datetime.now().isoformat(),
            dependencies=dependencies,
        )

    @staticmethod
    def _check_database(req: Request):
        try:
            with get_db(req.app) as conn:
                result = conn.execute(text('SELECT 1')).fetchone()
            return bool(result and result[0] == 1)
        except Exception:
            return False

    @staticmethod
    def _check_external_services():
        return True
