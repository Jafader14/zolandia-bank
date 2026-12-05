# Zolandia National Bank

Stage 1 establishes the FastAPI application structure and the public currency rates experience.

## Run locally

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Open `http://127.0.0.1:8000/rates` for the interactive currency page. The Roblox transmitter endpoint remains at `GET /zx-rate`; send the `byte: 1` or `byte: 2` request header to select a packed BCD byte. The endpoint is omitted from the website navigation and API documentation.

## Architecture

- `main.py`: FastAPI application setup and static file mounting.
- `zolandia_bank/api/`: HTTP route modules.
- `zolandia_bank/rates.py`: silver pricing, BCD encoding, and foreign-exchange data service.
- `zolandia_bank/config.py`: shared paths and cache/provider settings.
- `static/`: HTML, CSS, and JavaScript for the rates page.

The ZNX/USD value is calculated from the market value of 2.4 grams of 90%-purity coin silver. Non-USD rates are fetched from the Open ER API and cached separately; a failed refresh leaves the last successful rates available. The existing `/zx-rate` response remains `{"value": "..."}` and preserves its `byte` selection behavior.

## Render

The root `Procfile` runs database migrations before starting FastAPI on Render's assigned `$PORT`. Configure the Render service as a Python web service and use `pip install -r requirements.txt` as the build command. Set the PostgreSQL connection and authentication environment variables in Render before deploying.

## PostgreSQL database (Stage 2)

Install PostgreSQL and pgAdmin, create a PostgreSQL database named `zolandia_bank` and a database user, then install the project dependencies. The SQL migration uses the `psycopg` driver. Set `DATABASE_URL` to the connection string shown in `.env.example`, replacing the sample password. For local PostgreSQL, the usual form is `postgresql+psycopg://zolandia:YOUR_PASSWORD@localhost:5432/zolandia_bank`.

In PowerShell, set the URL for the current terminal session with `$env:DATABASE_URL="postgresql+psycopg://zolandia:YOUR_PASSWORD@localhost:5432/zolandia_bank"`. In macOS/Linux shells, use `export DATABASE_URL='postgresql+psycopg://zolandia:YOUR_PASSWORD@localhost:5432/zolandia_bank'`. Apply the schema with `alembic upgrade head`. The versioned SQL is in `migrations/versions/0001_financial_core.sql`; Alembic records applied revisions in its version table. In pgAdmin, register the PostgreSQL server with host `localhost`, port `5432`, and the database username/password, then open `zolandia_bank` to browse tables and run SQL.

The migration creates a zero-balance bank vault; no opening funds are assumed. Money is represented with three decimal places in ZNX. Every financial transaction needs at least two ledger entries whose signed amounts sum to zero. Ledger inserts update account balances atomically, reject overdrafts, and cannot be edited or deleted.

Ledger entry amounts are signed: positive values credit an account and negative values debit it. Add paired entries within the same database transaction so the migration's deferred check can verify the event balances before commit.

## Registration and sign-in (Stage 3)

Set a private `SESSION_SECRET` in the deployment environment. Create a Roblox OAuth app with `openid` and `profile` scopes and add its client ID plus the exact HTTPS callback URL to `ROBLOX_CLIENT_ID` and `ROBLOX_REDIRECT_URI`. Keep OAuth and session secrets in Render's environment settings, never in Git. The registration page uses Roblox's OAuth PKCE flow to verify the Roblox account ID and current username before creating a bank account.

The first personal account is funded with 25.000 ZNX from the bank vault in the same SQL transaction that creates its user and ledger records; registration stops if the vault cannot fund it. Website passwords are Argon2 hashed. Transfers lock both accounts, validate balances and status on the server, create balanced ledger entries atomically, and notify the recipient. The dashboard also supports personal notes, history, and unread notifications.
