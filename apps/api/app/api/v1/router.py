from fastapi import APIRouter

from app.api.v1 import health
from app.modules.auth.router import router as auth_router

api_router = APIRouter()

# Core health checks
api_router.include_router(health.router)
api_router.include_router(auth_router)

# Note: As remaining domain service modules (profiles, campaigns, pitches,
# chat, billing, admin) are implemented, their routers will be included
# here under /api/v1.
