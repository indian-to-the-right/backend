import pytest

from config import Settings


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_render_database_url_uses_psycopg(scheme: str):
    settings = Settings(database_url=f"{scheme}://user:pass@host/db")

    assert settings.database_url == "postgresql+psycopg://user:pass@host/db"
