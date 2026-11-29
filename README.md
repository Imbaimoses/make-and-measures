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