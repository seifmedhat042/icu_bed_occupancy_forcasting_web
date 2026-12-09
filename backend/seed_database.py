from __future__ import annotations

import csv
import json
import io
from pathlib import Path
from datetime import date

import pandas as pd
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .database import SessionLocal, init_db
from .models import (AuditLog, BacktestPrediction, DailyObservation, Dataset, ForecastRun,
                     ModelRegistry, Notification, ReportJob, User, PatientProfile, utcnow)
from .security import hash_password

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "COVID-19_Reported_Patient_Impact_and_Hospital_Capacity_by_State_Timeseries_20261017.csv"
ARTIFACTS = BASE_DIR / "artifacts"


def _number(row: dict, name: str):
    value = row.get(name)
    try:
        if value is None or pd.isna(value): return None
        return float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return None




def ensure_sample_report(db) -> None:
    """Create a downloadable sample CSV report stored durably in the database."""
    job = db.scalar(select(ReportJob).where(ReportJob.report_type == "sample_forecast_history").order_by(ReportJob.id))
    if job and job.report_content:
        return

    runs = db.scalars(select(ForecastRun).order_by(ForecastRun.id)).all()
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(["run_id", "user_id", "origin_date", "target_date", "ridge_prediction", "naive_prediction", "actual", "planning_band", "created_at"])
    for run in runs:
        writer.writerow([run.id, run.user_id, run.origin_date, run.target_date, run.ridge_prediction,
                         run.naive_prediction, run.actual_value, run.planning_band, run.created_at])
    content = "\ufeff" + buffer.getvalue()

    if job:
        job.report_content = content
        job.file_path = None
        job.status = "completed"
        job.error_message = None
        job.completed_at = utcnow()
    else:
        staff = db.scalar(select(User).where(User.role == "staff").order_by(User.id))
        if staff:
            db.add(ReportJob(user_id=staff.id, status="completed", report_type="sample_forecast_history",
                             report_content=content, completed_at=utcnow()))
    db.commit()


DEMO_ACCOUNTS = [
    {
        "email": "admin@icuinsight.com",
        "full_name": "ICU System Administrator",
        "password": "Admin@ICU2026!",
        "role": "super_admin",
    },
    {
        "email": "staff@icuinsight.com",
        "full_name": "ICU Operations Manager",
        "password": "Staff@ICU2026!",
        "role": "staff",
    },
    {
        "email": "user@icuinsight.com",
        "full_name": "Clinical Viewer",
        "password": "User@ICU2026!",
        "role": "user",
    },
    {
        "email": "patient@icuinsight.com",
        "full_name": "Mariam Adel (Demo Patient)",
        "password": "Patient@ICU2026!",
        "role": "patient",
        "phone": "+20 100 555 0148",
        "date_of_birth": date(1998, 4, 12),
        "emergency_contact": "Demo family contact · +20 100 555 0149",
    },
    {
        "email": "reception@icuinsight.com",
        "full_name": "Reception Demo Staff",
        "password": "Reception@ICU2026!",
        "role": "reception",
    },
]


def ensure_demo_accounts(db) -> list[User]:
    """Create demo accounts when missing and normalize their display names/roles.

    Existing passwords are preserved so a returning demo user is not unexpectedly
    locked out when setup_windows.bat is run again.
    """
    accounts: list[User] = []
    for spec in DEMO_ACCOUNTS:
        item = db.scalar(select(User).where(User.email == spec["email"]))
        if item is None:
            item = User(
                email=spec["email"],
                full_name=spec["full_name"],
                password_hash=hash_password(spec["password"]),
                role=spec["role"],
                is_active=True,
            )
            db.add(item)
            db.flush()
        else:
            item.full_name = spec["full_name"]
            item.role = spec["role"]
        if spec["role"] == "patient":
            profile = db.scalar(select(PatientProfile).where(PatientProfile.user_id == item.id))
            if profile is None:
                db.add(PatientProfile(
                    user_id=item.id,
                    phone=spec["phone"],
                    date_of_birth=spec["date_of_birth"],
                    emergency_contact=spec["emergency_contact"],
                ))
        accounts.append(item)
    db.commit()
    return accounts



def ensure_demo_patient_account() -> None:
    """Provision the dedicated patient demo account without reseeding ICU data."""
    db = SessionLocal()
    try:
        spec = next(item for item in DEMO_ACCOUNTS if item["role"] == "patient")
        item = db.scalar(select(User).where(User.email == spec["email"]))
        if item is None:
            item = User(
                email=spec["email"],
                full_name=spec["full_name"],
                password_hash=hash_password(spec["password"]),
                role="patient",
                is_active=True,
            )
            db.add(item)
            db.flush()
        else:
            item.full_name = spec["full_name"]
            item.role = "patient"
            item.is_active = True

        profile = db.scalar(select(PatientProfile).where(PatientProfile.user_id == item.id))
        if profile is None:
            profile = PatientProfile(user_id=item.id)
            db.add(profile)
        profile.phone = spec["phone"]
        profile.date_of_birth = spec["date_of_birth"]
        profile.emergency_contact = spec["emergency_contact"]
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def ensure_demo_reception_account() -> None:
    """Provision the reception demo login without reseeding hospital or ICU data."""
    db = SessionLocal()
    try:
        spec = next(item for item in DEMO_ACCOUNTS if item["role"] == "reception")
        item = db.scalar(select(User).where(User.email == spec["email"]))
        if item is None:
            item = User(
                email=spec["email"],
                full_name=spec["full_name"],
                password_hash=hash_password(spec["password"]),
                role="reception",
                is_active=True,
                login_enabled=True,
            )
            db.add(item)
        else:
            item.full_name = spec["full_name"]
            item.role = "reception"
            item.is_active = True
            item.login_enabled = True
        try:
            db.commit()
        except IntegrityError:
            # Two serverless cold starts can race to create the same demo account.
            # The unique email index chooses one winner; the other worker re-reads
            # that row and applies the same safe metadata updates.
            db.rollback()
            item = db.scalar(select(User).where(User.email == spec["email"]))
            if item is None:
                raise
            item.full_name = spec["full_name"]
            item.role = "reception"
            item.is_active = True
            item.login_enabled = True
            db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def seed_database(force: bool = False) -> None:
    init_db()
    db = SessionLocal()
    try:
        user_count = db.query(User).count()
        if user_count and not force:
            ensure_demo_accounts(db)
            ensure_sample_report(db)
            return
        if force:
            for table in reversed(list(__import__("backend.models", fromlist=["Base"]).Base.metadata.sorted_tables)):
                db.execute(table.delete())
            db.commit()

        users = ensure_demo_accounts(db)

        raw = pd.read_csv(DATA_PATH, low_memory=False)
        raw["state"] = raw["state"].astype("string").str.upper().str.strip()
        raw["date"] = pd.to_datetime(raw["date"], errors="coerce", format="mixed").dt.date
        tx = raw[(raw["state"] == "TX")].copy()
        tx["adult_icu_bed_utilization"] = pd.to_numeric(tx["adult_icu_bed_utilization"], errors="coerce")
        tx = tx.dropna(subset=["date", "adult_icu_bed_utilization"])
        tx = tx[tx["adult_icu_bed_utilization"].between(0, 1)]
        tx = tx.sort_values("date").drop_duplicates(["state", "date"], keep="last")

        dataset = Dataset(name="HHS Texas daily ICU series", source="U.S. Department of Health & Human Services (HHS)",
                          state="TX", description="Corrected state-level daily adult ICU utilization series; retrospective academic data.",
                          observation_count=len(tx), source_records=len(raw), state_count=int(raw["state"].nunique()), start_date=tx["date"].min(), end_date=tx["date"].max(), uploaded_by_id=users[0].id)
        db.add(dataset)
        db.flush()

        mapping = {
            "utilization_coverage": "adult_icu_bed_utilization_coverage",
            "critical_staffing_shortage_yes": "critical_staffing_shortage_today_yes",
            "previous_day_admission_adult_covid_confirmed": "previous_day_admission_adult_covid_confirmed",
            "staffed_icu_adult_patients_confirmed_covid": "staffed_icu_adult_patients_confirmed_covid",
            "total_staffed_adult_icu_beds": "total_staffed_adult_icu_beds",
            "inpatient_beds_used_covid": "inpatient_beds_used_covid",
            "inpatient_beds_used": "inpatient_beds_used",
            "inpatient_beds": "inpatient_beds",
        }
        observations = []
        for row in tx.to_dict(orient="records"):
            vals = {dest: _number(row, source) for dest, source in mapping.items()}
            observations.append(DailyObservation(dataset_id=dataset.id, state="TX", observed_on=row["date"],
                                                 adult_icu_utilization=float(row["adult_icu_bed_utilization"]), **vals))
        db.add_all(observations)

        meta = json.loads((ARTIFACTS / "best_icu_forecasting_metadata.json").read_text(encoding="utf-8"))
        comparison = pd.read_csv(ARTIFACTS / "model_comparison.csv")
        models = []
        for row in comparison.to_dict(orient="records"):
            name = str(row["Model"])
            is_ridge = name.lower() == "ridge"
            models.append(ModelRegistry(
                name=name, family=str(row["Family"]), version=str(row["Selected Version"]), is_selected=is_ridge,
                cv_mae_pp=float(row["Selected CV MAE (pp)"]), cv_std_pp=float(row["Selected Std MAE"] * 100),
                cv_rmse_pp=float(row["Selected CV RMSE"] * 100), cv_r2=float(row["Selected CV R2"]),
                test_mae_pp=float(meta["final_test_metrics"]["mae_pp"]) if is_ridge else None,
                test_rmse_pp=float(meta["final_test_metrics"]["rmse_pp"]) if is_ridge else None,
                test_r2=float(meta["final_test_metrics"]["r2"]) if is_ridge else None,
                notes=("Selected ML candidate by training-only chronological CV; naive baseline still performed better." if is_ridge else "Candidate model evaluated with expanding time-series CV."),
                artifact_path=str(ARTIFACTS / "best_icu_forecasting_pipeline.joblib") if is_ridge else None,
                metadata_json=json.dumps(meta),
                test_metrics_json=json.dumps(meta["final_test_metrics"]) if is_ridge else "{}",
            ))
        naive = ModelRegistry(name="Last-value / 7-day seasonal-naive", family="Reference baseline", version="fixed", is_selected=False,
                              cv_mae_pp=float(meta["naive_reference_cv_mae"] * 100), cv_std_pp=None, cv_rmse_pp=None,
                              cv_r2=None, test_mae_pp=float(meta["final_test_metrics"]["naive_reference_mae_pp"]),
                              notes="Fixed reference. At an exact seven-day horizon, last-value and seven-day seasonal-naive coincide.",
                              metadata_json=json.dumps(meta), test_metrics_json=json.dumps({"mae_pp": meta["final_test_metrics"]["naive_reference_mae_pp"]}))
        db.add_all(models + [naive])
        db.flush()
        ridge = next(m for m in models if m.name.lower() == "ridge")

        test = pd.read_csv(ARTIFACTS / "test_predictions.csv", parse_dates=["forecast_origin_date", "forecast_target_date"])
        backtests = []
        for row in test.to_dict(orient="records"):
            backtests.append(BacktestPrediction(model_id=ridge.id, origin_date=row["forecast_origin_date"].date(),
                                                target_date=row["forecast_target_date"].date(),
                                                actual_utilization=float(row["actual_utilization"]),
                                                predicted_utilization=float(row["predicted_utilization"]),
                                                naive_utilization=float(row["naive_reference_utilization"]),
                                                absolute_error_pp=float(row["abs_error_pp"])))
        db.add_all(backtests)

        # Seed demonstrator runs based on authentic held-out predictions, not fabricated model output.
        samples = test.iloc[[0, 80, 160, 273]]
        for i, (_, row) in enumerate(samples.iterrows()):
            demo_user = users[1] if i % 2 == 0 else users[2]
            origin = row["forecast_origin_date"].date()
            target = row["forecast_target_date"].date()
            db.add(ForecastRun(user_id=demo_user.id, model_id=ridge.id, dataset_id=dataset.id,
                               origin_date=origin, target_date=target,
                               ridge_prediction=float(row["predicted_utilization"]),
                               naive_prediction=float(row["naive_reference_utilization"]),
                               actual_value=float(row["actual_utilization"]),
                               staffed_beds=float(row["assumed_staffed_icu_beds_at_origin"]),
                               planning_band=("Potentially elevated pressure" if float(row["predicted_utilization"]) >= .85 else "Within example planning band")))
        db.add_all([
            Notification(user_id=users[0].id, title="Demo database ready", message="Seed data, model registry and backtest history are ready for the project demonstration.", kind="success"),
            Notification(user_id=users[1].id, title="Welcome to ICU Insight", message="You can run historical forecasts, review reports and inspect imported source data.", kind="info"),
            Notification(user_id=users[2].id, title="Sample forecast available", message="A sample backtest run has been added to your workspace.", kind="success"),
        ])

        # A downloadable sample CSV is created from the rows stored in this database.
        ensure_sample_report(db)

        db.add(AuditLog(user_id=users[0].id, action="database_seeded", entity_type="database",
                        entity_id="1", details=json.dumps({"dataset": dataset.name, "observations": len(observations), "backtest_predictions": len(backtests)})))
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_database(force="--force" in __import__("sys").argv)
    print("Database seeded successfully.")
