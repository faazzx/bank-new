from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from database.db import get_db
from models.user_account import User, Account
from schemas.user_account import AccountCreate, AccountResponse, AccountBalanceResponse
from services.deps import get_current_user
from services.security import generate_account_number
from services.audit import write_audit_log

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.post("/", response_model=AccountResponse, status_code=201)
async def create_account(
    payload: AccountCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    account_number = generate_account_number()
    while True:
        result = await db.execute(select(Account).where(Account.account_number == account_number))
        if not result.scalar_one_or_none():
            break
        account_number = generate_account_number()

    account = Account(
        account_number=account_number,
        account_type=payload.account_type,
        user_id=current_user.id,
    )
    db.add(account)
    await db.commit()
    await db.refresh(account)

    await write_audit_log(db, "CREATE_ACCOUNT", "account", user_id=current_user.id,
                          entity_id=account.id, detail=f"Account {account_number} created",
                          ip_address=request.client.host)
    await db.commit()
    return account


@router.get("/", response_model=List[AccountResponse])
async def list_my_accounts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Account).where(Account.user_id == current_user.id))
    return result.scalars().all()


@router.get("/{account_number}/balance", response_model=AccountBalanceResponse)
async def get_balance(
    account_number: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Account).where(Account.account_number == account_number))
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    if account.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your account")
    return account


@router.get("/{account_number}", response_model=AccountResponse)
async def get_account_detail(
    account_number: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Account).where(Account.account_number == account_number))
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    if account.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your account")
    return account
