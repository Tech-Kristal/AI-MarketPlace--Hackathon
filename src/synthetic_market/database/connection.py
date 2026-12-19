import sqlite3
from pathlib import Path


# Project ko root directory
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Database ko file location
DATABASE_PATH = PROJECT_ROOT / "data" / "market.db"


def get_connection():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    return connection
