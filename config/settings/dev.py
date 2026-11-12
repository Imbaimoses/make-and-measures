from .base import *

DEBUG = True

# Keep local access convenient while still allowing an explicit .env override.
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]
