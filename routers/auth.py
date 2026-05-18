import io
import qrcode
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database.db import get_db
from models.user_account import User
from schemas.user_account import UserCreate, UserResponse, TokenResponse
from services.security import (
    hash_password, verify_password, create_access_token,
    generate_totp_secret, get_totp_uri, verify_totp
)
from services.deps import get_current_user
from services.audit import write_audit_log

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(payload: UserCreate, request: Request, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == payload.email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    await write_audit_log(db, "REGISTER", "user", user_id=user.id,
                          entity_id=user.id, detail=f"New user: {user.email}",
                          ip_address=request.client.host)
    await db.commit()
    return user


@router.post("/login", response_model=TokenResponse)
async def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.email == form_data.username))
    user = result.scalar_one_or_none()

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    # 2FA check — pass TOTP code as first item in scopes field
    if user.is_2fa_enabled:
        totp_code = form_data.scopes[0] if form_data.scopes else None
        if not totp_code or not verify_totp(user.totp_secret, totp_code):
            raise HTTPException(status_code=401, detail="Invalid or missing 2FA code")

    token = create_access_token({"sub": str(user.id)})

    await write_audit_log(db, "LOGIN", "user", user_id=user.id,
                          entity_id=user.id, detail="User logged in",
                          ip_address=request.client.host)
    await db.commit()
    return {"access_token": token, "token_type": "bearer"}


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post("/2fa/setup")
async def setup_2fa(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user.is_2fa_enabled:
        raise HTTPException(status_code=400, detail="2FA already enabled")

    secret = generate_totp_secret()
    current_user.totp_secret = secret
    await db.commit()

    uri = get_totp_uri(secret, current_user.email)
    return {
        "message": "Scan the QR code with Google Authenticator or enter the secret manually.",
        "totp_secret": secret,
        "totp_uri": uri,
        "next_step": "Call POST /auth/2fa/verify?code=XXXXXX to activate 2FA",
    }


@router.get("/2fa/qrcode")
async def get_2fa_qrcode(current_user: User = Depends(get_current_user)):
    if not current_user.totp_secret:
        raise HTTPException(status_code=400, detail="Run /auth/2fa/setup first")

    uri = get_totp_uri(current_user.totp_secret, current_user.email)
    img = qrcode.make(uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return StreamingResponse(buf, media_type="image/png")


@router.post("/2fa/verify")
async def verify_2fa(
    code: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.totp_secret:
        raise HTTPException(status_code=400, detail="Run /auth/2fa/setup first")
    if not verify_totp(current_user.totp_secret, code):
        raise HTTPException(status_code=400, detail="Invalid TOTP code")

    current_user.is_2fa_enabled = True
    await db.commit()
    return {"message": "2FA enabled successfully"}


@router.post("/2fa/disable")
async def disable_2fa(
    code: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not current_user.is_2fa_enabled:
        raise HTTPException(status_code=400, detail="2FA is not enabled")
    if not verify_totp(current_user.totp_secret, code):
        raise HTTPException(status_code=400, detail="Invalid TOTP code")

    current_user.is_2fa_enabled = False
    current_user.totp_secret = None
    await db.commit()
    return {"message": "2FA disabled successfully"}
