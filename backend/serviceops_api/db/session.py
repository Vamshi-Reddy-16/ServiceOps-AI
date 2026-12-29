from collections.abc import Generator

from pymongo import MongoClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from serviceops_api.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


mongo_client = MongoClient(
    settings.mongodb_uri, serverSelectionTimeoutMS=settings.mongodb_server_selection_timeout_ms
)
mongo_database = mongo_client[settings.mongodb_database]


def postgres_ready() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def mongodb_ready() -> bool:
    try:
        mongo_client.admin.command("ping")
        return True
    except Exception:
        return False


def close_database_clients() -> None:
    engine.dispose()
    mongo_client.close()
