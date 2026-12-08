from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, scoped_session
from Config import DATABASE_URL


def start() -> scoped_session:
    # pool_pre_ping / pool_recycle: hosted Postgres (Render etc.) silently drops idle connections,
    # without these the bot starts throwing "server closed the connection unexpectedly".
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=300)
    BASE.metadata.bind = engine
    BASE.metadata.create_all(engine)
    return scoped_session(sessionmaker(bind=engine, autoflush=False))


BASE = declarative_base()
SESSION = start()
