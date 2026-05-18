# 🏦 NetBanking API — v2

Banking REST API built with **FastAPI + MySQL**. Tested via **Postman**.

---

## 📁 Project Structure

```
banking_v2/
├── main.py
├── config.py
├── requirements.txt
├── .env.example
├── database/db.py
├── models/
│   ├── user_account.py       # User, Account
│   └── transaction.py        # Transaction, AuditLog, MonthlyStatement
├── schemas/
│   ├── user_account.py
│   └── transaction.py
├── routers/
│   ├── auth.py               # Register, Login, 2FA
│   ├── accounts.py           # Create, List, Balance
│   ├── transactions.py       # Deposit, Withdraw, Transfer, History
│   └── admin.py              # Admin controls
├── services/
│   ├── security.py           # JWT, bcrypt, AES, TOTP
│   ├── deps.py               # get_current_user, get_current_admin
│   └── audit.py              # write_audit_log()
└── scheduler/jobs.py         # Monthly statement cron
```

---

## ⚙️ Packages Used (all stable)

| Package | Version | Purpose |
|---|---|---|
| fastapi | 0.104.1 | Web framework |
| uvicorn | 0.24.0 | ASGI server |
| sqlalchemy | 2.0.23 | ORM (async) |
| aiomysql | 0.2.0 | Async MySQL driver |
| pymysql | 1.1.0 | MySQL driver fallback |
| pydantic | 2.5.0 | Data validation |
| pydantic-settings | 2.1.0 | .env config |
| python-jose | 3.3.0 | JWT tokens |
| passlib | 1.7.4 | Password hashing |
| bcrypt | 4.0.1 | bcrypt backend |
| python-multipart | 0.0.6 | Form data (login) |
| pyotp | 2.9.0 | 2FA TOTP |
| qrcode | 7.4.2 | QR code for 2FA |
| Pillow | 10.1.0 | Image backend for qrcode |
| APScheduler | 3.10.4 | Cron scheduler |
| cryptography | 41.0.7 | AES encryption |
| alembic | 1.12.1 | DB migrations |

---

## 🚀 Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
```

Fill in your MySQL credentials in `.env`.

### 3. Create MySQL database

```sql
CREATE DATABASE banking_db;
```

### 4. Run

```bash
uvicorn main:app --reload
```

- API: `http://localhost:8000`
- Swagger docs: `http://localhost:8000/docs`

Tables are created automatically on startup.

---

## 🔑 First Admin Setup

Register normally via `/auth/register`, then run this in MySQL:

```sql
UPDATE users SET role = 'admin' WHERE email = 'your@email.com';
```

---

## 📮 Postman Testing — Step by Step

### 1. Register
```
POST /auth/register
Body (JSON):
{
  "full_name": "John Doe",
  "email": "john@example.com",
  "password": "secret123"
}
```

### 2. Login
```
POST /auth/login
Content-Type: application/x-www-form-urlencoded

username=john@example.com&password=secret123
```
Copy the `access_token`.

### 3. Add Auth Header (all protected routes)
```
Authorization: Bearer <your_token>
```

### 4. Create Account
```
POST /accounts/
Body: { "account_type": "savings" }
```

### 5. Deposit
```
POST /transactions/deposit
Body:
{
  "account_number": "123456789012",
  "amount": 5000,
  "description": "First deposit"
}
```

### 6. Transfer
```
POST /transactions/transfer
Body:
{
  "from_account_number": "111111111111",
  "to_account_number": "222222222222",
  "amount": 500,
  "description": "Sending money"
}
```

### 7. Transaction History
```
GET /transactions/history/123456789012?limit=10&offset=0
```

### 8. Setup 2FA
```
POST /auth/2fa/setup          → get secret
GET  /auth/2fa/qrcode         → scan PNG with Google Authenticator
POST /auth/2fa/verify?code=123456  → activate
```

---

## 🛡️ Admin Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/admin/users` | List all users |
| PATCH | `/admin/users/{id}/activate` | Activate user |
| PATCH | `/admin/users/{id}/deactivate` | Deactivate user |
| PATCH | `/admin/users/{id}/make-admin` | Promote to admin |
| GET | `/admin/accounts` | All accounts |
| PATCH | `/admin/accounts/{acc}/freeze` | Freeze account |
| PATCH | `/admin/accounts/{acc}/unfreeze` | Unfreeze account |
| GET | `/admin/fraud/flagged-transactions` | Transactions > 10,000 |
| PATCH | `/admin/fraud/resolve/{id}` | Clear fraud flag |
| GET | `/admin/audit-logs` | Full audit trail |
| GET | `/admin/statements` | Monthly statements |

---

## 🔒 Security

- Passwords hashed with **bcrypt**
- Tokens signed with **JWT HS256**, expire in 30 min
- **2FA** via TOTP (RFC 6238), works with Google Authenticator
- **AES-256-CBC** encryption available for sensitive data
- Transactions over **10,000** are auto-flagged for admin review
- Every action written to `audit_logs` table with timestamp + IP
