from __future__ import annotations

from sqlalchemy import inspect, text

from app.db.base import Base
from app.db.session import build_engine
from tests.helpers import downgrade_database, upgrade_database

EXPECTED_TABLES = {
    "activity_summaries",
    "assessment_runs",
    "daily_metrics",
    "dimension_assessments",
    "factor_assessments",
    "health_assessments",
    "health_baselines",
    "health_insights",
    "health_samples",
    "import_batches",
    "scoring_rule_versions",
    "source_assets",
    "sync_state",
    "workouts",
}


def test_upgrade_head_creates_schema_from_empty_db(empty_database_url: str) -> None:
    upgrade_database(empty_database_url)
    engine = build_engine(empty_database_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert "alembic_version" in tables
        assert tables - {"alembic_version"} == EXPECTED_TABLES
        for table_name in EXPECTED_TABLES:
            db_columns = {column["name"] for column in inspector.get_columns(table_name)}
            model_columns = set(Base.metadata.tables[table_name].columns.keys())
            assert db_columns == model_columns, table_name
        with engine.connect() as connection:
            version = connection.execute(text("select version_num from alembic_version")).scalar_one()
        assert version
    finally:
        engine.dispose()


def test_repeated_upgrade_is_idempotent(empty_database_url: str) -> None:
    upgrade_database(empty_database_url)
    upgrade_database(empty_database_url)
    engine = build_engine(empty_database_url)
    try:
        tables = set(inspect(engine).get_table_names())
        assert tables - {"alembic_version"} == EXPECTED_TABLES
        with engine.connect() as connection:
            count = connection.execute(text("select count(*) from alembic_version")).scalar_one()
        assert count == 1
    finally:
        engine.dispose()


def test_downgrade_base_and_upgrade_again(empty_database_url: str) -> None:
    upgrade_database(empty_database_url)
    downgrade_database(empty_database_url)
    engine = build_engine(empty_database_url)
    try:
        remaining = set(inspect(engine).get_table_names())
        assert not (remaining & EXPECTED_TABLES)
    finally:
        engine.dispose()

    upgrade_database(empty_database_url)
    engine = build_engine(empty_database_url)
    try:
        assert set(inspect(engine).get_table_names()) - {"alembic_version"} == EXPECTED_TABLES
    finally:
        engine.dispose()
