"""Quick database connectivity check."""

from sqlalchemy import create_engine, text
from src.config.settings import settings

DATABASE_URL = (
    f"postgresql+psycopg://"
    f"{settings.DB_USER}:"
    f"{settings.DB_PASSWORD}@"
    f"{settings.DB_HOST}:"
    f"{settings.DB_PORT}/"
    f"{settings.DB_NAME}"
)

print(f"Connecting to: {settings.DB_HOST}:{settings.DB_PORT}/{settings.DB_NAME}")
print(f"User: {settings.DB_USER}")
print()

try:
    engine = create_engine(DATABASE_URL)
    with engine.connect() as conn:
        result = conn.execute(text("SELECT version();"))
        version = result.fetchone()[0]
        print(f"SUCCESS — Connected to PostgreSQL")
        print(f"Version: {version}")

        result = conn.execute(text("SELECT current_database();"))
        db = result.fetchone()[0]
        print(f"Database: {db}")

except Exception as e:
    print(f"FAILED — {type(e).__name__}: {e}")
