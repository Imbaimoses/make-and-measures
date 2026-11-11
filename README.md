# Make & Measures

Independent Django business-management project. This repository is separate from the LPG inventory project.

## Status

Initial foundation only; not production-ready and must not be used for live transactions. No cloud resources have been created. The project follows the KSh 0 policy: free local tools, no subscriptions, no billable hosting. SQLite is the local default.

## Local setup (Windows PowerShell)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py runserver
```

Run `python manage.py check` and `python manage.py test` to verify locally. No local or CI tests are claimed as run until their results are inspected.
