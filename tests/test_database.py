from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text

from tests.conftest import ROOT, rollback_session


def test_migrations_match_models(test_engine: Engine):
    """モデルを変えたのにマイグレーションを作り忘れていたら失敗する。"""
    with test_engine.connect() as connection:
        config = Config(ROOT / "alembic.ini")
        config.attributes["connection"] = connection
        command.check(config)


def test_committed_data_is_rolled_back(test_engine: Engine):
    with rollback_session(test_engine) as session:
        session.execute(text("CREATE TABLE isolation_probe (id integer)"))
        session.commit()

    assert not inspect(test_engine).has_table("isolation_probe")
