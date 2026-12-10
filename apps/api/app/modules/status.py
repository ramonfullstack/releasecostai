from fastapi import APIRouter

from app.core.config import settings
from app.core.db import check_database

router = APIRouter(tags=["status"])


@router.get("/v1/status")
def status() -> dict:
    db = check_database()
    return {
        "service": "releasecostai-api",
        "env": settings.app_env,
        "mode": "read-only",
        "auth_mode": settings.auth_mode,
        "database": db,
    }
