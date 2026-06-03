from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import limiter
from app.db.session import get_db_session
from app.models.knowledge import User
from app.schemas.auth import LoginRequest, ProfileUpdateRequest, RegisterRequest, TokenResponse
from app.schemas.users import UserRead
from app.services.auth import authenticate_user, create_access_token, get_current_user, hash_password
from app.services.articles import integrity_error_matches

router = APIRouter()

AUTH_ERROR_RESPONSES = {
    401: {"description": "Authentication failed or token is invalid."},
    409: {"description": "A user with the same email already exists."},
    422: {"description": "Request validation failed."},
    429: {"description": "Rate limit exceeded."},
}


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a user",
    description="Creates a new user account that can authenticate and interact with articles.",
    response_description="Created user profile.",
    responses={201: {"description": "User registered successfully."}, **AUTH_ERROR_RESPONSES},
)
@limiter.limit("10/15 minutes")
async def register(
    request: Request,
    payload: RegisterRequest,
    session: AsyncSession = Depends(get_db_session),
) -> User:
    del request
    existing = await session.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        bio=payload.bio,
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if integrity_error_matches(exc, "ix_users_email", "users.email"):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered") from exc
        raise
    await session.refresh(user)
    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate a user",
    description="Validates email and password credentials and returns a bearer token for subsequent requests.",
    response_description="JWT access token.",
    responses={
        200: {"description": "Login successful."},
        401: {"description": "Email or password is incorrect."},
        422: {"description": "Request validation failed."},
        429: {"description": "Rate limit exceeded."},
    },
)
@limiter.limit("10/15 minutes")
async def login(
    request: Request,
    payload: LoginRequest,
    session: AsyncSession = Depends(get_db_session),
) -> TokenResponse:
    del request
    user = await authenticate_user(session, payload.username, payload.password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    return TokenResponse(access_token=create_access_token(user))


@router.get(
    "/me",
    response_model=UserRead,
    summary="Get current user profile",
    description="Returns the authenticated user's profile.",
    response_description="Authenticated user profile.",
    responses={
        200: {"description": "Profile returned successfully."},
        401: {"description": "Bearer token is missing or invalid."},
        429: {"description": "Rate limit exceeded."},
    },
)
@limiter.limit("10/15 minutes")
async def get_me(request: Request, current_user: User = Depends(get_current_user)) -> User:
    del request
    return current_user


@router.patch(
    "/me",
    response_model=UserRead,
    summary="Update current user profile",
    description="Updates the authenticated user's editable profile fields.",
    response_description="Updated user profile.",
    responses={
        200: {"description": "Profile updated successfully."},
        401: {"description": "Bearer token is missing or invalid."},
        422: {"description": "Request validation failed."},
        429: {"description": "Rate limit exceeded."},
    },
)
@limiter.limit("10/15 minutes")
async def update_me(
    request: Request,
    payload: ProfileUpdateRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> User:
    del request
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(current_user, field, value)
    await session.commit()
    await session.refresh(current_user)
    return current_user
