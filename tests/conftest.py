from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from config import get_settings
from database import get_session
from main import app

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def test_engine() -> Iterator[Engine]:
    """テスト用 DB を空にし、マイグレーションを最初から適用する。"""
    test_url = get_settings().test_database_url
    if test_url is None:
        pytest.fail("TEST_DATABASE_URL を設定してください（.env.example を参照）")
    # 開発用 DB を誤って消さないための安全策
    if not (make_url(test_url).database or "").endswith("_test"):
        pytest.fail("TEST_DATABASE_URL の DB 名は _test で終わる必要があります")

    engine = create_engine(test_url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    with engine.connect() as connection:
        config = Config(ROOT / "alembic.ini")
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    yield engine
    engine.dispose()


@contextmanager
def rollback_session(test_engine: Engine) -> Iterator[Session]:
    """テスト内で commit しても、終了時にすべて取り消されるセッション。"""
    with test_engine.connect() as connection:
        transaction = connection.begin()
        with Session(
            connection, join_transaction_mode="create_savepoint"
        ) as test_session:
            yield test_session
        transaction.rollback()


@pytest.fixture
def session(test_engine: Engine) -> Iterator[Session]:
    with rollback_session(test_engine) as test_session:
        yield test_session


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
