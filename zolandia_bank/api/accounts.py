"""Personal dashboards, notes, transfers, and in-site notifications."""

from decimal import Decimal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, condecimal

from ..database import execute_sql, transaction
from ..security import current_user_id, require_csrf

router = APIRouter(prefix="/api", tags=["personal accounts"])
MoneyAmount = condecimal(gt=0, max_digits=24, decimal_places=3)


class NoteUpdate(BaseModel):
    notes: str = Field(max_length=4000)


class TransferRequest(BaseModel):
    recipient_username: str = Field(min_length=3, max_length=32)
    amount: MoneyAmount
    message: str = Field(default="", max_length=256)


@router.get("/dashboard")
def dashboard(request: Request):
    user_id = current_user_id(request)
    with transaction() as connection:
        account = execute_sql(connection, """
            SELECT u.id AS user_id, u.roblox_user_id, u.government_rank, u.credit_score,
                   u.personal_notes, u.status, a.id AS account_id, a.public_username,
                   a.balance, a.debt
              FROM users u
              JOIN accounts a ON a.owner_user_id = u.id AND a.account_type = 'personal'
             WHERE u.id = :user_id
        """, {"user_id": user_id}).mappings().one_or_none()
        if account is None or account["status"] != "active":
            request.session.clear()
            raise HTTPException(status_code=403, detail="This account is not available.")
        history = execute_sql(connection, """
            SELECT t.id, t.transaction_type, t.message, t.created_at,
                   entry.amount,
                   CASE WHEN entry.amount > 0 THEN 'in' ELSE 'out' END AS direction,
                   COALESCE(other.public_username,
                       CASE WHEN other.account_type = 'vault' THEN 'Bank vault' ELSE 'Bank' END) AS counterparty
              FROM ledger_entries entry
              JOIN transactions t ON t.id = entry.transaction_id
              LEFT JOIN LATERAL (
                    SELECT other_account.public_username, other_account.account_type
                      FROM ledger_entries other_entry
                      JOIN accounts other_account ON other_account.id = other_entry.account_id
                     WHERE other_entry.transaction_id = entry.transaction_id
                       AND other_entry.account_id <> entry.account_id
                     ORDER BY other_entry.id LIMIT 1
              ) other ON TRUE
             WHERE entry.account_id = :account_id
             ORDER BY t.created_at DESC, t.id DESC
             LIMIT 50
        """, {"account_id": account["account_id"]}).mappings().all()
        notifications = execute_sql(connection, """
            SELECT id, notification_type, title, body, created_at, read_at
              FROM notifications WHERE user_id = :user_id
             ORDER BY created_at DESC, id DESC LIMIT 40
        """, {"user_id": user_id}).mappings().all()
        unread_count = execute_sql(connection, """
            SELECT count(*) FROM notifications WHERE user_id = :user_id AND read_at IS NULL
        """, {"user_id": user_id}).scalar_one()

    return {
        "user": {
            "id": account["user_id"],
            "roblox_user_id": str(account["roblox_user_id"]),
            "username": account["public_username"],
            "government_rank": account["government_rank"],
            "credit_score": account["credit_score"],
            "personal_notes": account["personal_notes"],
            "status": account["status"],
        },
        "account": {
            "balance": format(account["balance"], ".3f"),
            "debt": format(account["debt"], ".3f"),
            "can_send": account["debt"] <= Decimal("350.000"),
        },
        "transactions": [{
            "id": row["id"], "type": row["transaction_type"], "direction": row["direction"],
            "amount": format(abs(row["amount"]), ".3f"), "counterparty": row["counterparty"],
            "message": row["message"], "created_at": row["created_at"].isoformat(),
        } for row in history],
        "notifications": [{
            "id": row["id"], "type": row["notification_type"], "title": row["title"],
            "body": row["body"], "created_at": row["created_at"].isoformat(),
            "unread": row["read_at"] is None,
        } for row in notifications],
        "unread_count": int(unread_count),
    }


@router.patch("/notes")
def update_notes(payload: NoteUpdate, request: Request):
    require_csrf(request)
    user_id = current_user_id(request)
    with transaction() as connection:
        result = execute_sql(connection, """
            UPDATE users SET personal_notes = :notes, updated_at = CURRENT_TIMESTAMP
             WHERE id = :user_id AND status = 'active'
        """, {"notes": payload.notes, "user_id": user_id})
        if result.rowcount != 1:
            raise HTTPException(status_code=403, detail="This account is not available.")
    return {"saved": True}


@router.post("/transfers")
def transfer(payload: TransferRequest, request: Request):
    require_csrf(request)
    user_id = current_user_id(request)
    recipient_name = payload.recipient_username.strip()
    amount = Decimal(payload.amount)
    if amount.quantize(Decimal("0.001")) != amount:
        raise HTTPException(status_code=422, detail="Amounts can have at most three decimal places.")

    with transaction() as connection:
        recipient = execute_sql(connection, """
            SELECT u.id AS user_id, u.status, a.id AS account_id, a.public_username
              FROM accounts a JOIN users u ON u.id = a.owner_user_id
             WHERE a.account_type = 'personal' AND lower(a.public_username) = lower(:username)
        """, {"username": recipient_name}).mappings().one_or_none()
        if recipient is None:
            raise HTTPException(status_code=404, detail="That player account could not be found.")
        if recipient["user_id"] == user_id:
            raise HTTPException(status_code=422, detail="Choose another player as the recipient.")

        locked = execute_sql(connection, """
            SELECT u.id AS user_id, u.status, a.id AS account_id, a.balance, a.debt
              FROM accounts a JOIN users u ON u.id = a.owner_user_id
             WHERE a.id IN (:sender_account_id, :recipient_account_id)
             ORDER BY a.id
             FOR UPDATE OF u, a
        """, {
            "sender_account_id": execute_sql(connection, """
                SELECT id FROM accounts WHERE account_type = 'personal' AND owner_user_id = :user_id
            """, {"user_id": user_id}).scalar_one_or_none(),
            "recipient_account_id": recipient["account_id"],
        }).mappings().all()
        locked_by_id = {row["user_id"]: row for row in locked}
        sender = locked_by_id.get(user_id)
        recipient_locked = locked_by_id.get(recipient["user_id"])
        if sender is None or recipient_locked is None:
            raise HTTPException(status_code=401, detail="Sign in again to continue.")
        if sender["status"] != "active":
            raise HTTPException(status_code=403, detail="This account cannot send money.")
        if sender["debt"] > Decimal("350.000"):
            raise HTTPException(status_code=403, detail="Sending is paused while outstanding debt is above 350 ZNX.")
        if recipient_locked["status"] != "active":
            raise HTTPException(status_code=409, detail="That account cannot receive money right now.")
        if sender["balance"] < amount:
            raise HTTPException(status_code=409, detail="There is not enough available balance for this transfer.")

        financial_transaction = execute_sql(connection, """
            INSERT INTO transactions (transaction_type, initiated_by_user_id, message)
            VALUES ('transfer', :user_id, :message) RETURNING id
        """, {"user_id": user_id, "message": payload.message.strip() or None}).mappings().one()
        for account_id, signed_amount in (
            (sender["account_id"], -amount),
            (recipient_locked["account_id"], amount),
        ):
            execute_sql(connection, """
                INSERT INTO ledger_entries (transaction_id, account_id, amount)
                VALUES (:transaction_id, :account_id, :amount)
            """, {
                "transaction_id": financial_transaction["id"],
                "account_id": account_id,
                "amount": signed_amount,
            })
        sender_name = execute_sql(connection, """
            SELECT public_username FROM accounts WHERE id = :account_id
        """, {"account_id": sender["account_id"]}).scalar_one()
        body = f"{sender_name} sent {amount:.3f} ZNX."
        if payload.message.strip():
            body += f" Message: {payload.message.strip()}"
        execute_sql(connection, """
            INSERT INTO notifications (user_id, notification_type, title, body, transaction_id)
            VALUES (:user_id, 'money_received', 'Money received', :body, :transaction_id)
        """, {
            "user_id": recipient_locked["user_id"], "body": body,
            "transaction_id": financial_transaction["id"],
        })

    return {"sent": True, "amount": format(amount, ".3f"), "recipient": recipient["public_username"]}


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int, request: Request):
    require_csrf(request)
    user_id = current_user_id(request)
    with transaction() as connection:
        execute_sql(connection, """
            UPDATE notifications SET read_at = CURRENT_TIMESTAMP
             WHERE id = :notification_id AND user_id = :user_id AND read_at IS NULL
        """, {"notification_id": notification_id, "user_id": user_id})
    return {"read": True}
