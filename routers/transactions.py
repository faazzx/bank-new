import uuid
from decimal import Decimal
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database.db import get_db
from models.user_account import User, Account, AccountStatus
from models.transaction import Transaction, TransactionType, TransactionStatus
from schemas.transaction import (
    DepositRequest, WithdrawalRequest, TransferRequest, TransactionResponse
)
from services.deps import get_current_user
from services.audit import write_audit_log

router = APIRouter(prefix="/transactions", tags=["Transactions"])

FRAUD_THRESHOLD = Decimal("10000.00")


def _new_ref() -> str:
    return str(uuid.uuid4())


async def _get_active_account(db: AsyncSession, account_number: str) -> Account:
    result = await db.execute(select(Account).where(Account.account_number == account_number))
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail=f"Account {account_number} not found")
    if account.status != AccountStatus.active:
        raise HTTPException(status_code=400, detail=f"Account {account_number} is not active")
    return account


@router.post("/deposit", response_model=TransactionResponse)
async def deposit(
    payload: DepositRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    async with db.begin():
        account = await _get_active_account(db, payload.account_number)
        if account.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Not your account")

        account.balance += payload.amount
        flagged = payload.amount > FRAUD_THRESHOLD

        txn = Transaction(
            transaction_ref=_new_ref(),
            transaction_type=TransactionType.deposit,
            status=TransactionStatus.completed,
            amount=payload.amount,
            description=payload.description,
            to_account_id=account.id,
            is_flagged=flagged,
            flag_reason="Large deposit exceeds threshold" if flagged else None,
        )
        db.add(txn)
        await db.flush()
        await write_audit_log(db, "DEPOSIT", "transaction", user_id=current_user.id,
                              entity_id=txn.id,
                              detail=f"Deposited {payload.amount} to {payload.account_number}",
                              ip_address=request.client.host)

    await db.refresh(txn)
    return txn


@router.post("/withdraw", response_model=TransactionResponse)
async def withdraw(
    payload: WithdrawalRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    async with db.begin():
        account = await _get_active_account(db, payload.account_number)
        if account.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Not your account")
        if account.balance < payload.amount:
            raise HTTPException(status_code=400, detail="Insufficient funds")

        account.balance -= payload.amount
        flagged = payload.amount > FRAUD_THRESHOLD

        txn = Transaction(
            transaction_ref=_new_ref(),
            transaction_type=TransactionType.withdrawal,
            status=TransactionStatus.completed,
            amount=payload.amount,
            description=payload.description,
            from_account_id=account.id,
            is_flagged=flagged,
            flag_reason="Large withdrawal exceeds threshold" if flagged else None,
        )
        db.add(txn)
        await db.flush()
        await write_audit_log(db, "WITHDRAWAL", "transaction", user_id=current_user.id,
                              entity_id=txn.id,
                              detail=f"Withdrew {payload.amount} from {payload.account_number}",
                              ip_address=request.client.host)

    await db.refresh(txn)
    return txn


@router.post("/transfer", response_model=TransactionResponse)
async def transfer(
    payload: TransferRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.from_account_number == payload.to_account_number:
        raise HTTPException(status_code=400, detail="Cannot transfer to the same account")

    async with db.begin():
        from_account = await _get_active_account(db, payload.from_account_number)
        to_account = await _get_active_account(db, payload.to_account_number)

        if from_account.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Not your account")
        if from_account.balance < payload.amount:
            raise HTTPException(status_code=400, detail="Insufficient funds")

        from_account.balance -= payload.amount
        to_account.balance += payload.amount
        flagged = payload.amount > FRAUD_THRESHOLD

        txn = Transaction(
            transaction_ref=_new_ref(),
            transaction_type=TransactionType.transfer,
            status=TransactionStatus.completed,
            amount=payload.amount,
            description=payload.description,
            from_account_id=from_account.id,
            to_account_id=to_account.id,
            is_flagged=flagged,
            flag_reason="Large transfer exceeds threshold" if flagged else None,
        )
        db.add(txn)
        await db.flush()
        await write_audit_log(db, "TRANSFER", "transaction", user_id=current_user.id,
                              entity_id=txn.id,
                              detail=f"Transferred {payload.amount} from {payload.from_account_number} to {payload.to_account_number}",
                              ip_address=request.client.host)

    await db.refresh(txn)
    return txn


@router.get("/history/{account_number}", response_model=List[TransactionResponse])
async def transaction_history(
    account_number: str,
    limit: int = Query(default=20, le=100),
    offset: int = Query(default=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Account).where(Account.account_number == account_number))
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    if account.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your account")

    txn_result = await db.execute(
        select(Transaction)
        .where(
            (Transaction.from_account_id == account.id) |
            (Transaction.to_account_id == account.id)
        )
        .order_by(Transaction.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return txn_result.scalars().all()
