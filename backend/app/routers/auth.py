from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.services.auth import authenticate_user, create_access_token, require_dashboard_auth

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/login")
def login(body: LoginRequest):
    if not authenticate_user(body.username, body.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )
    token = create_access_token(body.username.strip())
    return {"access_token": token, "token_type": "bearer", "username": body.username.strip()}


@router.get("/me")
def me(user: str = Depends(require_dashboard_auth)):
    return {"username": user}
