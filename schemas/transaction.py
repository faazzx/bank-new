from pydantic import BaseModel, field_validator
from typing import Optional
from datetime import datetime
from decimal import Decimal
from models.transaction import TransactionType, TransactionStatus


class DepositRequest(BaseModel):
    account_number: str
    amount: Decimal
    description: Optional[str] = None

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v):
        if v <= 0:
            raise ValueError("Amount must be positive")
        return v


class WithdrawalRequest(BaseModel):
    account_number: str
    amount: Decimal
    description: Optional[str] = None

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v):
        if v <= 0:
            raise ValueError("Amount must be positive")
        return v


class TransferRequest(BaseModel):
    from_account_number: str
    to_account_number: str
    amount: Decimal
    description: Optional[str] = None

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v):
        if v <= 0:
            raise ValueError("Amount must be positive")
        return v


class TransactionResponse(BaseModel):
    id: int
    transaction_ref: str
    transaction_type: TransactionType
    status: TransactionStatus
    amount: Decimal
    description: Optional[str]
    from_account_id: Optional[int]
    to_account_id: Optional[int]
    is_flagged: bool
    flag_reason: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditLogResponse(BaseModel):
    id: int
    user_id: Optional[int]
    action: str
    entity: str
    entity_id: Optional[int]
    detail: Optional[str]
    ip_address: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class StatementResponse(BaseModel):
    account_id: int
    month: str
    opening_balance: Decimal
    closing_balance: Decimal
    total_credits: Decimal
    total_debits: Decimal
    generated_at: datetime

    model_config = {"from_attributes": True}
