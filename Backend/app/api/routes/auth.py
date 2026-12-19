from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.dependencies import get_current_user
from app.core.auth import AuthenticatedUser

router = APIRouter(prefix="/api/auth", tags=["Auth"])


class CurrentUserResponse(BaseModel):
    user_id: str
    email: Optional[str] = None
    name: Optional[str] = None
    picture: Optional[str] = None
    provider: str


@router.get("/me", response_model=CurrentUserResponse)
def get_me(current_user: AuthenticatedUser = Depends(get_current_user)) -> CurrentUserResponse:
    """Return the authenticated user's profile derived from their verified token."""
    return CurrentUserResponse(
        user_id=current_user.user_id,
        email=current_user.email,
        name=current_user.name,
        picture=current_user.picture,
        provider=current_user.provider,
    )
