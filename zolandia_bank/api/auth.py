"""Registration, sign-in, and Roblox ownership verification routes."""

import base64
import hashlib
import logging
import os
import re
import secrets
import unicodedata
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from pwdlib import PasswordHash
from pydantic import BaseModel, Field

from ..database import execute_sql, transaction
from ..security import require_csrf

router = APIRouter(prefix="/api/auth", tags=["authentication"])
password_hash = PasswordHash.recommended()
logger = logging.getLogger(__name__)

ROBLOX_AUTHORIZE_URL = "https://apis.roblox.com/oauth/v1/authorize"
ROBLOX_TOKEN_URL = "https://apis.roblox.com/oauth/v1/token"
ROBLOX_USERINFO_URL = "https://apis.roblox.com/oauth/v1/userinfo"
RESERVED_HANDLES = {
    "bank", "zolandiabank", "nationalbank", "government", "treasury",
    "president", "banker", "system", "support", "criminal",
}
LEET_TRANSLATION = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b"})
HANDLE_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,32}$")


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=12, max_length=128)


class Registration(Credentials):
    confirm_roblox_username: bool


def _setting(name: str) -> str | None:
    value = os.getenv(name, "").strip()
    return value or None


def _roblox_configured() -> bool:
    return bool(_setting("ROBLOX_CLIENT_ID") and _setting("ROBLOX_REDIRECT_URI"))


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _normalize_handle(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    ascii_value = ascii_value.casefold().translate(LEET_TRANSLATION)
    return re.sub(r"[^a-z]", "", ascii_value)


def _validate_handle(username: str) -> str:
    username = username.strip()
    if not HANDLE_PATTERN.fullmatch(username):
        raise HTTPException(status_code=422, detail="Use 3–32 letters, numbers, or underscores for your username.")
    normalized = _normalize_handle(username)
    if normalized in RESERVED_HANDLES:
        raise HTTPException(status_code=422, detail="That username is reserved. Choose another one.")
    return username


@router.get("/config")
def auth_config():
    return {"roblox_verification_available": _roblox_configured()}


@router.get("/csrf")
def csrf_token(request: Request):
    token = request.session.get("csrf_token")
    if not isinstance(token, str):
        token = secrets.token_urlsafe(32)
        request.session["csrf_token"] = token
    return {"csrf_token": token}


@router.get("/session")
def session_status(request: Request):
    user_id = request.session.get("user_id")
    if not isinstance(user_id, int):
        return {"authenticated": False}
    with transaction() as connection:
        row = execute_sql(connection, """
            SELECT a.public_username
              FROM users u JOIN accounts a ON a.owner_user_id = u.id AND a.account_type = 'personal'
             WHERE u.id = :user_id AND u.status = 'active'
        """, {"user_id": user_id}).mappings().one_or_none()
    if row is None:
        request.session.clear()
        return {"authenticated": False}
    return {"authenticated": True, "username": row["public_username"]}


@router.get("/roblox/start")
def roblox_start(request: Request):
    client_id = _setting("ROBLOX_CLIENT_ID")
    redirect_uri = _setting("ROBLOX_REDIRECT_URI")
    if not client_id or not redirect_uri:
        raise HTTPException(status_code=503, detail="Roblox ownership verification is not configured yet.")

    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    browser_binding = request.session.get("oauth_browser_binding")
    if not isinstance(browser_binding, str):
        browser_binding = secrets.token_urlsafe(32)
        request.session["oauth_browser_binding"] = browser_binding

    now = datetime.now(timezone.utc)
    with transaction() as connection:
        execute_sql(connection, "DELETE FROM oauth_state_challenges WHERE expires_at <= :now", {"now": now})
        execute_sql(connection, """
            INSERT INTO oauth_state_challenges (state_hash, session_binding_hash, code_verifier, expires_at)
            VALUES (:state_hash, :binding_hash, :verifier, :expires_at)
        """, {
            "state_hash": _sha256(state),
            "binding_hash": _sha256(browser_binding),
            "verifier": verifier,
            "expires_at": now + timedelta(minutes=10),
        })

    query = urlencode({
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid profile",
        "state": state,
        "code_challenge": _pkce_challenge(verifier),
        "code_challenge_method": "S256",
    })
    return RedirectResponse(f"{ROBLOX_AUTHORIZE_URL}?{query}", status_code=302)


@router.get("/roblox/callback")
def roblox_callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None):
    if error:
        raise HTTPException(status_code=400, detail="Roblox verification was cancelled or denied.")
    client_id = _setting("ROBLOX_CLIENT_ID")
    redirect_uri = _setting("ROBLOX_REDIRECT_URI")
    browser_binding = request.session.get("oauth_browser_binding")
    if not client_id or not redirect_uri or not code or not state or not isinstance(browser_binding, str):
        raise HTTPException(status_code=400, detail="The Roblox verification could not be completed. Start again.")

    with transaction() as connection:
        challenge = execute_sql(connection, """
            SELECT code_verifier
              FROM oauth_state_challenges
             WHERE state_hash = :state_hash
               AND session_binding_hash = :binding_hash
               AND expires_at > CURRENT_TIMESTAMP
             FOR UPDATE
        """, {
            "state_hash": _sha256(state),
            "binding_hash": _sha256(browser_binding),
        }).mappings().one_or_none()
        if challenge is None:
            raise HTTPException(status_code=400, detail="Roblox verification expired or could not be matched to this browser. Start again.")
        execute_sql(connection, "DELETE FROM oauth_state_challenges WHERE state_hash = :state_hash", {"state_hash": _sha256(state)})

    try:
        with httpx.Client(timeout=10.0, follow_redirects=False) as client:
            token_response = client.post(ROBLOX_TOKEN_URL, data={
                "grant_type": "authorization_code",
                "code": code,
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "code_verifier": challenge["code_verifier"],
            })
            token_response.raise_for_status()
            access_token = token_response.json().get("access_token")
            if not isinstance(access_token, str) or not access_token:
                raise ValueError("Roblox did not return an access token")
            profile_response = client.get(ROBLOX_USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"})
            profile_response.raise_for_status()
            profile = profile_response.json()
        roblox_user_id = int(profile["sub"])
        roblox_username = str(profile["preferred_username"])
        if roblox_user_id <= 0 or not roblox_username:
            raise ValueError("Roblox returned an invalid profile")
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        logger.warning("Roblox OAuth verification failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Roblox could not confirm your account. Start verification again.") from exc

    request.session.pop("user_id", None)
    request.session["verified_roblox"] = {"user_id": roblox_user_id, "username": roblox_username}
    request.session.pop("oauth_browser_binding", None)
    return RedirectResponse("/register?verified=1", status_code=303)


@router.get("/roblox/verified")
def verified_roblox(request: Request):
    verified = request.session.get("verified_roblox")
    if not isinstance(verified, dict):
        raise HTTPException(status_code=404, detail="Verify your Roblox account first.")
    return {
        "roblox_user_id": verified.get("user_id"),
        "roblox_username": verified.get("username"),
    }


@router.post("/register")
def register(payload: Registration, request: Request):
    require_csrf(request)
    username = _validate_handle(payload.username)
    if not payload.confirm_roblox_username:
        raise HTTPException(status_code=422, detail="Confirm the Roblox account shown before creating your account.")
    verified = request.session.get("verified_roblox")
    if not isinstance(verified, dict) or not isinstance(verified.get("user_id"), int):
        raise HTTPException(status_code=403, detail="Verify your Roblox account before registering.")

    roblox_user_id = verified["user_id"]
    hashed_password = password_hash.hash(payload.password)
    with transaction() as connection:
        vault = execute_sql(connection, """
            SELECT id, balance FROM accounts WHERE account_type = 'vault' FOR UPDATE
        """).mappings().one_or_none()
        if vault is None:
            raise HTTPException(status_code=503, detail="The bank vault is not available.")
        if vault["balance"] < Decimal("25.000"):
            raise HTTPException(status_code=409, detail="New account funding is temporarily unavailable.")

        try:
            user = execute_sql(connection, """
                INSERT INTO users (roblox_user_id, password_hash)
                VALUES (:roblox_user_id, :password_hash)
                RETURNING id
            """, {"roblox_user_id": roblox_user_id, "password_hash": hashed_password}).mappings().one()
            account = execute_sql(connection, """
                INSERT INTO accounts (account_type, public_username, owner_user_id)
                VALUES ('personal', :username, :user_id)
                RETURNING id
            """, {"username": username, "user_id": user["id"]}).mappings().one()
            financial_transaction = execute_sql(connection, """
                INSERT INTO transactions (transaction_type, initiated_by_user_id, message)
                VALUES ('account_opening', :user_id, 'Initial account funding')
                RETURNING id
            """, {"user_id": user["id"]}).mappings().one()
            for account_id, amount in ((vault["id"], Decimal("-25.000")), (account["id"], Decimal("25.000"))):
                execute_sql(connection, """
                    INSERT INTO ledger_entries (transaction_id, account_id, amount)
                    VALUES (:transaction_id, :account_id, :amount)
                """, {"transaction_id": financial_transaction["id"], "account_id": account_id, "amount": amount})
        except Exception as exc:
            # Re-raise database errors so the outer transaction rolls back every insert.
            from sqlalchemy.exc import IntegrityError
            if isinstance(exc, IntegrityError):
                raise HTTPException(status_code=409, detail="That Roblox account or website username is already registered.") from exc
            raise

    request.session.pop("verified_roblox", None)
    request.session["user_id"] = int(user["id"])
    request.session["csrf_token"] = secrets.token_urlsafe(32)
    return {"created": True, "username": username}


@router.post("/login")
def login(payload: Credentials, request: Request):
    require_csrf(request)
    with transaction() as connection:
        row = execute_sql(connection, """
            SELECT u.id, u.password_hash, u.status
              FROM users u
              JOIN accounts a ON a.owner_user_id = u.id AND a.account_type = 'personal'
             WHERE lower(a.public_username) = lower(:username)
        """, {"username": payload.username.strip()}).mappings().one_or_none()
    if row is None or not row["password_hash"]:
        raise HTTPException(status_code=401, detail="Username or password is incorrect.")
    try:
        valid_password = password_hash.verify(payload.password, row["password_hash"])
    except (ValueError, TypeError):
        valid_password = False
    if not valid_password:
        raise HTTPException(status_code=401, detail="Username or password is incorrect.")
    if row["status"] != "active":
        raise HTTPException(status_code=403, detail="This account is not available for sign-in.")
    request.session.clear()
    request.session["user_id"] = int(row["id"])
    request.session["csrf_token"] = secrets.token_urlsafe(32)
    return {"authenticated": True}


@router.post("/logout")
def logout(request: Request):
    require_csrf(request)
    request.session.clear()
    return {"authenticated": False}
