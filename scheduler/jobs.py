from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select
from datetime import datetime
from decimal import Decimal

from database.db import AsyncSessionLocal
from models.user_account import Account
from models.transaction import Transaction, MonthlyStatement

scheduler = AsyncIOScheduler()


async def generate_monthly_statements():
    now = datetime.utcnow()
    if now.month == 1:
        year, month = now.year - 1, 12
    else:
        year, month = now.year, now.month - 1

    month_str = f"{year}-{month:02d}"
    month_start = datetime(year, month, 1)
    month_end = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)

    async with AsyncSessionLocal() as db:
        accounts_result = await db.execute(select(Account))
        accounts = accounts_result.scalars().all()

        for account in accounts:
            existing = await db.execute(
                select(MonthlyStatement).where(
                    MonthlyStatement.account_id == account.id,
                    MonthlyStatement.month == month_str,
                )
            )
            if existing.scalar_one_or_none():
                continue

            txn_result = await db.execute(
                select(Transaction).where(
                    ((Transaction.from_account_id == account.id) |
                     (Transaction.to_account_id == account.id)),
                    Transaction.created_at >= month_start,
                    Transaction.created_at < month_end,
                )
            )
            txns = txn_result.scalars().all()

            total_credits = Decimal("0.00")
            total_debits = Decimal("0.00")
            for txn in txns:
                if txn.to_account_id == account.id:
                    total_credits += txn.amount
                elif txn.from_account_id == account.id:
                    total_debits += txn.amount

            opening_balance = account.balance - total_credits + total_debits
            statement = MonthlyStatement(
                account_id=account.id,
                month=month_str,
                opening_balance=opening_balance,
                closing_balance=account.balance,
                total_credits=total_credits,
                total_debits=total_debits,
            )
            db.add(statement)

        await db.commit()
        print(f"[Scheduler] Statements generated for {month_str}")


def start_scheduler():
    scheduler.add_job(
        generate_monthly_statements,
        trigger=CronTrigger(day=1, hour=0, minute=0),
        id="monthly_statements",
        replace_existing=True,
    )
    scheduler.start()


def stop_scheduler():
    scheduler.shutdown()
