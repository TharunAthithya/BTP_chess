from fastapi import APIRouter, Depends
from api.training_endpoints import get_current_user
from services import profile_view

router = APIRouter(prefix='/api/profile', tags=['Player profile'])


@router.get('')
def profile(user: str = Depends(get_current_user)):
    """Where the player stands and what to do next, built only from stored evidence."""
    return profile_view.build(user)
