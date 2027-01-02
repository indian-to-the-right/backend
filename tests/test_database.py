from sqlalchemy import text

from database import engine


def test_uses_test_database():
    with engine.connect() as connection:
        name = connection.execute(text("SELECT current_database()")).scalar()
        assert name == "backend_test"
