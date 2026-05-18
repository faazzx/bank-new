from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database.db import get_db
from models.user_account import User, Account, AccountStatus, UserRole
from models.transaction import Transaction, AuditLog, MonthlyStatement
from schemas.user_account import UserResponse, AccountResponse
from schemas.transaction import TransactionResponse, AuditLogResponse, StatementResponse
from services.deps import get_current_admin

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/users", response_model=List[UserResponse])
async def list_users(admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User))
    return result.scalars().all()


@router.patch("/users/{user_id}/activate")
async def activate_user(user_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = True
    await db.commit()
    return {"message": f"User {user_id} activated"}


@router.patch("/users/{user_id}/deactivate")
async def deactivate_user(user_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    await db.commit()
    return {"message": f"User {user_id} deactivated"}


@router.patch("/users/{user_id}/make-admin")
async def make_admin(user_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.role = UserRole.admin
    await db.commit()
    return {"message": f"User {user_id} is now an admin"}


@router.get("/accounts", response_model=List[AccountResponse])
async def list_all_accounts(admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Account))
    return result.scalars().all()


@router.patch("/accounts/{account_number}/freeze")
async def freeze_account(account_number: str, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Account).where(Account.account_number == account_number))
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    account.status = AccountStatus.frozen
    await db.commit()
    return {"message": f"Account {account_number} frozen"}


@router.patch("/accounts/{account_number}/unfreeze")
async def unfreeze_account(account_number: str, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Account).where(Account.account_number == account_number))
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    account.status = AccountStatus.active
    await db.commit()
    return {"message": f"Account {account_number} unfrozen"}


@router.get("/fraud/flagged-transactions", response_model=List[TransactionResponse])
async def flagged_transactions(
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=50, le=200),
):
    result = await db.execute(
        select(Transaction).where(Transaction.is_flagged == True)
        .order_by(Transaction.created_at.desc()).limit(limit)
    )
    return result.scalars().all()


@router.patch("/fraud/resolve/{transaction_id}")
async def resolve_flagged(transaction_id: int, admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Transaction).where(Transaction.id == transaction_id))
    txn = result.scalar_one_or_none()
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")
    txn.is_flagged = False
    txn.flag_reason = "Cleared by admin"
    await db.commit()
    return {"message": "Transaction cleared"}


@router.get("/audit-logs", response_model=List[AuditLogResponse])
async def get_audit_logs(
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=100, le=500),
    offset: int = Query(default=0),
):
    result = await db.execute(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)
    )
    return result.scalars().all()


@router.get("/statements", response_model=List[StatementResponse])
async def get_all_statements(admin: User = Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(MonthlyStatement).order_by(MonthlyStatement.generated_at.desc()))
    return result.scalars().all()
