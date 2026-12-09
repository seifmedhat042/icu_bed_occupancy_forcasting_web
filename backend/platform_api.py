from __future__ import annotations

import asyncio
import csv
import hashlib
import io
import json
import os
import secrets
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import jwt
import numpy as np
import pandas as pd
from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, File, HTTPException, Query, Request, Response, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import and_, desc, func, or_, select, update
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from .database import get_db, SessionLocal
from .models import (AlertSettings, AuditLog, BacktestPrediction, DailyObservation, Dataset, ForecastRun,
                     ModelRegistry, Notification, OccupancyAlert, RefreshToken, ReportJob, User, Doctor, PatientProfile, Appointment, utcnow)
from .security import (ACCESS_MINUTES, SECRET_KEY, create_access_token, decode_access_token,
                       hash_password, hash_refresh_token, new_refresh_token, token_expiry,
                       verify_password)

API = APIRouter(prefix="/api/v1")
STORAGE_ROOT = Path(os.getenv("PERSISTENT_STORAGE_DIR", "/tmp/icu-capacity" if os.getenv("VERCEL") else str(Path(__file__).resolve().parent / "persisted")))
REPORT_DIR = STORAGE_ROOT / "generated_reports"
UPLOAD_DIR = STORAGE_ROOT / "uploads"
REPORT_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true" if os.getenv("VERCEL") else "false").lower() == "true"


class LoginBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class RegisterBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=10, max_length=128)
    phone: str | None = Field(default=None, max_length=40)
    date_of_birth: date | None = None
    emergency_contact: str | None = Field(default=None, max_length=180)


class UserCreateBody(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=10, max_length=128)
    role: str = Field(pattern="^(super_admin|staff|user|reception)$")


class UserRoleUpdateBody(BaseModel):
    role: str = Field(pattern="^(super_admin|staff|user|reception)$")


class PatientProfileUpdateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    date_of_birth: date | None = None
    emergency_contact: str | None = Field(default=None, max_length=180)


class AppointmentCreateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    doctor_id: int = Field(gt=0)
    appointment_date: date
    appointment_time: str = Field(pattern=r"^(0[1-9]|1[0-2]):(00|30) (AM|PM)$")
    appointment_type: str = Field(default="In-person consultation", pattern="^(In-person consultation|Follow-up visit|Diagnostic consultation)$")
    reason: str = Field(default="", max_length=500)


class ReceptionAppointmentCreateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    patient_id: int | None = Field(default=None, gt=0)
    patient_full_name: str | None = Field(default=None, min_length=2, max_length=160)
    patient_phone: str | None = Field(default=None, min_length=7, max_length=40)
    patient_email: EmailStr | None = None
    patient_date_of_birth: date | None = None
    patient_emergency_contact: str | None = Field(default=None, max_length=180)
    doctor_id: int = Field(gt=0)
    appointment_date: date
    appointment_time: str = Field(pattern=r"^(0[1-9]|1[0-2]):(00|30) (AM|PM)$")
    appointment_type: str = Field(default="In-person consultation", pattern="^(In-person consultation|Follow-up visit|Diagnostic consultation)$")
    reason: str = Field(default="", max_length=500)


class AppointmentUpdateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    appointment_date: date | None = None
    appointment_time: str | None = Field(default=None, pattern=r"^(0[1-9]|1[0-2]):(00|30) (AM|PM)$")
    status: str | None = Field(default=None, pattern="^(Cancelled)$")


class AppointmentStatusBody(BaseModel):
    status: str = Field(pattern="^(Pending|Confirmed|Cancelled|Completed)$")


class AdminPasswordResetBody(BaseModel):
    new_password: str = Field(min_length=10, max_length=128)


class ForecastBody(BaseModel):
    origin_date: date


class AlertSettingsBody(BaseModel):
    warning_pct: float = Field(ge=0, le=100)
    critical_pct: float = Field(ge=0, le=100)
    high_risk_pct: float = Field(ge=0, le=100)


class ScenarioBody(BaseModel):
    origin_date: date
    admissions_change_pct: float = Field(default=0, ge=-100, le=500)
    staffed_beds_baseline: float | None = Field(default=None, gt=0, le=100000)
    staffed_beds_scenario: float | None = Field(default=None, gt=0, le=100000)
    average_los_change_pct: float = Field(default=0, ge=-90, le=500)
    discharges_change_pct: float = Field(default=0, ge=-90, le=500)


class PasswordChangeBody(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10, max_length=128)


class ConnectionManager:
    def __init__(self) -> None:
        self.connections: dict[int, set[WebSocket]] = {}

    async def connect(self, user_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self.connections.setdefault(user_id, set()).add(websocket)

    def disconnect(self, user_id: int, websocket: WebSocket) -> None:
        self.connections.get(user_id, set()).discard(websocket)

    async def send_user(self, user_id: int, payload: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for socket in self.connections.get(user_id, set()):
            try:
                await socket.send_json(payload)
            except Exception:
                dead.append(socket)
        for socket in dead:
            self.disconnect(user_id, socket)

    async def send_user_sync_compatible(self, user_id: int, payload: dict[str, Any]) -> None:
        await self.send_user(user_id, payload)


manager = ConnectionManager()


def _audit(db: Session, user_id: int | None, action: str, entity_type: str,
           entity_id: str | None = None, details: dict[str, Any] | None = None,
           ip: str | None = None) -> None:
    db.add(AuditLog(user_id=user_id, action=action, entity_type=entity_type,
                    entity_id=entity_id, details=json.dumps(details or {}, default=str), ip_address=ip))


def _cookie_options() -> dict[str, Any]:
    return {"httponly": True, "secure": COOKIE_SECURE, "samesite": "lax", "path": "/"}


def _set_auth_cookies(response: Response, access: str, refresh: str) -> None:
    response.set_cookie("icu_access", access, max_age=ACCESS_MINUTES * 60, **_cookie_options())
    response.set_cookie("icu_refresh", refresh, max_age=7 * 24 * 60 * 60, **_cookie_options())


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("icu_access", path="/")
    response.delete_cookie("icu_refresh", path="/")


def authenticated_user(request: Request, db: Session = Depends(get_db),
                       icu_access: str | None = Cookie(default=None)) -> User:
    token = icu_access
    if not token:
        auth = request.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            token = auth.split(" ", 1)[1]
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required.")
    try:
        payload = decode_access_token(token)
        if payload.get("type") != "access":
            raise ValueError("Wrong token type")
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Account is unavailable.")
    try:
        token_version = int(payload.get("ver", 0))
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
    if token_version != int(user.token_version or 0):
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
    return user


def current_user(user: User = Depends(authenticated_user)) -> User:
    if user.role not in {"super_admin", "staff", "user"}:
        raise HTTPException(status_code=403, detail="This workspace is not available to your account role.")
    return user


def require_roles(*roles: str):
    def checker(user: User = Depends(authenticated_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Your account role cannot perform this action.")
        return user
    return checker


def add_notification(db: Session, user_id: int, title: str, message: str, kind: str = "info") -> Notification:
    item = Notification(user_id=user_id, title=title, message=message, kind=kind)
    db.add(item)
    db.flush()
    return item


def notification_payload(item: Notification) -> dict[str, Any]:
    return {"id": item.id, "title": item.title, "message": item.message, "kind": item.kind,
            "is_read": item.is_read, "created_at": item.created_at.isoformat()}


def _feature_row(db: Session, observation: DailyObservation, dataset: Dataset, feature_columns: list[str]) -> pd.DataFrame:
    def exact_lag(days: int) -> float | None:
        lag_day = observation.observed_on - timedelta(days=days)
        previous = db.scalar(select(DailyObservation).where(
            DailyObservation.dataset_id == dataset.id,
            DailyObservation.state == observation.state,
            DailyObservation.observed_on == lag_day,
        ))
        return previous.adult_icu_utilization if previous else np.nan

    weekday = observation.observed_on.weekday()
    values: dict[str, Any] = {
        "critical_staffing_shortage_today_yes": observation.critical_staffing_shortage_yes,
        "previous_day_admission_adult_covid_confirmed": observation.previous_day_admission_adult_covid_confirmed,
        "staffed_icu_adult_patients_confirmed_covid": observation.staffed_icu_adult_patients_confirmed_covid,
        "total_staffed_adult_icu_beds": observation.total_staffed_adult_icu_beds,
        "inpatient_beds_used_covid": observation.inpatient_beds_used_covid,
        "inpatient_beds_used": observation.inpatient_beds_used,
        "inpatient_beds": observation.inpatient_beds,
        "adult_icu_bed_utilization_coverage": observation.utilization_coverage,
        "icu_utilization_at_origin": observation.adult_icu_utilization,
        "month": observation.observed_on.month,
        "day_of_week": weekday,
        "day_of_year": observation.observed_on.timetuple().tm_yday,
        "is_weekend": int(weekday >= 5),
        "adult_covid_icu_patients_per_staffed_bed": (
            observation.staffed_icu_adult_patients_confirmed_covid / observation.total_staffed_adult_icu_beds
            if observation.staffed_icu_adult_patients_confirmed_covid is not None and observation.total_staffed_adult_icu_beds
            else np.nan
        ),
        "overall_inpatient_bed_occupancy_ratio": (
            observation.inpatient_beds_used / observation.inpatient_beds
            if observation.inpatient_beds_used is not None and observation.inpatient_beds
            else np.nan
        ),
        "icu_utilization_lag_1d": exact_lag(1),
        "icu_utilization_lag_7d": exact_lag(7),
        "icu_utilization_lag_14d": exact_lag(14),
    }
    return pd.DataFrame([{name: values.get(name, np.nan) for name in feature_columns}])


def _planning_band(rate: float) -> str:
    if rate < 0.85: return "Within example planning band"
    if rate < 0.90: return "Potentially elevated pressure"
    if rate < 0.95: return "Investigate possible capacity pressure"
    return "High modeled capacity pressure"


def _forecast_from_db(db: Session, origin: date, model, model_meta: dict[str, Any]) -> dict[str, Any]:
    dataset = db.scalar(select(Dataset).where(Dataset.state == model_meta.get("selected_state", "TX"),
                                                Dataset.name == "HHS Texas daily ICU series"))
    if not dataset:
        dataset = db.scalar(select(Dataset).where(Dataset.state == model_meta.get("selected_state", "TX")).order_by(Dataset.id))
    if not dataset:
        raise HTTPException(status_code=503, detail="No dataset is seeded. Run the database seed command.")
    min_date = date.fromisoformat(model_meta["test_period"].split(" to ")[0])
    max_date = dataset.end_date
    if origin < min_date or origin > max_date:
        raise HTTPException(status_code=422, detail=f"Choose a forecast origin from {min_date.isoformat()} to {max_date.isoformat()}.")
    observation = db.scalar(select(DailyObservation).where(
        DailyObservation.dataset_id == dataset.id,
        DailyObservation.state == dataset.state,
        DailyObservation.observed_on == origin,
    ))
    if not observation:
        raise HTTPException(status_code=404, detail="No observation exists for the selected date.")
    features = _feature_row(db, observation, dataset, model_meta["feature_columns"])
    prediction = float(np.asarray(model.predict(features), dtype=float).reshape(-1)[0])
    target_date = origin + timedelta(days=int(model_meta.get("forecast_horizon_days", 7)))
    actual_row = db.scalar(select(DailyObservation).where(
        DailyObservation.dataset_id == dataset.id,
        DailyObservation.state == dataset.state,
        DailyObservation.observed_on == target_date,
    ))
    actual = float(actual_row.adult_icu_utilization) if actual_row else None
    beds = observation.total_staffed_adult_icu_beds
    naive = float(observation.adult_icu_utilization)
    return {
        "origin_date": origin.isoformat(), "target_date": target_date.isoformat(),
        "horizon_days": int(model_meta.get("forecast_horizon_days", 7)),
        "model": "Ridge Regression (default)", "prediction": prediction, "prediction_pct": prediction * 100,
        "naive_prediction": naive, "naive_prediction_pct": naive * 100,
        "origin_utilization": naive, "origin_utilization_pct": naive * 100,
        "actual": actual, "actual_pct": actual * 100 if actual is not None else None,
        "absolute_error_pp": abs(actual - prediction) * 100 if actual is not None else None,
        "naive_absolute_error_pp": abs(actual - naive) * 100 if actual is not None else None,
        "staffed_beds_at_origin": beds,
        "illustrative_occupied_beds": prediction * beds if beds is not None else None,
        "coverage_hospitals": observation.utilization_coverage,
        "planning_band": _planning_band(prediction), "is_historical_replay": actual is not None,
        "source_last_observation_date": max_date.isoformat() if max_date else None,
        "note": "Historical backtest replay; observed target is available." if actual is not None else "The +7-day target is outside the archived data.",
        "clinical_warning": "Example planning bands only. Not a validated clinical alert or bed-allocation instruction.",
        "dataset_id": dataset.id,
    }


@API.post("/auth/login")
def login(payload: LoginBody, response: Response, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(func.lower(User.email) == payload.email.lower()))
    if not user or not verify_password(payload.password, user.password_hash) or not user.is_active or not user.login_enabled:
        _audit(db, user.id if user else None, "login_failed", "user", str(user.id) if user else None, ip=request.client.host if request.client else None)
        db.commit()
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    refresh = new_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=hash_refresh_token(refresh), expires_at=token_expiry()))
    _audit(db, user.id, "login", "user", str(user.id), ip=request.client.host if request.client else None)
    db.commit()
    access = create_access_token(user.id, user.role, user.token_version)
    _set_auth_cookies(response, access, refresh)
    return {"user": user_payload(user), "message": "Signed in successfully."}


def user_payload(user: User) -> dict[str, Any]:
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role}


@API.post("/auth/register", status_code=201)
def register(payload: RegisterBody, response: Response, request: Request, db: Session = Depends(get_db)):
    existing = db.scalar(select(User).where(func.lower(User.email) == payload.email.lower()))
    if existing:
        raise HTTPException(status_code=409, detail="Email already exists.")
    user = User(email=payload.email.lower(), full_name=payload.full_name.strip(),
                password_hash=hash_password(payload.password), role="patient", is_active=True)
    db.add(user)
    db.flush()
    db.add(PatientProfile(user_id=user.id, phone=payload.phone, date_of_birth=payload.date_of_birth,
                          emergency_contact=payload.emergency_contact))
    refresh = new_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=hash_refresh_token(refresh), expires_at=token_expiry()))
    _audit(db, user.id, "self_registered", "user", str(user.id),
           {"role": "patient"}, request.client.host if request.client else None)
    db.commit()
    _set_auth_cookies(response, create_access_token(user.id, user.role, user.token_version), refresh)
    return {"user": user_payload(user), "message": "Account created successfully."}


@API.post("/auth/refresh")
def refresh_session(response: Response, icu_refresh: str | None = Cookie(default=None), db: Session = Depends(get_db)):
    if not icu_refresh:
        raise HTTPException(status_code=401, detail="Refresh session is missing.")
    token_hash = hash_refresh_token(icu_refresh)
    record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    now = utcnow()
    expiry = record.expires_at if record else None
    if expiry and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if not record or record.revoked_at or not expiry or expiry <= now or not record.user.is_active:
        _clear_auth_cookies(response)
        raise HTTPException(status_code=401, detail="Refresh session expired. Sign in again.")
    record.revoked_at = now
    replacement = new_refresh_token()
    db.add(RefreshToken(user_id=record.user_id, token_hash=hash_refresh_token(replacement), expires_at=token_expiry()))
    access = create_access_token(record.user.id, record.user.role, record.user.token_version)
    db.commit()
    _set_auth_cookies(response, access, replacement)
    return {"user": user_payload(record.user), "message": "Session renewed."}


@API.post("/auth/logout")
def logout(response: Response, icu_refresh: str | None = Cookie(default=None), user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if icu_refresh:
        record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(icu_refresh)))
        if record and not record.revoked_at:
            record.revoked_at = utcnow()
    _audit(db, user.id, "logout", "user", str(user.id))
    db.commit()
    _clear_auth_cookies(response)
    return {"message": "Signed out."}


@API.get("/auth/me")
def me(user: User = Depends(authenticated_user)):
    return {"user": user_payload(user)}


@API.post("/auth/change-password")
def change_password(payload: PasswordChangeBody, user: User = Depends(authenticated_user), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    user.password_hash = hash_password(payload.new_password)
    for token in user.refresh_tokens:
        token.revoked_at = utcnow()
    _audit(db, user.id, "password_changed", "user", str(user.id))
    db.commit()
    return {"message": "Password updated. Please sign in again on other devices."}


@API.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(select(func.count(User.id))).scalar_one()
        return {"status": "ok", "database": "connected", "api_version": "v1"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database health check failed.") from exc




DEFAULT_ALERT_SETTINGS = {
    "warning_pct": 70.0,
    "critical_pct": 85.0,
    "high_risk_pct": 95.0,
}


def _alert_settings_payload(settings: AlertSettings | None) -> dict[str, Any]:
    if settings is None:
        return dict(DEFAULT_ALERT_SETTINGS)
    return {
        "warning_pct": float(settings.warning_pct),
        "critical_pct": float(settings.critical_pct),
        "high_risk_pct": float(settings.high_risk_pct),
        "updated_at": settings.updated_at.isoformat() if settings.updated_at else None,
    }


def _alert_severity(utilization: float, settings: AlertSettings | dict[str, Any]) -> str:
    """Return a configurable operational severity; input utilization is a 0-1 ratio."""
    values = _alert_settings_payload(settings) if isinstance(settings, AlertSettings) else settings
    percentage = float(utilization) * 100.0
    # The highest band is strictly above its configured threshold, matching the
    # documented example in which 85–95% is Critical and >95% is High Risk.
    if percentage > float(values["high_risk_pct"]):
        return "High Risk"
    if percentage >= float(values["critical_pct"]):
        return "Critical"
    if percentage >= float(values["warning_pct"]):
        return "Warning"
    return "Normal"


def _alert_payload(item: OccupancyAlert) -> dict[str, Any]:
    return {
        "id": item.id,
        "forecast_origin": item.forecast_origin.isoformat(),
        "target_date": item.target_date.isoformat(),
        "predicted_utilization_pct": round(item.predicted_utilization * 100, 2),
        "threshold_pct": item.threshold_pct,
        "severity": item.severity,
        "status": item.status,
        "message": item.message,
        "created_at": item.created_at.isoformat() if item.created_at else None,
        "acknowledged_at": item.acknowledged_at.isoformat() if item.acknowledged_at else None,
        "resolved_at": item.resolved_at.isoformat() if item.resolved_at else None,
    }


def _record_occupancy_alert(
    db: Session,
    user_id: int,
    dataset_id: int,
    origin_date: date,
    target_date: date,
    predicted_utilization: float,
) -> tuple[OccupancyAlert | None, Notification | None]:
    settings = db.get(AlertSettings, 1)
    values = _alert_settings_payload(settings)
    severity = _alert_severity(predicted_utilization, values)
    alert = db.scalar(select(OccupancyAlert).where(
        OccupancyAlert.dataset_id == dataset_id,
        OccupancyAlert.forecast_origin == origin_date,
        OccupancyAlert.target_date == target_date,
    ))
    if severity == "Normal":
        if alert is None:
            return None, None
        # Preserve the history row but stop showing a stale active warning
        # when a refreshed forecast falls back below the configured threshold.
        alert.predicted_utilization = float(predicted_utilization)
        alert.threshold_pct = float(values["warning_pct"])
        alert.severity = "Normal"
        alert.status = "resolved"
        alert.resolved_at = alert.resolved_at or utcnow()
        alert.message = (
            f"Forecast occupancy is now {predicted_utilization * 100:.1f}% on "
            f"{target_date.isoformat()}, below the configured warning threshold "
            f"of {values['warning_pct']:.1f}%."
        )
        db.flush()
        return alert, None

    threshold_pct = float(values["high_risk_pct"] if severity == "High Risk"
                          else values["critical_pct"] if severity == "Critical"
                          else values["warning_pct"])
    message = (
        f"{severity} Occupancy Risk: ICU occupancy is forecast at "
        f"{predicted_utilization * 100:.1f}% on {target_date.isoformat()} "
        f"(the model's +7-day forecast target). Review capacity and staffing plans."
    )
    is_new = alert is None
    if is_new:
        alert = OccupancyAlert(
            dataset_id=dataset_id,
            forecast_origin=origin_date,
            target_date=target_date,
            predicted_utilization=float(predicted_utilization),
            threshold_pct=threshold_pct,
            severity=severity,
            status="open",
            message=message,
        )
        db.add(alert)
    else:
        previous_severity = alert.severity
        alert.predicted_utilization = float(predicted_utilization)
        alert.threshold_pct = threshold_pct
        alert.severity = severity
        alert.message = message
        # Re-open only when the situation becomes more severe after an earlier
        # acknowledgement/resolution; otherwise preserve the staff workflow.
        rank = {"Normal": 0, "Warning": 1, "Critical": 2, "High Risk": 3}
        if rank.get(severity, 0) > rank.get(previous_severity, 0):
            alert.status = "open"
            alert.acknowledged_at = None
            alert.resolved_at = None
    db.flush()
    note = None
    if is_new:
        note = add_notification(db, user_id, f"{severity} occupancy warning", message, "warning")
    return alert, note


def _settings_are_ordered(payload: AlertSettingsBody) -> bool:
    return 0 <= payload.warning_pct < payload.critical_pct < payload.high_risk_pct <= 100


def _latest_archive_forecast(db: Session) -> tuple[dict[str, Any], Dataset]:
    from . import main as main_module
    dataset = db.scalar(select(Dataset).where(Dataset.state == "TX").order_by(Dataset.id))
    if not dataset or not dataset.end_date:
        raise HTTPException(status_code=503, detail="No Texas dataset is available.")
    model_row = db.scalar(select(ModelRegistry).where(ModelRegistry.is_selected.is_(True)))
    if not model_row:
        raise HTTPException(status_code=503, detail="The selected forecast model is not registered.")
    meta = json.loads(model_row.metadata_json or "{}")
    forecast = _forecast_from_db(db, dataset.end_date, main_module.MODEL, meta)
    return forecast, dataset


@API.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(current_user)):
    dataset = db.scalar(select(Dataset).where(Dataset.state == "TX").order_by(Dataset.id))
    if not dataset:
        raise HTTPException(status_code=503, detail="Dataset not seeded.")
    obs = db.scalars(select(DailyObservation).where(DailyObservation.dataset_id == dataset.id).order_by(DailyObservation.observed_on)).all()
    history = [{
        "date": o.observed_on.isoformat(),
        "utilization_pct": o.adult_icu_utilization * 100,
        "coverage": o.utilization_coverage,
        "staffed_beds": o.total_staffed_adult_icu_beds,
        "covid_icu_patients": o.staffed_icu_adult_patients_confirmed_covid,
        "inpatient_beds_used": o.inpatient_beds_used,
    } for o in obs]
    backtests = db.scalars(select(BacktestPrediction).order_by(BacktestPrediction.target_date)).all()
    test_rows = [{"origin_date": b.origin_date.isoformat(), "target_date": b.target_date.isoformat(),
                  "actual_pct": b.actual_utilization * 100, "ridge_pct": b.predicted_utilization * 100,
                  "naive_pct": b.naive_utilization * 100, "abs_error_pp": b.absolute_error_pp} for b in backtests]
    registered = db.scalars(select(ModelRegistry).order_by(ModelRegistry.id)).all()
    comparison = [{"model": m.name, "family": m.family, "version": m.version, "cv_mae_pp": m.cv_mae_pp,
                   "cv_std_pp": m.cv_std_pp, "cv_rmse_pp": m.cv_rmse_pp, "cv_r2": m.cv_r2} for m in registered]
    validation = [{"model": m.name, "cv_mae_pp": m.cv_mae_pp, "cv_std_pp": m.cv_std_pp,
                   "cv_rmse_pp": m.cv_rmse_pp, "cv_r2": m.cv_r2, "is_reference": "naive" in m.name.lower()}
                  for m in registered if m.cv_mae_pp is not None]
    from . import main as main_module
    selected_model = db.scalar(select(ModelRegistry).where(ModelRegistry.is_selected.is_(True)))
    if not selected_model:
        raise HTTPException(status_code=503, detail="Model registry is not seeded.")
    meta = json.loads(selected_model.metadata_json or "{}")
    metrics = json.loads(selected_model.test_metrics_json or "{}")
    weights = main_module.ridge_feature_weights()
    test_start = date.fromisoformat(meta["test_period"].split(" to ")[0])
    return {
        "overview": {"project": meta["project"], "state": "TX", "raw_rows": dataset.source_records,
                     "states": dataset.state_count, "texas_observations": len(obs),
                     "start_date": dataset.start_date.isoformat(), "last_observation_date": dataset.end_date.isoformat(),
                     "test_start_date": test_start.isoformat(), "forecast_horizon_days": 7,
                     "test_samples": len(backtests), "model_name": meta["selected_algorithm"], "model_version": meta["selected_version"]},
        "metrics": metrics,
        "cv": {"ridge_mae_pp": meta["selected_cv_mae"] * 100, "ridge_std_pp": meta["selected_cv_std_mae"] * 100,
               "naive_mae_pp": meta["naive_reference_cv_mae"] * 100, "method": meta["cv_strategy"],
               "train_period": meta["train_period"], "test_period": meta["test_period"]},
        "history": history, "test_predictions": test_rows, "model_comparison": comparison,
        "validation_benchmark": validation, "feature_weights": weights,
        "threshold_audit": {"threshold_pct": metrics["alert_threshold"] * 100,
                            "recall": metrics["threshold_recall"], "false_alert_rate": metrics["false_alert_rate"]},
        "disclaimer": meta["academic_disclaimer"], "signed_in_as": user_payload(user),
    }


@API.get("/forecast/latest")
def latest_forecast(db: Session = Depends(get_db), user: User = Depends(current_user)):
    from . import main as main_module
    dataset = db.scalar(select(Dataset).where(Dataset.state == "TX").order_by(Dataset.id))
    if not dataset or not dataset.end_date:
        raise HTTPException(status_code=503, detail="No Texas dataset available.")
    model_row = db.scalar(select(ModelRegistry).where(ModelRegistry.is_selected.is_(True)))
    meta = json.loads(model_row.metadata_json or "{}") if model_row else {}
    return _forecast_from_db(db, dataset.end_date, main_module.MODEL, meta)


@API.post("/forecast")
async def create_forecast(payload: ForecastBody, request: Request, background_tasks: BackgroundTasks,
                          user: User = Depends(current_user), db: Session = Depends(get_db)):
    from . import main as main_module
    model_row = db.scalar(select(ModelRegistry).where(ModelRegistry.is_selected.is_(True)))
    meta = json.loads(model_row.metadata_json or "{}") if model_row else {}
    result = _forecast_from_db(db, payload.origin_date, main_module.MODEL, meta)
    dataset_id = int(result.pop("dataset_id"))
    model_row = db.scalar(select(ModelRegistry).where(ModelRegistry.is_selected.is_(True)))
    if not model_row:
        raise HTTPException(status_code=503, detail="Selected model is not registered in the database.")
    run = ForecastRun(user_id=user.id, model_id=model_row.id, dataset_id=dataset_id,
                      origin_date=payload.origin_date, target_date=date.fromisoformat(result["target_date"]),
                      ridge_prediction=result["prediction"], naive_prediction=result["naive_prediction"],
                      actual_value=result["actual"], staffed_beds=result["staffed_beds_at_origin"],
                      planning_band=result["planning_band"])
    db.add(run)
    db.flush()
    alert, alert_note = _record_occupancy_alert(
        db, user.id, dataset_id, payload.origin_date,
        date.fromisoformat(result["target_date"]), float(result["prediction"]),
    )
    note = add_notification(db, user.id, "Forecast completed", f"Your +7-day forecast for {result['target_date']} is ready.", "success")
    _audit(db, user.id, "forecast_created", "forecast_run", str(run.id), {"origin_date": result["origin_date"], "target_date": result["target_date"]}, request.client.host if request.client else None)
    db.commit()
    result.update({"run_id": run.id, "created_at": run.created_at.isoformat(),
                   "alert": _alert_payload(alert) if alert else None})
    background_tasks.add_task(_notify_after_response, user.id, notification_payload(note))
    if alert_note:
        background_tasks.add_task(_notify_after_response, user.id, notification_payload(alert_note))
    return result




@API.get("/alerts/settings")
def get_alert_settings(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _alert_settings_payload(db.get(AlertSettings, 1))


@API.put("/alerts/settings")
def update_alert_settings(payload: AlertSettingsBody, request: Request,
                          user: User = Depends(require_roles("super_admin", "staff")),
                          db: Session = Depends(get_db)):
    if not _settings_are_ordered(payload):
        raise HTTPException(status_code=422, detail="Thresholds must be ordered: warning < critical < high risk.")
    settings = db.get(AlertSettings, 1)
    if settings is None:
        settings = AlertSettings(id=1)
        db.add(settings)
    settings.warning_pct = payload.warning_pct
    settings.critical_pct = payload.critical_pct
    settings.high_risk_pct = payload.high_risk_pct
    settings.updated_at = utcnow()
    _audit(db, user.id, "alert_thresholds_updated", "alert_settings", "1", payload.model_dump(),
           request.client.host if request.client else None)
    db.commit()
    return _alert_settings_payload(settings)




@API.post("/alerts/evaluate")
def evaluate_latest_alert(background_tasks: BackgroundTasks, request: Request,
                          user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Evaluate the most recent archived origin against the current shared thresholds."""
    forecast, dataset = _latest_archive_forecast(db)
    alert, note = _record_occupancy_alert(
        db, user.id, dataset.id, date.fromisoformat(forecast["origin_date"]),
        date.fromisoformat(forecast["target_date"]), float(forecast["prediction"]),
    )
    _audit(db, user.id, "occupancy_alert_evaluated", "occupancy_alert",
           str(alert.id) if alert else None,
           {"origin_date": forecast["origin_date"], "target_date": forecast["target_date"],
            "severity": alert.severity if alert else "Normal"},
           request.client.host if request.client else None)
    db.commit()
    if note:
        background_tasks.add_task(_notify_after_response, user.id, notification_payload(note))
    return {
        "alert": _alert_payload(alert) if alert else None,
        "severity": alert.severity if alert else "Normal",
        "forecast": {
            "origin_date": forecast["origin_date"],
            "target_date": forecast["target_date"],
            "horizon_days": forecast["horizon_days"],
            "utilization_pct": forecast["prediction_pct"],
        },
        "message": ("Forecast is below the configured warning threshold; the previous alert is retained as resolved."
                    if alert and alert.severity == "Normal"
                    else "An alert was created or refreshed." if alert
                    else "Forecast is below the configured warning threshold."),
    }

@API.get("/alerts/history")
def alert_history(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                  status: str | None = Query(None, pattern="^(open|acknowledged|resolved)$"),
                  severity: str | None = Query(None, pattern="^(Normal|Warning|Critical|High Risk)$"),
                  user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(OccupancyAlert).order_by(desc(OccupancyAlert.created_at))
    if status:
        query = query.where(OccupancyAlert.status == status)
    if severity:
        query = query.where(OccupancyAlert.severity == severity)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()
    counts = {
        "open": db.scalar(select(func.count(OccupancyAlert.id)).where(OccupancyAlert.status == "open")) or 0,
        "acknowledged": db.scalar(select(func.count(OccupancyAlert.id)).where(OccupancyAlert.status == "acknowledged")) or 0,
        "resolved": db.scalar(select(func.count(OccupancyAlert.id)).where(OccupancyAlert.status == "resolved")) or 0,
    }
    return {"items": [_alert_payload(item) for item in rows], "page": page, "page_size": page_size,
            "total": total, "pages": (total + page_size - 1) // page_size, "counts": counts}


@API.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: int, request: Request,
                      user: User = Depends(require_roles("super_admin", "staff")),
                      db: Session = Depends(get_db)):
    item = db.get(OccupancyAlert, alert_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Alert not found.")
    if item.status == "resolved":
        raise HTTPException(status_code=409, detail="A resolved alert cannot be acknowledged.")
    item.status = "acknowledged"
    item.acknowledged_at = utcnow()
    _audit(db, user.id, "occupancy_alert_acknowledged", "occupancy_alert", str(item.id),
           {"severity": item.severity}, request.client.host if request.client else None)
    db.commit()
    return _alert_payload(item)


@API.post("/alerts/{alert_id}/resolve")
def resolve_alert(alert_id: int, request: Request,
                  user: User = Depends(require_roles("super_admin", "staff")),
                  db: Session = Depends(get_db)):
    item = db.get(OccupancyAlert, alert_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Alert not found.")
    item.status = "resolved"
    item.resolved_at = utcnow()
    _audit(db, user.id, "occupancy_alert_resolved", "occupancy_alert", str(item.id),
           {"severity": item.severity}, request.client.host if request.client else None)
    db.commit()
    return _alert_payload(item)


@API.post("/scenarios/simulate")
def simulate_scenario(payload: ScenarioBody, user: User = Depends(current_user),
                      db: Session = Depends(get_db)):
    from . import main as main_module
    model_row = db.scalar(select(ModelRegistry).where(ModelRegistry.is_selected.is_(True)))
    if not model_row:
        raise HTTPException(status_code=503, detail="The selected forecast model is not registered.")
    meta = json.loads(model_row.metadata_json or "{}")
    baseline = _forecast_from_db(db, payload.origin_date, main_module.MODEL, meta)
    observed_beds = baseline.get("staffed_beds_at_origin")
    current_beds = float(payload.staffed_beds_baseline or observed_beds or 0)
    if current_beds <= 0:
        raise HTTPException(status_code=422, detail="Enter a valid current staffed-bed count for scenario analysis.")
    scenario_beds = float(payload.staffed_beds_scenario or current_beds)
    estimated_current_occupied = float(baseline["prediction"]) * current_beds

    # Transparent pressure adjustment, not a second ML prediction:
    # admissions and length-of-stay increases raise demand; more discharges
    # relieve pressure. The staffed-bed input changes the denominator.
    admissions_factor = 1.0 + payload.admissions_change_pct / 100.0
    los_factor = 1.0 + payload.average_los_change_pct / 100.0
    discharge_factor = 1.0 + payload.discharges_change_pct / 100.0
    demand_multiplier = admissions_factor * los_factor / discharge_factor
    scenario_occupied = estimated_current_occupied * demand_multiplier
    scenario_utilization = scenario_occupied / scenario_beds
    baseline_pct = float(baseline["prediction_pct"])
    scenario_pct = scenario_utilization * 100.0
    return {
        "origin_date": baseline["origin_date"],
        "target_date": baseline["target_date"],
        "horizon_days": baseline["horizon_days"],
        "baseline": {
            "utilization_pct": baseline_pct,
            "staffed_beds": float(current_beds),
            "estimated_occupied_beds": estimated_current_occupied,
        },
        "scenario": {
            "utilization_pct": scenario_pct,
            "staffed_beds": scenario_beds,
            "estimated_occupied_beds": scenario_occupied,
        },
        "change_pp": scenario_pct - baseline_pct,
        "assumptions": {
            "admissions_change_pct": payload.admissions_change_pct,
            "average_los_change_pct": payload.average_los_change_pct,
            "discharges_change_pct": payload.discharges_change_pct,
            "baseline_capacity_beds": current_beds,
            "capacity_beds": scenario_beds,
        },
        "method": "Transparent proportional what-if adjustment around the existing Ridge +7-day forecast; the trained ML model is not re-fitted or re-predicted with synthetic patient-level data.",
        "warning": "Planning approximation only. It is not a validated clinical model, patient-level simulation, or automatic bed/staffing decision.",
    }


@API.get("/insights")
def smart_insights(user: User = Depends(current_user), db: Session = Depends(get_db)):
    forecast, dataset = _latest_archive_forecast(db)
    settings = _alert_settings_payload(db.get(AlertSettings, 1))
    severity = _alert_severity(float(forecast["prediction"]), settings)
    predicted_pct = float(forecast["prediction_pct"])
    staffed_beds = float(forecast["staffed_beds_at_origin"] or 0)
    occupied_beds = predicted_pct / 100.0 * staffed_beds if staffed_beds > 0 else None
    warning_pct = float(settings["warning_pct"])
    required_capacity = (int(np.ceil(occupied_beds / (warning_pct / 100.0)))
                         if occupied_beds is not None and warning_pct > 0 else None)
    additional_beds = (max(0, required_capacity - int(np.floor(staffed_beds)))
                       if required_capacity is not None else None)
    if severity == "Normal":
        message = (f"The +{forecast['horizon_days']}-day forecast ({predicted_pct:.1f}%) remains below "
                   f"the configured warning threshold ({warning_pct:.1f}%). Continue routine capacity review.")
    else:
        message = (f"{severity} pressure is forecast for {forecast['target_date']} at the +"
                   f"{forecast['horizon_days']}-day target ({predicted_pct:.1f}%). Review staffed capacity, "
                   "bed availability and staffing plans before that date.")
    recommendations = [{
        "priority": "high" if severity in {"Critical", "High Risk"} else "medium" if severity == "Warning" else "routine",
        "title": "Review projected ICU capacity",
        "message": message,
    }]
    if additional_beds is not None and additional_beds > 0:
        recommendations.append({
            "priority": "medium",
            "title": "Study a capacity buffer",
            "message": (f"At the configured {warning_pct:.1f}% planning threshold, approximately "
                        f"{additional_beds} additional staffed beds would be needed to cover the "
                        "projected occupied-bed estimate. Treat this as a planning estimate, not a directive."),
        })
    recommendations.append({
        "priority": "info",
        "title": "Forecast timing",
        "message": (f"The available model produces one forecast point for {forecast['target_date']} "
                    f"({forecast['horizon_days']} days after origin {forecast['origin_date']}); it does not "
                    "provide a daily 3-day trajectory."),
    })
    return {
        "forecast": {
            "origin_date": forecast["origin_date"],
            "target_date": forecast["target_date"],
            "horizon_days": forecast["horizon_days"],
            "utilization_pct": predicted_pct,
            "severity": severity,
        },
        "capacity": {
            "staffed_beds_at_origin": staffed_beds or None,
            "estimated_occupied_beds": occupied_beds,
            "configured_warning_pct": warning_pct,
            "estimated_required_beds": required_capacity,
            "estimated_additional_beds_to_review": additional_beds,
        },
        "recommendations": recommendations,
        "limitations": "Based on retrospective Texas state-level data, not live hospital census data. Recommendations are operational planning support only.",
    }


async def _notify_after_response(user_id: int, payload: dict[str, Any]) -> None:
    await manager.send_user(user_id, {"type": "notification", "data": payload})


@API.get("/forecast/runs")
def list_forecast_runs(page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100),
                       planning_band: str | None = None, from_date: date | None = None, to_date: date | None = None,
                       user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(ForecastRun).order_by(desc(ForecastRun.created_at))
    if user.role == "user":
        query = query.where(ForecastRun.user_id == user.id)
    if planning_band:
        query = query.where(ForecastRun.planning_band == planning_band)
    if from_date:
        query = query.where(ForecastRun.origin_date >= from_date)
    if to_date:
        query = query.where(ForecastRun.origin_date <= to_date)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [{"id": r.id, "origin_date": r.origin_date.isoformat(), "target_date": r.target_date.isoformat(),
                        "ridge_prediction": r.ridge_prediction, "naive_prediction": r.naive_prediction,
                        "ridge_prediction_pct": r.ridge_prediction * 100, "naive_prediction_pct": r.naive_prediction * 100,
                        "actual_pct": r.actual_value * 100 if r.actual_value is not None else None,
                        "planning_band": r.planning_band, "created_at": r.created_at.isoformat(),
                        "created_by": r.user.full_name if r.user else "Deleted user"} for r in rows],
            "page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size}


@API.get("/model-comparison")
def model_comparison(db: Session = Depends(get_db), user: User = Depends(current_user)):
    models = db.scalars(select(ModelRegistry).order_by(ModelRegistry.id)).all()
    selected = db.scalar(select(ModelRegistry).where(ModelRegistry.is_selected.is_(True)))
    test_metrics = json.loads(selected.test_metrics_json or "{}") if selected else {}
    return {"models": [{"model": m.name, "family": m.family, "version": m.version,
                         "cv_mae_pp": m.cv_mae_pp, "cv_std_pp": m.cv_std_pp, "cv_rmse_pp": m.cv_rmse_pp,
                         "cv_r2": m.cv_r2, "test_mae_pp": m.test_mae_pp, "test_rmse_pp": m.test_rmse_pp,
                         "test_r2": m.test_r2, "is_selected": m.is_selected} for m in models],
            "test_metrics": test_metrics}


@API.get("/observations")
def observations(page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
                from_date: date | None = None, to_date: date | None = None,
                min_utilization: float | None = Query(None, ge=0, le=1), max_utilization: float | None = Query(None, ge=0, le=1),
                state: str = "TX", db: Session = Depends(get_db), user: User = Depends(current_user)):
    query = select(DailyObservation).where(DailyObservation.state == state.upper())
    if from_date: query = query.where(DailyObservation.observed_on >= from_date)
    if to_date: query = query.where(DailyObservation.observed_on <= to_date)
    if min_utilization is not None: query = query.where(DailyObservation.adult_icu_utilization >= min_utilization)
    if max_utilization is not None: query = query.where(DailyObservation.adult_icu_utilization <= max_utilization)
    query = query.order_by(DailyObservation.observed_on)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [{"date": r.observed_on.isoformat(), "state": r.state,
                        "utilization_pct": r.adult_icu_utilization * 100,
                        "coverage": r.utilization_coverage, "staffed_beds": r.total_staffed_adult_icu_beds,
                        "covid_icu_patients": r.staffed_icu_adult_patients_confirmed_covid,
                        "inpatient_beds_used": r.inpatient_beds_used} for r in rows],
            "page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size}


@API.get("/notifications")
def notifications(page: int = Query(1, ge=1), page_size: int = Query(15, ge=1, le=100),
                 user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Notification).where(Notification.user_id == user.id).order_by(desc(Notification.created_at))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()
    unread = db.scalar(select(func.count(Notification.id)).where(Notification.user_id == user.id, Notification.is_read.is_(False))) or 0
    return {"items": [notification_payload(n) for n in rows], "total": total, "unread": unread, "page": page, "page_size": page_size}


@API.post("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = db.scalar(select(Notification).where(Notification.id == notification_id, Notification.user_id == user.id))
    if not item: raise HTTPException(status_code=404, detail="Notification not found.")
    item.is_read = True
    db.commit()
    return notification_payload(item)


@API.websocket("/ws/notifications")
async def notification_socket(websocket: WebSocket, token: str | None = Query(None)):
    try:
        token = token or websocket.cookies.get("icu_access")
        if not token: raise ValueError("Missing cookie")
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        user_id = int(payload["sub"])
        if payload.get("type") != "access": raise ValueError("Wrong token type")
    except Exception:
        await websocket.close(code=1008)
        return
    await manager.connect(user_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(user_id, websocket)


@API.post("/reports")
def create_report(background_tasks: BackgroundTasks, user: User = Depends(require_roles("super_admin", "staff")),
                  db: Session = Depends(get_db)):
    job = ReportJob(user_id=user.id, status="queued", report_type="forecast_history")
    db.add(job)
    db.flush()
    _audit(db, user.id, "report_requested", "report_job", str(job.id))
    db.commit()
    background_tasks.add_task(generate_report_job, job.id)
    return {"id": job.id, "status": job.status, "message": "Report generation was queued."}


def generate_report_job(job_id: int) -> None:
    db = SessionLocal()
    try:
        job = db.get(ReportJob, job_id)
        if not job: return
        job.status = "running"
        db.commit()
        rows = db.scalars(select(ForecastRun).order_by(ForecastRun.created_at)).all()
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow(["run_id", "user_id", "origin_date", "target_date", "ridge_prediction", "naive_prediction", "actual", "planning_band", "created_at"])
        for r in rows:
            writer.writerow([r.id, r.user_id, r.origin_date, r.target_date, r.ridge_prediction, r.naive_prediction, r.actual_value, r.planning_band, r.created_at])
        job.report_content = "\ufeff" + buffer.getvalue()
        job.file_path = None
        job.status = "completed"
        job.completed_at = utcnow()
        note = add_notification(db, job.user_id, "Report ready", f"Report #{job.id} has been generated and is ready to download.", "success")
        _audit(db, job.user_id, "report_completed", "report_job", str(job.id), {"storage": "database"})
        db.commit()
        try:
            asyncio.run(manager.send_user(job.user_id, {"type": "notification", "data": notification_payload(note)}))
        except RuntimeError:
            pass
    except Exception as exc:
        db.rollback()
        job = db.get(ReportJob, job_id)
        if job:
            job.status = "failed"
            job.error_message = str(exc)[:1000]
            job.completed_at = utcnow()
            db.commit()
    finally:
        db.close()


@API.get("/reports")
def list_reports(page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=50),
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(ReportJob).order_by(desc(ReportJob.created_at))
    if user.role == "user": query = query.where(ReportJob.user_id == user.id)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [{"id": r.id, "status": r.status, "report_type": r.report_type,
                        "created_at": r.created_at.isoformat(), "completed_at": r.completed_at.isoformat() if r.completed_at else None,
                        "error_message": r.error_message, "download_url": f"/api/v1/reports/{r.id}/download" if r.status == "completed" else None}
                       for r in rows], "page": page, "page_size": page_size, "total": total}


@API.get("/reports/{report_id}/download")
def download_report(report_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    job = db.get(ReportJob, report_id)
    if not job or (user.role == "user" and job.user_id != user.id): raise HTTPException(status_code=404, detail="Report not found.")
    if job.status != "completed" or job.report_content is None:
        raise HTTPException(status_code=409, detail="Report is not ready yet.")
    filename = f"icu_forecast_report_{job.id}.csv"
    return StreamingResponse(
        iter([job.report_content]), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@API.post("/datasets/upload")
async def upload_dataset(file: UploadFile = File(...), user: User = Depends(require_roles("super_admin", "staff")),
                         db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=415, detail="Upload a CSV file.")
    raw = await file.read()
    max_upload_bytes = 4 * 1024 * 1024 if os.getenv("VERCEL") else 25 * 1024 * 1024
    if len(raw) > max_upload_bytes:
        limit_mb = max_upload_bytes // (1024 * 1024)
        raise HTTPException(status_code=413, detail=f"CSV must be {limit_mb} MB or smaller on this deployment.")
    try:
        frame = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"CSV could not be parsed: {exc}")
    required = {"state", "date", "adult_icu_bed_utilization"}
    if not required.issubset(set(frame.columns)):
        raise HTTPException(status_code=422, detail=f"CSV must include: {', '.join(sorted(required))}.")
    frame["state"] = frame["state"].astype(str).str.strip().str.upper()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce").dt.date
    frame["adult_icu_bed_utilization"] = pd.to_numeric(frame["adult_icu_bed_utilization"], errors="coerce")
    frame = frame.dropna(subset=["state", "date", "adult_icu_bed_utilization"])
    frame = frame[frame["adult_icu_bed_utilization"].between(0, 1)]
    if frame.empty: raise HTTPException(status_code=422, detail="No valid observations remain after validation.")
    # The validated records are persisted in PostgreSQL below. Do not write uploads
    # to the serverless function filesystem, which is ephemeral/read-only in production.
    states = sorted(frame["state"].unique())
    state_code = states[0] if len(states) == 1 else "MULTI"
    ds = Dataset(name=Path(file.filename).name, source="User CSV upload", state=state_code,
                 description=f"Validated CSV upload; {len(frame)} valid rows; {len(states)} state codes.",
                 observation_count=int(len(frame)), start_date=frame["date"].min(), end_date=frame["date"].max(), uploaded_by_id=user.id)
    db.add(ds)
    db.flush()
    value_columns = {
        "utilization_coverage": "adult_icu_bed_utilization_coverage",
        "critical_staffing_shortage_yes": "critical_staffing_shortage_today_yes",
        "previous_day_admission_adult_covid_confirmed": "previous_day_admission_adult_covid_confirmed",
        "staffed_icu_adult_patients_confirmed_covid": "staffed_icu_adult_patients_confirmed_covid",
        "total_staffed_adult_icu_beds": "total_staffed_adult_icu_beds",
        "inpatient_beds_used_covid": "inpatient_beds_used_covid",
        "inpatient_beds_used": "inpatient_beds_used", "inpatient_beds": "inpatient_beds",
    }
    rows = []
    for item in frame.to_dict(orient="records"):
        vals = {dest: pd.to_numeric(item.get(src), errors="coerce") if src in frame.columns else None for dest, src in value_columns.items()}
        rows.append(DailyObservation(dataset_id=ds.id, state=str(item["state"]), observed_on=item["date"],
                                     adult_icu_utilization=float(item["adult_icu_bed_utilization"]), **vals))
    db.add_all(rows)
    _audit(db, user.id, "dataset_uploaded", "dataset", str(ds.id), {"filename": file.filename, "rows": len(rows)})
    db.commit()
    note = add_notification(db, user.id, "Dataset uploaded", f"{len(rows):,} valid daily records were imported.", "success")
    db.commit()
    return {"dataset_id": ds.id, "filename": file.filename, "state": state_code,
            "valid_rows": len(rows), "start_date": ds.start_date.isoformat(), "end_date": ds.end_date.isoformat(),
            "notification": notification_payload(note)}


@API.get("/datasets")
def list_datasets(page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=50),
                 user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Dataset).order_by(desc(Dataset.created_at))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [{"id": d.id, "name": d.name, "source": d.source, "state": d.state,
                        "observation_count": d.observation_count, "start_date": d.start_date.isoformat() if d.start_date else None,
                        "end_date": d.end_date.isoformat() if d.end_date else None, "created_at": d.created_at.isoformat()}
                       for d in rows], "page": page, "page_size": page_size, "total": total}


@API.get("/admin/users")
def admin_users(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
               user: User = Depends(require_roles("super_admin")), db: Session = Depends(get_db)):
    query = select(User).order_by(User.id)
    total = db.scalar(select(func.count(User.id))) or 0
    rows = db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [user_payload(x) | {"is_active": x.is_active, "created_at": x.created_at.isoformat()} for x in rows], "page": page, "page_size": page_size, "total": total}


@API.post("/admin/users", status_code=201)
def create_user(payload: UserCreateBody, request: Request, user: User = Depends(require_roles("super_admin")), db: Session = Depends(get_db)):
    existing = db.scalar(select(User).where(func.lower(User.email) == payload.email.lower()))
    if existing: raise HTTPException(status_code=409, detail="Email already exists.")
    item = User(email=payload.email.lower(), full_name=payload.full_name.strip(), password_hash=hash_password(payload.password), role=payload.role)
    db.add(item)
    db.flush()
    _audit(db, user.id, "user_created", "user", str(item.id), {"role": item.role}, request.client.host if request.client else None)
    db.commit()
    return user_payload(item)


@API.patch("/admin/users/{user_id}/role")
def update_user_role(user_id: int, payload: UserRoleUpdateBody, request: Request,
                     user: User = Depends(require_roles("super_admin")), db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")

    if target.id == user.id:
        raise HTTPException(status_code=409, detail="You cannot change your own role.")

    previous_role = target.role
    if previous_role == payload.role:
        return user_payload(target) | {"is_active": target.is_active, "previous_role": previous_role}

    if target.is_active and previous_role == "super_admin" and payload.role != "super_admin":
        active_admins = db.scalar(
            select(func.count(User.id)).where(
                User.role == "super_admin",
                User.is_active.is_(True),
            )
        ) or 0
        if active_admins <= 1:
            raise HTTPException(
                status_code=409,
                detail="At least one active System Administrator must remain.",
            )

    target.role = payload.role
    _audit(
        db,
        user.id,
        "user_role_updated",
        "user",
        str(target.id),
        {"previous_role": previous_role, "new_role": target.role},
        request.client.host if request.client else None,
    )
    db.commit()
    return user_payload(target) | {
        "is_active": target.is_active,
        "previous_role": previous_role,
    }


@API.delete("/admin/users/{user_id}")
def delete_user(user_id: int, request: Request,
                user: User = Depends(require_roles("super_admin")), db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.id == user.id:
        raise HTTPException(status_code=409, detail="You cannot delete your own account.")

    if target.is_active and target.role == "super_admin":
        active_admins = db.scalar(
            select(func.count(User.id)).where(
                User.role == "super_admin",
                User.is_active.is_(True),
            )
        ) or 0
        if active_admins <= 1:
            raise HTTPException(
                status_code=409,
                detail="At least one active System Administrator must remain.",
            )

    target_id = target.id
    target_email = target.email
    target_name = target.full_name
    target_role = target.role

    preserved_forecasts = db.scalar(
        select(func.count(ForecastRun.id)).where(ForecastRun.user_id == target_id)
    ) or 0
    preserved_reports = db.scalar(
        select(func.count(ReportJob.id)).where(ReportJob.user_id == target_id)
    ) or 0

    # Preserve operational history while removing the account's personal/login record.
    db.execute(update(ForecastRun).where(ForecastRun.user_id == target_id).values(user_id=None))
    db.execute(update(ReportJob).where(ReportJob.user_id == target_id).values(user_id=None))
    db.execute(update(Dataset).where(Dataset.uploaded_by_id == target_id).values(uploaded_by_id=None))
    db.execute(update(AuditLog).where(AuditLog.user_id == target_id).values(user_id=None))

    # Refresh tokens and notifications are deleted with the User relationships.
    db.delete(target)
    db.flush()
    manager.connections.pop(target_id, None)
    _audit(
        db,
        user.id,
        "user_deleted",
        "user",
        str(target_id),
        {
            "deleted_email": target_email,
            "deleted_full_name": target_name,
            "deleted_role": target_role,
            "preserved_forecast_runs": preserved_forecasts,
            "preserved_report_jobs": preserved_reports,
        },
        request.client.host if request.client else None,
    )
    db.commit()
    return {
        "message": "User account deleted.",
        "preserved_forecast_runs": preserved_forecasts,
        "preserved_report_jobs": preserved_reports,
    }


@API.post("/admin/users/{user_id}/reset-password")
def admin_reset_password(user_id: int, payload: AdminPasswordResetBody, request: Request,
                         user: User = Depends(require_roles("super_admin")), db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.id == user.id:
        raise HTTPException(
            status_code=409,
            detail="Use the account password-change screen to change your own password.",
        )

    target.password_hash = hash_password(payload.new_password)
    target.token_version = int(target.token_version or 0) + 1
    now = utcnow()
    for token in target.refresh_tokens:
        token.revoked_at = now

    _audit(
        db,
        user.id,
        "user_password_reset",
        "user",
        str(target.id),
        {"email": target.email},
        request.client.host if request.client else None,
    )
    db.commit()
    return {
        "message": "Password reset successfully. The user must sign in again with the new password.",
        "user": user_payload(target),
    }


@API.get("/admin/audit-logs")
def audit_logs(page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
               user: User = Depends(require_roles("super_admin")), db: Session = Depends(get_db)):
    query = select(AuditLog).order_by(desc(AuditLog.created_at))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [{"id": x.id, "user_id": x.user_id, "action": x.action, "entity_type": x.entity_type,
                        "entity_id": x.entity_id, "details": x.details, "ip_address": x.ip_address,
                        "created_at": x.created_at.isoformat()} for x in rows], "page": page, "page_size": page_size, "total": total}


@API.get("/exports/texas-history.csv")
def export_texas_history(db: Session = Depends(get_db), user: User = Depends(require_roles("super_admin", "staff"))):
    dataset = db.scalar(select(Dataset).where(Dataset.state == "TX").order_by(Dataset.id))
    rows = db.scalars(select(DailyObservation).where(DailyObservation.dataset_id == dataset.id).order_by(DailyObservation.observed_on)).all()
    buff = io.StringIO()
    writer = csv.writer(buff)
    writer.writerow(["date", "state", "adult_icu_bed_utilization", "adult_icu_bed_utilization_coverage", "total_staffed_adult_icu_beds", "staffed_icu_adult_patients_confirmed_covid", "inpatient_beds_used", "inpatient_beds"])
    for r in rows:
        writer.writerow([r.observed_on, r.state, r.adult_icu_utilization, r.utilization_coverage, r.total_staffed_adult_icu_beds, r.staffed_icu_adult_patients_confirmed_covid, r.inpatient_beds_used, r.inpatient_beds])
    return StreamingResponse(iter([buff.getvalue()]), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="texas_icu_history.csv"'})


@API.get("/exports/test-predictions.csv")
def export_test_predictions(db: Session = Depends(get_db), user: User = Depends(require_roles("super_admin", "staff"))):
    rows = db.scalars(select(BacktestPrediction).order_by(BacktestPrediction.origin_date)).all()
    buff = io.StringIO()
    writer = csv.writer(buff)
    writer.writerow(["forecast_origin_date", "forecast_target_date", "actual_utilization", "predicted_utilization", "naive_reference_utilization", "abs_error_pp"])
    for r in rows:
        writer.writerow([r.origin_date, r.target_date, r.actual_utilization, r.predicted_utilization, r.naive_utilization, r.absolute_error_pp])
    return StreamingResponse(iter([buff.getvalue()]), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="icu_test_predictions.csv"'})



# ---------------------------------------------------------------------------
# Hospital booking domain. These records are separate from the aggregate ICU
# time-series dataset and are never used as model-training observations.
# ---------------------------------------------------------------------------

DEFAULT_HOSPITAL_DOCTORS = [
    ("Dr. Nour Hassan", "Cardiology", "Cardiology"),
    ("Dr. Karim Adel", "Cardiology", "Interventional Cardiology"),
    ("Dr. Salma Youssef", "Internal Medicine", "Internal Medicine"),
    ("Dr. Omar Tarek", "Internal Medicine", "Internal Medicine"),
    ("Dr. Youssef Kamal", "Orthopedics", "Orthopedic Surgery"),
    ("Dr. Farah Ahmed", "Orthopedics", "Sports Medicine"),
    ("Dr. Jana Mostafa", "Dermatology", "Dermatology"),
    ("Dr. Ahmed Sherif", "Dermatology", "Dermatology"),
    ("Dr. Mariam Nabil", "Neurology", "Neurology"),
    ("Dr. Ziad Hassan", "Neurology", "Neurology"),
    ("Dr. Hala Samir", "Pediatrics", "Pediatrics"),
    ("Dr. Adam Nader", "Pediatrics", "Pediatrics"),
    ("Dr. Mahmoud Emad", "General Surgery", "General Surgery"),
    ("Dr. Laila Fathy", "General Surgery", "General Surgery"),
    ("On-call physician", "Emergency", "Emergency Medicine"),
]

HOSPITAL_TIME_SLOTS = [
    "09:00 AM", "09:30 AM", "10:00 AM", "10:30 AM",
    "11:00 AM", "11:30 AM", "12:00 PM", "12:30 PM",
    "01:00 PM", "01:30 PM", "02:00 PM", "02:30 PM",
    "03:00 PM", "03:30 PM", "04:00 PM",
]


def _ensure_hospital_catalog(db: Session) -> None:
    if db.scalar(select(func.count(Doctor.id))) or 0:
        return
    for name, department, specialty in DEFAULT_HOSPITAL_DOCTORS:
        db.add(Doctor(name=name, department=department, specialty=specialty, is_active=True))
    db.flush()


def _clinic_date_is_valid(appointment_date: date) -> None:
    today = date.today()
    if appointment_date < today:
        raise HTTPException(status_code=422, detail="Appointment date must be today or in the future.")
    if appointment_date > today + timedelta(days=90):
        raise HTTPException(status_code=422, detail="Appointments can be booked up to 90 days ahead.")
    if appointment_date.weekday() >= 5:
        raise HTTPException(status_code=422, detail="The clinic is closed on Fridays and Saturdays.")


def _patient_profile_for(db: Session, user: User) -> PatientProfile:
    profile = db.scalar(select(PatientProfile).where(PatientProfile.user_id == user.id))
    if profile is None:
        profile = PatientProfile(user_id=user.id)
        db.add(profile)
        db.flush()
    return profile


def _patient_profile_payload(user: User, profile: PatientProfile) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "phone": profile.phone or "",
        "date_of_birth": profile.date_of_birth.isoformat() if profile.date_of_birth else "",
        "emergency_contact": profile.emergency_contact or "",
    }


def _appointment_payload(item: Appointment, db: Session) -> dict[str, Any]:
    profile = db.scalar(select(PatientProfile).where(PatientProfile.user_id == item.patient_id))
    patient = item.patient
    doctor = item.doctor
    return {
        "id": item.id,
        "reference_code": item.reference_code,
        "patient_id": item.patient_id,
        "patient_name": patient.full_name if patient else "Deleted patient",
        "patient_email": (patient.email if patient and not patient.email.endswith("@patients.carepoint.invalid") else ""),
        "patient_phone": (profile.phone or "") if profile else "",
        "department": doctor.department,
        "doctor": doctor.name,
        "doctor_id": doctor.id,
        "appointment_type": item.appointment_type,
        "appointment_date": item.appointment_date.isoformat(),
        "appointment_time": item.appointment_time,
        "reason": item.reason,
        "status": item.status,
        "booking_source": item.booking_source or "online",
        "created_by_name": item.created_by.full_name if item.created_by else "",
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat() if item.updated_at else None,
    }


def _available_slots(db: Session, doctor_id: int, appointment_date: date) -> list[str]:
    booked = set(db.scalars(
        select(Appointment.appointment_time).where(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == appointment_date,
            Appointment.status != "Cancelled",
        )
    ).all())
    return [slot for slot in HOSPITAL_TIME_SLOTS if slot not in booked]


@API.get("/hospital/catalog")
def hospital_catalog(user: User = Depends(require_roles("patient", "reception", "super_admin")),
                     db: Session = Depends(get_db)):
    _ensure_hospital_catalog(db)
    db.commit()
    doctors = db.scalars(select(Doctor).where(Doctor.is_active.is_(True)).order_by(Doctor.department, Doctor.name)).all()
    departments: dict[str, list[dict[str, Any]]] = {}
    for doctor in doctors:
        departments.setdefault(doctor.department, []).append({
            "id": doctor.id, "name": doctor.name, "specialty": doctor.specialty,
        })
    return {
        "departments": [{"name": name, "doctors": items} for name, items in departments.items()],
        "time_slots": HOSPITAL_TIME_SLOTS,
        "booking_window_days": 90,
    }


@API.get("/hospital/availability")
def hospital_availability(doctor_id: int = Query(gt=0), appointment_date: date = Query(...),
                          user: User = Depends(require_roles("patient", "reception", "super_admin")),
                          db: Session = Depends(get_db)):
    _clinic_date_is_valid(appointment_date)
    doctor = db.get(Doctor, doctor_id)
    if not doctor or not doctor.is_active:
        raise HTTPException(status_code=404, detail="Doctor not found.")
    return {
        "doctor_id": doctor.id,
        "appointment_date": appointment_date.isoformat(),
        "available_slots": _available_slots(db, doctor.id, appointment_date),
    }


@API.get("/patient/profile")
def patient_profile(user: User = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    profile = _patient_profile_for(db, user)
    db.commit()
    return {"profile": _patient_profile_payload(user, profile)}


@API.patch("/patient/profile")
def update_patient_profile(payload: PatientProfileUpdateBody, request: Request,
                           user: User = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    profile = _patient_profile_for(db, user)
    changes = payload.model_dump(exclude_unset=True)
    if "email" in changes and changes["email"]:
        email = str(changes["email"]).lower()
        duplicate = db.scalar(select(User).where(func.lower(User.email) == email, User.id != user.id))
        if duplicate:
            raise HTTPException(status_code=409, detail="This email address is already in use.")
        user.email = email
    if "full_name" in changes and changes["full_name"] is not None:
        user.full_name = changes["full_name"].strip()
    if "phone" in changes:
        profile.phone = changes["phone"]
    if "date_of_birth" in changes:
        profile.date_of_birth = changes["date_of_birth"]
    if "emergency_contact" in changes:
        profile.emergency_contact = changes["emergency_contact"]
    profile.updated_at = utcnow()
    _audit(db, user.id, "patient_profile_updated", "patient_profile", str(profile.id),
           {"updated_fields": sorted(changes.keys())}, request.client.host if request.client else None)
    db.commit()
    db.refresh(user)
    db.refresh(profile)
    return {"profile": _patient_profile_payload(user, profile)}


@API.get("/patient/appointments")
def patient_appointments(user: User = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Appointment).where(Appointment.patient_id == user.id)
        .order_by(desc(Appointment.appointment_date), desc(Appointment.appointment_time))
    ).all()
    return {"items": [_appointment_payload(item, db) for item in rows], "total": len(rows)}


@API.post("/patient/appointments", status_code=201)
def create_patient_appointment(payload: AppointmentCreateBody, request: Request,
                               user: User = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    _clinic_date_is_valid(payload.appointment_date)
    profile = _patient_profile_for(db, user)
    if not profile.phone:
        raise HTTPException(status_code=422, detail="Add a phone number to your profile before booking.")
    doctor = db.get(Doctor, payload.doctor_id)
    if not doctor or not doctor.is_active:
        raise HTTPException(status_code=404, detail="Doctor is not available.")
    if payload.appointment_time not in HOSPITAL_TIME_SLOTS:
        raise HTTPException(status_code=422, detail="Choose one of the listed appointment times.")
    if payload.appointment_time not in _available_slots(db, doctor.id, payload.appointment_date):
        raise HTTPException(status_code=409, detail="That appointment slot has just been booked. Please choose another time.")
    item = Appointment(
        reference_code=f"CP-{date.today():%y%m%d}-{secrets.token_hex(3).upper()}",
        patient_id=user.id,
        doctor_id=doctor.id,
        appointment_date=payload.appointment_date,
        appointment_time=payload.appointment_time,
        appointment_type=payload.appointment_type,
        reason=payload.reason.strip(),
        status="Pending",
    )
    db.add(item)
    try:
        db.flush()
        _audit(db, user.id, "appointment_requested", "appointment", str(item.id),
               {"reference_code": item.reference_code, "doctor_id": doctor.id,
                "appointment_date": item.appointment_date.isoformat(), "appointment_time": item.appointment_time},
               request.client.host if request.client else None)
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That appointment slot has just been booked. Please choose another time.")
    return _appointment_payload(item, db)


@API.patch("/patient/appointments/{appointment_id}")
def update_patient_appointment(appointment_id: int, payload: AppointmentUpdateBody, request: Request,
                               user: User = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    item = db.scalar(select(Appointment).where(Appointment.id == appointment_id, Appointment.patient_id == user.id))
    if item is None:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide a cancellation or a new date and time.")
    if "status" in changes:
        if changes["status"] != "Cancelled" or item.status in {"Cancelled", "Completed"}:
            raise HTTPException(status_code=409, detail="This appointment cannot be cancelled.")
        item.status = "Cancelled"
        _audit(db, user.id, "appointment_cancelled", "appointment", str(item.id),
               {"reference_code": item.reference_code}, request.client.host if request.client else None)
    else:
        if "appointment_date" not in changes or "appointment_time" not in changes:
            raise HTTPException(status_code=422, detail="Choose both a new appointment date and time.")
        if item.status == "Completed":
            raise HTTPException(status_code=409, detail="Completed appointments cannot be rescheduled.")
        next_date = changes["appointment_date"]
        next_time = changes["appointment_time"]
        _clinic_date_is_valid(next_date)
        if next_time not in HOSPITAL_TIME_SLOTS:
            raise HTTPException(status_code=422, detail="Choose one of the listed appointment times.")
        if next_time not in _available_slots(db, item.doctor_id, next_date) or (
            next_date == item.appointment_date and next_time == item.appointment_time and item.status != "Cancelled"
        ):
            raise HTTPException(status_code=409, detail="That appointment slot is no longer available.")
        item.appointment_date = next_date
        item.appointment_time = next_time
        item.status = "Pending"
        _audit(db, user.id, "appointment_rescheduled", "appointment", str(item.id),
               {"reference_code": item.reference_code, "appointment_date": next_date.isoformat(),
                "appointment_time": next_time}, request.client.host if request.client else None)
    try:
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That appointment slot has just been booked. Please choose another time.")
    return _appointment_payload(item, db)


@API.get("/reception/patients")
def search_reception_patients(
    query: str = Query(..., min_length=2, max_length=120),
    user: User = Depends(require_roles("super_admin", "reception")),
    db: Session = Depends(get_db),
):
    """Find existing patient profiles by name, phone number or account email."""
    search = f"%{query.strip()}%"
    rows = db.execute(
        select(User, PatientProfile)
        .outerjoin(PatientProfile, PatientProfile.user_id == User.id)
        .where(
            User.role == "patient",
            or_(
                User.full_name.ilike(search),
                User.email.ilike(search),
                PatientProfile.phone.ilike(search),
            ),
        )
        .order_by(User.full_name.asc())
        .limit(20)
    ).all()
    items = []
    for patient, profile in rows:
        items.append({
            "id": patient.id,
            "full_name": patient.full_name,
            "email": patient.email if not patient.email.endswith("@patients.carepoint.invalid") else "",
            "phone": profile.phone or "" if profile else "",
            "date_of_birth": profile.date_of_birth.isoformat() if profile and profile.date_of_birth else "",
            "emergency_contact": profile.emergency_contact or "" if profile else "",
        })
    return {"items": items, "total": len(items)}


@API.post("/reception/appointments", status_code=201)
def create_reception_appointment(
    payload: ReceptionAppointmentCreateBody,
    request: Request,
    user: User = Depends(require_roles("super_admin", "reception")),
    db: Session = Depends(get_db),
):
    """Book a confirmed appointment at the front desk for an existing or new patient."""
    _clinic_date_is_valid(payload.appointment_date)
    doctor = db.get(Doctor, payload.doctor_id)
    if not doctor or not doctor.is_active:
        raise HTTPException(status_code=404, detail="Doctor is not available.")
    if payload.appointment_time not in HOSPITAL_TIME_SLOTS:
        raise HTTPException(status_code=422, detail="Choose one of the listed appointment times.")
    if payload.appointment_time not in _available_slots(db, doctor.id, payload.appointment_date):
        raise HTTPException(status_code=409, detail="That appointment slot has just been booked. Please choose another time.")

    patient = None
    profile = None
    is_new_patient = payload.patient_id is None
    if is_new_patient:
        full_name = (payload.patient_full_name or "").strip()
        phone = (payload.patient_phone or "").strip()
        if len(full_name) < 2 or len(phone) < 7:
            raise HTTPException(status_code=422, detail="Enter the new patient's full name and phone number.")
        patient_email = str(payload.patient_email).lower() if payload.patient_email else (
            f"walkin+{secrets.token_hex(12)}@patients.carepoint.invalid"
        )
        if db.scalar(select(User.id).where(func.lower(User.email) == patient_email)):
            raise HTTPException(status_code=409, detail="This email already belongs to an account. Search for the patient and select the existing record.")
        patient = User(
            email=patient_email,
            full_name=full_name,
            password_hash=hash_password(secrets.token_urlsafe(48)),
            role="patient",
            is_active=True,
            login_enabled=False,
        )
        db.add(patient)
        db.flush()
        profile = PatientProfile(
            user_id=patient.id,
            phone=phone,
            date_of_birth=payload.patient_date_of_birth,
            emergency_contact=(payload.patient_emergency_contact or "").strip() or None,
        )
        db.add(profile)
        db.flush()
        _audit(db, user.id, "patient_created_at_reception", "patient", str(patient.id),
               {"created_for_in_person_booking": True}, request.client.host if request.client else None)
    else:
        patient = db.get(User, payload.patient_id)
        if patient is None or patient.role != "patient":
            raise HTTPException(status_code=404, detail="Patient record not found.")
        profile = _patient_profile_for(db, patient)
        if payload.patient_phone and not profile.phone:
            profile.phone = payload.patient_phone.strip()

    item = Appointment(
        reference_code=f"CP-{date.today():%y%m%d}-{secrets.token_hex(3).upper()}",
        patient_id=patient.id,
        doctor_id=doctor.id,
        appointment_date=payload.appointment_date,
        appointment_time=payload.appointment_time,
        appointment_type=payload.appointment_type,
        reason=payload.reason.strip(),
        status="Confirmed",
        booking_source="in_person",
        created_by_user_id=user.id,
    )
    db.add(item)
    try:
        db.flush()
        _audit(db, user.id, "appointment_booked_in_person", "appointment", str(item.id),
               {"reference_code": item.reference_code, "patient_id": patient.id,
                "doctor_id": doctor.id, "appointment_date": item.appointment_date.isoformat(),
                "appointment_time": item.appointment_time, "booking_source": "in_person"},
               request.client.host if request.client else None)
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That appointment slot has just been booked. Please choose another time.")
    return _appointment_payload(item, db)


@API.get("/appointments")
def managed_appointments(page: int = Query(1, ge=1), page_size: int = Query(100, ge=1, le=250),
                          status: str | None = Query(None, pattern="^(Pending|Confirmed|Cancelled|Completed)$"),
                          query: str | None = Query(None, max_length=160),
                          user: User = Depends(require_roles("super_admin", "reception")),
                          db: Session = Depends(get_db)):
    statement = select(Appointment).order_by(Appointment.appointment_date, Appointment.appointment_time)
    if status:
        statement = statement.where(Appointment.status == status)
    if query:
        search = f"%{query.strip()}%"
        statement = statement.join(User, User.id == Appointment.patient_id).join(Doctor, Doctor.id == Appointment.doctor_id).where(
            or_(User.full_name.ilike(search), User.email.ilike(search), Doctor.name.ilike(search), Doctor.department.ilike(search))
        )
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = db.scalars(statement.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [_appointment_payload(item, db) for item in rows], "page": page, "page_size": page_size, "total": total}


@API.patch("/appointments/{appointment_id}/status")
def manage_appointment_status(appointment_id: int, payload: AppointmentStatusBody, request: Request,
                              user: User = Depends(require_roles("super_admin", "reception")),
                              db: Session = Depends(get_db)):
    item = db.get(Appointment, appointment_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Appointment not found.")
    allowed_transitions = {
        "Pending": {"Confirmed", "Cancelled"},
        "Confirmed": {"Completed", "Cancelled"},
        "Cancelled": {"Pending"},
        "Completed": set(),
    }
    if payload.status != item.status and payload.status not in allowed_transitions[item.status]:
        raise HTTPException(status_code=409, detail=f"Cannot change {item.status} to {payload.status}.")
    previous = item.status
    item.status = payload.status
    _audit(db, user.id, "appointment_status_updated", "appointment", str(item.id),
           {"reference_code": item.reference_code, "previous_status": previous, "new_status": item.status},
           request.client.host if request.client else None)
    db.commit()
    db.refresh(item)
    return _appointment_payload(item, db)
