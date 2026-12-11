from fastapi import APIRouter

from app.avatars.catalog import AVATARS

router = APIRouter()


@router.get("")
async def list_avatars() -> dict:
    return AVATARS
