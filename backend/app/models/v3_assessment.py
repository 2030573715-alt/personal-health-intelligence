"""V3.0 four-dimension scoring snapshot models.

These tables are additive to the V2 schema. The legacy ``health_assessments``
table remains untouched and is not used by V3 scoring.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import JSON, Boolean, Date, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import CreatedAtMixin


class ScoringRuleVersion(CreatedAtMixin, Base):
    __tablename__ = "scoring_rule_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    rule_version: Mapped[str] = mapped_column(String(80), nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(40), nullable=False)
    config_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    config_path: Mapped[str] = mapped_column(String(500), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    change_summary: Mapped[str | None] = mapped_column(String(1000))


class AssessmentRun(CreatedAtMixin, Base):
    __tablename__ = "assessment_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    evaluation_date: Mapped[date] = mapped_column(Date, nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(40), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(80), nullable=False)
    overall_score: Mapped[float | None] = mapped_column(Float)
    overall_rating: Mapped[str | None] = mapped_column(String(40))
    valid_dimension_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valid_dimension_weight: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    data_coverage: Mapped[float | None] = mapped_column(Float)
    summary_json: Mapped[dict] = mapped_column(JSON, nullable=False)


class DimensionAssessment(CreatedAtMixin, Base):
    __tablename__ = "dimension_assessments"

    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_run_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_runs.id", ondelete="CASCADE"), nullable=False
    )
    dimension_key: Mapped[str] = mapped_column(String(40), nullable=False)
    score: Mapped[float | None] = mapped_column(Float)
    rating: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    dimension_weight: Mapped[float] = mapped_column(Float, nullable=False)
    factor_weight_coverage: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    data_coverage: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    valid_factor_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_factor_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    explanation_json: Mapped[dict] = mapped_column(JSON, nullable=False)


class FactorAssessment(CreatedAtMixin, Base):
    __tablename__ = "factor_assessments"

    id: Mapped[int] = mapped_column(primary_key=True)
    assessment_run_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_runs.id", ondelete="CASCADE"), nullable=False
    )
    dimension_key: Mapped[str] = mapped_column(String(40), nullable=False)
    factor_key: Mapped[str] = mapped_column(String(80), nullable=False)
    score: Mapped[float | None] = mapped_column(Float)
    rating: Mapped[str | None] = mapped_column(String(40))
    current_value: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(40))
    baseline_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    anchors_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    coverage_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    included_in_dimension: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    exclusion_reason: Mapped[str | None] = mapped_column(String(80))
    explanation_code: Mapped[str | None] = mapped_column(String(80))
    rule_version: Mapped[str] = mapped_column(String(80), nullable=False)
    explanation_json: Mapped[dict] = mapped_column(JSON, nullable=False)
