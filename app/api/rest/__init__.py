from fastapi import APIRouter

from app.api.rest import health

router = APIRouter()
router.include_router(health.router)
