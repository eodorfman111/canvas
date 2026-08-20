from app.db import normalize_database_url


def test_sqlite_url_untouched():
    assert normalize_database_url("sqlite:///./x.db") == "sqlite:///./x.db"


def test_heroku_style_scheme_is_upgraded():
    assert normalize_database_url("postgres://u:p@host/db") == "postgresql+psycopg://u:p@host/db"


def test_driver_is_pinned():
    url = "postgresql://u:p@host/db?sslmode=require"
    assert normalize_database_url(url) == "postgresql+psycopg://u:p@host/db?sslmode=require"


def test_explicit_driver_is_preserved():
    url = "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url(url) == url
