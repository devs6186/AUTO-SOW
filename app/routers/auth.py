"""Authentication endpoints — register, login, token refresh."""
from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.database.models import Organization, User, UserRole
from app.utils.security import (
    TokenResponse,
    create_access_token,
    get_current_token,
    hash_password,
    verify_password,
)

logger = logging.getLogger("app.routers.auth")
router = APIRouter(prefix="/auth", tags=["auth"])


# ── Request / Response schemas ─────────────────────────────────────────────────


class RegisterRequest(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., min_length=8)
    full_name: str | None = None
    org_name: str = Field(..., description="Organisation display name")
    org_slug: str = Field(..., pattern=r"^[a-z0-9\-]+$", description="URL-safe org identifier")


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str | None
    role: str
    org_id: str


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Create a new organisation and its first admin user."""
    # Check email uniqueness
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    # Check slug uniqueness
    slug_chk = await db.execute(select(Organization).where(Organization.slug == body.org_slug))
    if slug_chk.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Organisation slug already taken")

    org = Organization(name=body.org_name, slug=body.org_slug)
    db.add(org)
    await db.flush()

    user = User(
        organization_id=org.id,
        email=body.email,
        hashed_password=hash_password(body.password),
        full_name=body.full_name,
        role=UserRole.admin,
    )
    db.add(user)
    await db.flush()

    logger.info("Registered user %s in org %s", user.email, org.slug)
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        org_id=org.id,
    )


@router.post("/token", response_model=TokenResponse)
async def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """Return a JWT access token for valid credentials."""
    result = await db.execute(select(User).where(User.email == form.username))
    user: User | None = result.scalar_one_or_none()

    if user is None or not verify_password(form.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated")

    return create_access_token(user.id, user.organization_id, user.role.value)


@router.get("/me", response_model=UserResponse)
async def me(
    token=Depends(get_current_token),
    db: AsyncSession = Depends(get_db),
):
    """Return the current authenticated user's profile."""
    user = await db.get(User, token.sub)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.value,
        org_id=user.organization_id,
    )
