from sqlalchemy import text

from database import get_engine


def test_uses_test_database():
    with get_engine().connect() as connection:
        name = connection.execute(text("SELECT current_database()")).scalar()
        assert name == "backend_test"
