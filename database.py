import os
from functools import cache

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session

load_dotenv()


@cache
def get_engine():
    url = make_url(os.environ["DATABASE_URL"])
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    return create_engine(url, hide_parameters=True, pool_pre_ping=True)


def get_db():
    with Session(get_engine()) as session:
        yield session


class Base(DeclarativeBase):
    pass
