from __future__ import annotations

from pathlib import Path

from sqlalchemy import inspect

from app.db.base import Base

EXPECTED_INDEXES = {
    "activity_summaries": {
        "ix_activity_summaries_local_date",
        "ix_activity_summaries_import_batch_id",
    },
    "daily_metrics": {"ix_daily_metrics_metric_local_date"},
    "health_assessments": {
        "ix_health_assessments_dimension_period_end",
        "ix_health_assessments_metric_period_end",
    },
    "health_baselines": {"ix_health_baselines_metric_window_end"},
    "health_insights": {
        "ix_health_insights_assessment_id",
        "ix_health_insights_metric_period_end",
        "ix_health_insights_status_generated_at",
    },
    "health_samples": {
        "ix_health_samples_import_batch_id",
        "ix_health_samples_local_date_type",
        "ix_health_samples_type_start",
    },
    "import_batches": {
        "ix_import_batches_file_sha256",
        "ix_import_batches_started_at",
        "ix_import_batches_status",
    },
    "source_assets": {
        "ix_source_assets_asset_type",
        "ix_source_assets_import_batch_id",
    },
    "sync_state": set(),
    "workouts": {"ix_workouts_import_batch_id", "ix_workouts_type_start"},
}

EXPECTED_UNIQUES = {
    "activity_summaries": {"uq_activity_summaries_source_hash"},
    "daily_metrics": {"uq_daily_metrics_date_metric"},
    "health_baselines": {"uq_health_baselines_metric_window_version"},
    "health_samples": {"uq_health_samples_source_hash"},
    "source_assets": {"uq_source_assets_file_sha256"},
    "sync_state": {"uq_sync_state_source_type"},
    "workouts": {"uq_workouts_source_hash"},
}


def test_all_model_tables_are_present_in_database(db_engine) -> None:
    inspector = inspect(db_engine)
    tables = set(inspector.get_table_names()) - {"alembic_version"}
    assert tables == set(Base.metadata.tables.keys())
    for table_name, table in Base.metadata.tables.items():
        assert {column["name"] for column in inspector.get_columns(table_name)} == set(
            table.columns.keys()
        )
        assert {index["name"] for index in inspector.get_indexes(table_name)} == set(
            EXPECTED_INDEXES.get(table_name, set())
        )
        assert {constraint["name"] for constraint in inspector.get_unique_constraints(table_name)} == set(
            EXPECTED_UNIQUES.get(table_name, set())
        )


def test_sample_query_index_key_columns(db_engine) -> None:
    inspector = inspect(db_engine)
    index_columns = {
        index["name"]: tuple(index["column_names"])
        for index in inspector.get_indexes("health_samples")
    }
    assert index_columns["ix_health_samples_type_start"] == ("sample_type", "start_time_utc")
    assert index_columns["ix_health_samples_local_date_type"] == ("local_date", "sample_type")


def test_schema_doc_lists_every_table_and_column() -> None:
    doc = Path(__file__).resolve().parents[2] / "docs" / "data-model" / "schema.md"
    text = doc.read_text(encoding="utf-8")
    sections = text.split("### `")[1:]
    documented = {}
    for section in sections:
        table_name, rest = section.split("`", 1)
        documented[table_name] = rest
    assert set(documented) == set(Base.metadata.tables)
    for table in Base.metadata.tables.values():
        for column in table.columns:
            assert f"| `{column.name}` |" in documented[table.name], (table.name, column.name)
        for index in table.indexes:
            assert f"`{index.name}`" in documented[table.name]
