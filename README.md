# Make & Measures

A separate Django business-management project for MAKE & MEASURES.

This repository is independent from the LPG inventory project. The current code is an early development foundation and is not production-ready or suitable for live transactions.

## Windows PowerShell setup

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py check
python manage.py test
```

The default local database configuration is SQLite. For local PostgreSQL, edit the untracked `.env` file: set `DB_ENGINE=django.db.backends.postgresql`, and set the PostgreSQL database name, user, and password. Never commit `.env` or share its secrets.

Do not run migrations against PostgreSQL until the project defines its custom account model and initial migration plan. The existing SQLite database is disposable development data only; it is separate from the LPG database.

## Current foundation

- Django project and settings split for development and production
- Modular app package layout
- Basic landing page and its first automated test
- Local environment-variable loading
- SQLite default and optional local PostgreSQL configuration

## Planned work

Implement the custom account model before the first PostgreSQL migration, then establish the relational model design, permissions, catalogue, inventory, and business workflows. Do not deploy or use for live transactions until security, payment, backup, restore, and acceptance testing are complete.
