from alembic import context
from sqlalchemy import Connection

# モデルを追加したら、autogenerate の対象になるようここで import する
from database import Base, get_engine


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("--sql（オフラインモード）には対応していません")

# テストはテスト用 DB の接続を渡す。コマンド実行時は DATABASE_URL を使う
test_connection = context.config.attributes.get("connection")
if test_connection is not None:
    run_migrations(test_connection)
else:
    with get_engine().connect() as connection:
        run_migrations(connection)
