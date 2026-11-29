import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL")

if DATABASE_URL:
    # PostgreSQL: el de docker compose o Azure Database for PostgreSQL (con ?sslmode=require en la URL).
    # pool_pre_ping valida la conexión antes de usarla: Azure cierra las conexiones inactivas y, sin esto,
    # la primera petición después de un rato fallaría con "server closed the connection unexpectedly".
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
else:
    # Desarrollo local: SQLite
    DB_DIR = "data"
    os.makedirs(DB_DIR, exist_ok=True)
    SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_DIR}/usuarios.db"
    engine = create_engine(
        SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()