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


def test_init_db_adds_columns_missing_from_an_older_database(monkeypatch, tmp_path):
    """A database created before `kind` existed must not 500 every query after a deploy."""
    import sqlalchemy

    from app import db

    engine = sqlalchemy.create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as connection:
        connection.execute(
            sqlalchemy.text(
                "CREATE TABLE assignments (id INTEGER PRIMARY KEY, external_uid VARCHAR(256))"
            )
        )
    monkeypatch.setattr(db, "engine", engine)

    db.init_db()

    columns = {c["name"] for c in sqlalchemy.inspect(engine).get_columns("assignments")}
    assert {"kind", "manually_completed", "source"} <= columns
