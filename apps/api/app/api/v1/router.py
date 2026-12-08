from fastapi import APIRouter

from app.api.v1 import health
from app.modules.admin.router import router as admin_router
from app.modules.auth.router import router as auth_router
from app.modules.billing.router import router as billing_router
from app.modules.campaigns.router import router as campaigns_router
from app.modules.chat.router import router as chat_router
from app.modules.chat.ws import router as chat_ws_router
from app.modules.pitches.router import router as pitches_router
from app.modules.profiles.router import router as profiles_router
from app.modules.reviews.router import router as reviews_router

api_router = APIRouter()

# Core health checks
api_router.include_router(health.router)
api_router.include_router(auth_router)
api_router.include_router(profiles_router)
api_router.include_router(campaigns_router)
api_router.include_router(pitches_router)
api_router.include_router(reviews_router)
api_router.include_router(chat_router)
api_router.include_router(chat_ws_router)
api_router.include_router(billing_router)
api_router.include_router(admin_router)
