# Make & Measures

A separate Django business-management project for MAKE & MEASURES.

This repository is independent from the LPG inventory project and is intended for the early project foundation only.

## Status

This is an initial project skeleton. It is not production-ready and must not be used for live transactions.

## Local setup (Windows PowerShell)

```powershell
# 1) Create and activate a virtual environment
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2) Install dependencies
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 3) Copy environment variables
Copy-Item .env.example .env

# 4) Create local database and run checks
python manage.py migrate
python manage.py check
```

## Project structure

```text
make-measures/
├── config/
│   └── settings/
├── apps/
│   ├── accounts/
│   ├── core/
│   ├── catalog/
│   ├── inventory/
│   ├── suppliers/
│   ├── purchases/
│   ├── customers/
│   ├── sales/
│   ├── payments/
│   ├── promotions/
│   ├── commissions/
│   ├── expenses/
│   ├── returns/
│   ├── receipts/
│   ├── reports/
│   └── audit/
├── templates/
├── static/
├── media/
├── requirements/
├── tests/
├── .env.example
├── .gitignore
├── manage.py
├── requirements.txt
├── README.md
└── project_status.txt
```

## Next steps

- Configure local PostgreSQL and verify the connection.
- Create the initial Django apps and database models.
- Implement authentication and role-based access.
- Build the administrator dashboard and product catalogue.
- Then add inventory, purchases, sales, payments, promotions, reports, and security tests.

Do not deploy or claim live functionality before the required checks are completed.
