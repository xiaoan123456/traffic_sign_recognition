from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# TRAE / 本地使用 SQLite，无需 MySQL
SQLALCHEMY_DATABASE_URL = "sqlite:///./traffic.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
