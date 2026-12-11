from fastapi import APIRouter
from app.api.routes import health, courses, sessions, avatars, voice

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(courses.router, prefix="/courses", tags=["courses"])
api_router.include_router(sessions.router, prefix="/sessions", tags=["sessions"])
api_router.include_router(avatars.router, prefix="/avatars", tags=["avatars"])
api_router.include_router(voice.router, prefix="/voice", tags=["voice"])
