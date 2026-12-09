from __future__ import annotations

from datetime import date, datetime, timezone
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160))
    password_hash: Mapped[str] = mapped_column(String(512))
    role: Mapped[str] = mapped_column(String(32), index=True, default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    login_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    forecast_runs: Mapped[list["ForecastRun"]] = relationship(back_populates="user")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    report_jobs: Mapped[list["ReportJob"]] = relationship(back_populates="user")
    patient_profile: Mapped["PatientProfile | None"] = relationship(back_populates="user", cascade="all, delete-orphan", uselist=False)
    appointments: Mapped[list["Appointment"]] = relationship(back_populates="patient", cascade="all, delete-orphan", foreign_keys="Appointment.patient_id")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    user: Mapped[User] = relationship(back_populates="refresh_tokens")


class Dataset(Base):
    __tablename__ = "datasets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    source: Mapped[str] = mapped_column(String(255))
    state: Mapped[str] = mapped_column(String(8), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    observation_count: Mapped[int] = mapped_column(Integer, default=0)
    source_records: Mapped[int] = mapped_column(Integer, default=0)
    state_count: Mapped[int] = mapped_column(Integer, default=1)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    uploaded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    observations: Mapped[list["DailyObservation"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")


class DailyObservation(Base):
    __tablename__ = "daily_observations"
    __table_args__ = (UniqueConstraint("dataset_id", "state", "observed_on", name="uq_dataset_state_date"),
                      Index("ix_observation_dataset_date", "dataset_id", "observed_on"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    state: Mapped[str] = mapped_column(String(8), index=True)
    observed_on: Mapped[date] = mapped_column(Date, index=True)
    adult_icu_utilization: Mapped[float] = mapped_column(Float)
    utilization_coverage: Mapped[float | None] = mapped_column(Float, nullable=True)
    critical_staffing_shortage_yes: Mapped[float | None] = mapped_column(Float, nullable=True)
    previous_day_admission_adult_covid_confirmed: Mapped[float | None] = mapped_column(Float, nullable=True)
    staffed_icu_adult_patients_confirmed_covid: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_staffed_adult_icu_beds: Mapped[float | None] = mapped_column(Float, nullable=True)
    inpatient_beds_used_covid: Mapped[float | None] = mapped_column(Float, nullable=True)
    inpatient_beds_used: Mapped[float | None] = mapped_column(Float, nullable=True)
    inpatient_beds: Mapped[float | None] = mapped_column(Float, nullable=True)
    dataset: Mapped[Dataset] = relationship(back_populates="observations")


class ModelRegistry(Base):
    __tablename__ = "model_registry"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    family: Mapped[str] = mapped_column(String(80))
    version: Mapped[str] = mapped_column(String(80), default="default")
    is_selected: Mapped[bool] = mapped_column(Boolean, default=False)
    cv_mae_pp: Mapped[float | None] = mapped_column(Float, nullable=True)
    cv_std_pp: Mapped[float | None] = mapped_column(Float, nullable=True)
    cv_rmse_pp: Mapped[float | None] = mapped_column(Float, nullable=True)
    cv_r2: Mapped[float | None] = mapped_column(Float, nullable=True)
    test_mae_pp: Mapped[float | None] = mapped_column(Float, nullable=True)
    test_rmse_pp: Mapped[float | None] = mapped_column(Float, nullable=True)
    test_r2: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    artifact_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    test_metrics_json: Mapped[str] = mapped_column(Text, default="{}")
    forecast_runs: Mapped[list["ForecastRun"]] = relationship(back_populates="model")
    backtests: Mapped[list["BacktestPrediction"]] = relationship(back_populates="model", cascade="all, delete-orphan")


class BacktestPrediction(Base):
    __tablename__ = "backtest_predictions"
    __table_args__ = (UniqueConstraint("model_id", "origin_date", name="uq_model_backtest_origin"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("model_registry.id", ondelete="CASCADE"), index=True)
    origin_date: Mapped[date] = mapped_column(Date, index=True)
    target_date: Mapped[date] = mapped_column(Date, index=True)
    actual_utilization: Mapped[float] = mapped_column(Float)
    predicted_utilization: Mapped[float] = mapped_column(Float)
    naive_utilization: Mapped[float] = mapped_column(Float)
    absolute_error_pp: Mapped[float] = mapped_column(Float)
    model: Mapped[ModelRegistry] = relationship(back_populates="backtests")


class ForecastRun(Base):
    __tablename__ = "forecast_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("model_registry.id"), index=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), index=True)
    origin_date: Mapped[date] = mapped_column(Date, index=True)
    target_date: Mapped[date] = mapped_column(Date, index=True)
    ridge_prediction: Mapped[float] = mapped_column(Float)
    naive_prediction: Mapped[float] = mapped_column(Float)
    actual_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    staffed_beds: Mapped[float | None] = mapped_column(Float, nullable=True)
    planning_band: Mapped[str] = mapped_column(String(100), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    user: Mapped[User | None] = relationship(back_populates="forecast_runs")
    model: Mapped[ModelRegistry] = relationship(back_populates="forecast_runs")


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(180))
    message: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(40), default="info")
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    user: Mapped[User] = relationship(back_populates="notifications")


class ReportJob(Base):
    __tablename__ = "report_jobs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(30), default="queued", index=True)
    report_type: Mapped[str] = mapped_column(String(80), default="forecast_history")
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    report_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    user: Mapped[User | None] = relationship(back_populates="report_jobs")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(120), index=True)
    entity_type: Mapped[str] = mapped_column(String(80))
    entity_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    details: Mapped[str] = mapped_column(Text, default="{}")
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class AlertSettings(Base):
    """Shared hospital-level occupancy thresholds used by the alert engine."""

    __tablename__ = "alert_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    warning_pct: Mapped[float] = mapped_column(Float, default=70.0)
    critical_pct: Mapped[float] = mapped_column(Float, default=85.0)
    high_risk_pct: Mapped[float] = mapped_column(Float, default=95.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class OccupancyAlert(Base):
    """A shared, auditable warning generated from a saved +7-day forecast."""

    __tablename__ = "occupancy_alerts"
    __table_args__ = (
        UniqueConstraint("dataset_id", "forecast_origin", "target_date", name="uq_occupancy_alert_forecast"),
        Index("ix_occupancy_alert_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"), index=True)
    forecast_origin: Mapped[date] = mapped_column(Date, index=True)
    target_date: Mapped[date] = mapped_column(Date, index=True)
    predicted_utilization: Mapped[float] = mapped_column(Float)
    threshold_pct: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(24), index=True)
    status: Mapped[str] = mapped_column(String(24), default="open", index=True)
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)



class Doctor(Base):
    __tablename__ = "doctors"
    __table_args__ = (UniqueConstraint("name", "department", name="uq_doctor_name_department"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    department: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    specialty: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    appointments: Mapped[list["Appointment"]] = relationship(back_populates="doctor")


class PatientProfile(Base):
    __tablename__ = "patient_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    emergency_contact: Mapped[str | None] = mapped_column(String(180), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    user: Mapped[User] = relationship(back_populates="patient_profile")


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        Index(
            "uq_appointments_active_doctor_slot",
            "doctor_id", "appointment_date", "appointment_time",
            unique=True,
            postgresql_where=text("status <> 'Cancelled'"),
            sqlite_where=text("status <> 'Cancelled'"),
        ),
        Index("ix_appointments_patient_date", "patient_id", "appointment_date"),
        Index("ix_appointments_date_status", "appointment_date", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctors.id", ondelete="RESTRICT"), index=True, nullable=False)
    booking_source: Mapped[str] = mapped_column(String(20), nullable=False, default="online", server_default="online", index=True)
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    appointment_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    appointment_time: Mapped[str] = mapped_column(String(8), nullable=False)
    appointment_type: Mapped[str] = mapped_column(String(80), nullable=False, default="In-person consultation")
    reason: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="Pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    patient: Mapped[User] = relationship(back_populates="appointments", foreign_keys=[patient_id])
    doctor: Mapped[Doctor] = relationship(back_populates="appointments")
    created_by: Mapped[User | None] = relationship(foreign_keys=[created_by_user_id])
