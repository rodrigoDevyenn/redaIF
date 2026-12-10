from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings

args = {}
if settings.database_url.startswith("sqlite"):  # só para SQLite
    args = {"check_same_thread": False, "timeout": 30}

engine = create_engine(settings.database_url, connect_args=args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):  # mãe de todas as entidades
    pass


def get_db():  # 1 sessão por requisição
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
