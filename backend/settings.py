"""Deployment settings shared by SQLite, engine workers and the startup command."""
import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
if os.environ.get("AURA_ENV") != "production":
    load_dotenv(BACKEND_DIR / ".env")
PRODUCTION = os.environ.get("AURA_ENV", "development") == "production"
DATA_DIR = Path(os.environ.get("AURA_DATA_DIR", str(BACKEND_DIR))).resolve()
DB_PATH = Path(os.environ.get("AURA_DB_PATH", str(DATA_DIR / "chess_coach.db"))).resolve()
AUTH_DB_PATH = Path(os.environ.get("AURA_AUTH_DB_PATH", str(DATA_DIR / "accounts.db"))).resolve()


def validate_storage():
    if PRODUCTION:
        mount = os.environ.get("RAILWAY_VOLUME_MOUNT_PATH")
        if not mount or DATA_DIR != Path(mount).resolve():
            raise RuntimeError("Production requires a persistent volume mounted at AURA_DATA_DIR.")
        if any(not path.is_relative_to(DATA_DIR) for path in (DB_PATH, AUTH_DB_PATH)):
            raise RuntimeError("Both SQLite databases must be inside AURA_DATA_DIR.")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
