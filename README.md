# Make & Measures

Independent Django business-management project. This repository is separate from the LPG inventory project.

## Status

Early development foundation; not production-ready and must not be used for live transactions. The repository currently has project setup documentation, requirements, and a Django project is being implemented in separate commits. No cloud resources have been created. The project follows the mandatory KSh 0 policy: free local tools, no subscriptions, no billable hosting. SQLite is the local default.

## Local setup (Windows PowerShell)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py runserver
```

Run `python manage.py check` and `python manage.py test` to verify locally. Do not treat checks as passed until their output is inspected.
