import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / '.env')


class Base(DeclarativeBase):
    pass


def database_engine(url=None):
    address = make_url(url or os.getenv('DATABASE_URL', 'sqlite:///./database/carsystem.db'))
    if address.get_backend_name() != 'sqlite' or not address.database or address.database == ':memory:':
        raise ValueError('DATABASE_URL debe apuntar a un archivo SQLite')
    path = (ROOT / address.database).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(address.set(database=str(path)), connect_args={'timeout': 15})

    @event.listens_for(engine, 'connect')
    def enable_integrity(connection, _):
        connection.execute('PRAGMA foreign_keys=ON')

    return engine


engine = database_engine()
Session = sessionmaker(bind=engine, expire_on_commit=False)


def write_lock(session):
    # SQLite serializes writers before any read that influences the update.
    session.execute(text('BEGIN IMMEDIATE'))
