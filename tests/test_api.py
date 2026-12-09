from __future__ import annotations

import os
from pathlib import Path
from tempfile import gettempdir
from datetime import date, timedelta

TEST_DB = Path(gettempdir()) / f"icu_capacity_test_{os.getpid()}.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["JWT_SECRET_KEY"] = "test-secret-for-icu-capacity-project-only"
os.environ["COOKIE_SECURE"] = "false"
os.environ["TESTING"] = "true"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, func

from backend.main import app
from backend.seed_database import ensure_demo_reception_account
from backend.database import SessionLocal
from backend.models import User, Dataset, DailyObservation, ForecastRun, Notification, ReportJob


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def sign_in(client: TestClient, role: str = "admin") -> TestClient:
    data = {
        "admin": ("admin@icuinsight.com", "Admin@ICU2026!"),
        "staff": ("staff@icuinsight.com", "Staff@ICU2026!"),
        "user": ("user@icuinsight.com", "User@ICU2026!"),
    }
    email, password = data[role]
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return client


def test_01_health_is_public_and_database_connected(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["database"] == "connected"


def test_02_spec_health_alias_is_public_and_database_connected(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["database"] == "connected"


def test_03_me_requires_authentication(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_04_invalid_login_is_rejected(client):
    response = client.post("/api/v1/auth/login", json={"email": "admin@icuinsight.com", "password": "wrong-password"})
    assert response.status_code == 401


def test_05_super_admin_can_login(client):
    sign_in(client, "admin")
    assert client.get("/api/v1/auth/me").json()["user"]["role"] == "super_admin"


def test_06_staff_can_login(client):
    sign_in(client, "staff")
    assert client.get("/api/v1/auth/me").json()["user"]["role"] == "staff"


def test_07_standard_user_can_login(client):
    sign_in(client, "user")
    assert client.get("/api/v1/auth/me").json()["user"]["role"] == "user"


def test_08_dashboard_is_protected(client):
    assert client.get("/api/v1/dashboard").status_code == 401


def test_09_dashboard_reads_seeded_database_rows(client):
    sign_in(client)
    body = client.get("/api/v1/dashboard").json()
    assert body["overview"]["texas_observations"] == 1376
    assert len(body["history"]) == 1376
    assert body["overview"]["raw_rows"] == 81335


def test_10_latest_forecast_uses_last_database_observation(client):
    sign_in(client)
    response = client.get("/api/v1/forecast/latest")
    assert response.status_code == 200
    assert response.json()["origin_date"] == "2024-04-20"
    assert response.json()["target_date"] == "2024-04-27"


def test_11_forecast_creation_persists_run(client):
    sign_in(client)
    before = client.get("/api/v1/forecast/runs?page=1&page_size=100").json()["total"]
    response = client.post("/api/v1/forecast", json={"origin_date": "2024-04-13"})
    assert response.status_code == 200
    assert response.json()["run_id"] > 0
    after = client.get("/api/v1/forecast/runs?page=1&page_size=100").json()["total"]
    assert after == before + 1


def test_12_forecast_rejects_origin_before_test_window(client):
    sign_in(client)
    response = client.post("/api/v1/forecast", json={"origin_date": "2020-08-01"})
    assert response.status_code == 422


def test_13_forecast_validates_date_input(client):
    sign_in(client)
    response = client.post("/api/v1/forecast", json={"origin_date": "not-a-date"})
    assert response.status_code == 422


def test_14_model_comparison_is_loaded_from_registry(client):
    sign_in(client)
    response = client.get("/api/v1/model-comparison")
    assert response.status_code == 200
    names = [m["model"] for m in response.json()["models"]]
    assert "Ridge" in names
    assert "Last-value / 7-day seasonal-naive" in names


def test_15_observations_support_server_side_pagination(client):
    sign_in(client)
    body = client.get("/api/v1/observations?page=2&page_size=10").json()
    assert body["page"] == 2
    assert len(body["items"]) == 10
    assert body["total"] == 1376


def test_16_observations_support_multi_criteria_filters(client):
    sign_in(client)
    body = client.get("/api/v1/observations?min_utilization=0.9&from_date=2023-01-01&page_size=100").json()
    assert all(item["utilization_pct"] >= 90 for item in body["items"])
    assert all(item["date"] >= "2023-01-01" for item in body["items"])


def test_17_user_role_cannot_access_admin_users(client):
    sign_in(client, "user")
    assert client.get("/api/v1/admin/users").status_code == 403


def test_18_staff_role_cannot_access_super_admin_user_management(client):
    sign_in(client, "staff")
    assert client.get("/api/v1/admin/users").status_code == 403


def test_19_super_admin_can_list_seeded_roles(client):
    sign_in(client, "admin")
    response = client.get("/api/v1/admin/users")
    assert response.status_code == 200
    assert {x["role"] for x in response.json()["items"]} == {"super_admin", "staff", "user", "patient", "reception"}


def test_20_super_admin_can_create_user(client):
    sign_in(client, "admin")
    response = client.post("/api/v1/admin/users", json={
        "email": "new.member@icuinsight.com", "full_name": "New Demo Member",
        "password": "SecureDemoPass!2026", "role": "staff"
    })
    assert response.status_code == 201
    assert response.json()["role"] == "staff"


def test_21_duplicate_user_email_is_rejected(client):
    sign_in(client, "admin")
    body = {"email": "duplicate.check@icuinsight.com", "full_name": "Duplicate Test Member", "password": "SecureDemoPass!2026", "role": "staff"}
    client.post("/api/v1/admin/users", json=body)
    response = client.post("/api/v1/admin/users", json=body)
    assert response.status_code == 409


def test_22_standard_user_cannot_create_background_report(client):
    sign_in(client, "user")
    assert client.post("/api/v1/reports").status_code == 403


def test_23_staff_can_create_and_download_background_report(client):
    sign_in(client, "staff")
    response = client.post("/api/v1/reports")
    assert response.status_code == 200
    report_id = response.json()["id"]
    reports = client.get("/api/v1/reports").json()["items"]
    report = next(item for item in reports if item["id"] == report_id)
    assert report["status"] == "completed"
    download = client.get(report["download_url"])
    assert download.status_code == 200
    assert b"ridge_prediction" in download.content


def test_24_seeded_sample_report_is_downloadable(client):
    sign_in(client, "staff")
    rows = client.get("/api/v1/reports?page=1&page_size=10").json()["items"]
    sample = next((row for row in rows if row["status"] == "completed"), None)
    assert sample is not None
    download = client.get(sample["download_url"])
    assert download.status_code == 200
    assert "text/csv" in download.headers["content-type"]


def test_25_notifications_are_user_scoped_and_can_be_marked_read(client):
    sign_in(client, "user")
    body = client.get("/api/v1/notifications").json()
    assert body["total"] >= 1
    notification_id = body["items"][0]["id"]
    response = client.post(f"/api/v1/notifications/{notification_id}/read")
    assert response.status_code == 200
    assert response.json()["is_read"] is True


def test_26_dataset_list_is_database_backed(client):
    sign_in(client)
    body = client.get("/api/v1/datasets").json()
    assert body["total"] >= 1
    assert body["items"][0]["state"] == "TX"


def test_27_csv_upload_rejects_missing_required_columns(client):
    sign_in(client, "staff")
    response = client.post("/api/v1/datasets/upload", files={"file": ("bad.csv", b"a,b\n1,2\n", "text/csv")})
    assert response.status_code == 422


def test_28_csv_upload_validates_and_persists_observations(client):
    sign_in(client, "staff")
    csv_body = b"state,date,adult_icu_bed_utilization\nUT,2024-01-01,0.71\nUT,2024-01-02,0.73\n"
    response = client.post("/api/v1/datasets/upload", files={"file": ("sample_ut.csv", csv_body, "text/csv")})
    assert response.status_code == 200
    assert response.json()["valid_rows"] == 2
    with SessionLocal() as db:
        dataset = db.get(Dataset, response.json()["dataset_id"])
        assert dataset is not None
        assert db.scalar(select(func.count(DailyObservation.id)).where(DailyObservation.dataset_id == dataset.id)) == 2


def test_29_logout_clears_session(client):
    sign_in(client)
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_30_refresh_token_rotates_session(client):
    sign_in(client)
    old_refresh = client.cookies.get("icu_refresh")
    response = client.post("/api/v1/auth/refresh")
    assert response.status_code == 200
    assert client.cookies.get("icu_refresh") != old_refresh
    assert client.get("/api/v1/auth/me").status_code == 200


def test_31_admin_audit_trail_records_sensitive_actions(client):
    sign_in(client)
    response = client.get("/api/v1/admin/audit-logs")
    assert response.status_code == 200
    assert response.json()["total"] >= 1


def test_32_public_registration_creates_standard_user_with_session(client):
    response = client.post("/api/v1/auth/register", json={
        "email": "self.registered@icuinsight.com", "full_name": "Self Registered", "password": "RegisteredPass!2026"
    })
    assert response.status_code == 201
    assert response.json()["user"]["role"] == "patient"
    assert client.get("/api/v1/auth/me").json()["user"]["role"] == "patient"
    assert client.get("/api/v1/dashboard").status_code == 403
    profile = client.get("/api/v1/patient/profile")
    assert profile.status_code == 200
    assert profile.json()["profile"]["email"] == "self.registered@icuinsight.com"


def test_33_public_registration_cannot_choose_privileged_role(client):
    response = client.post("/api/v1/auth/register", json={
        "email": "attempt.admin@icuinsight.com", "full_name": "Attempt Admin",
        "password": "RegisteredPass!2026", "role": "super_admin"
    })
    assert response.status_code == 422


def test_34_public_registration_rejects_duplicate_email(client):
    body = {"email": "register.duplicate@icuinsight.com", "full_name": "Duplicate Registration", "password": "RegisteredPass!2026"}
    assert client.post("/api/v1/auth/register", json=body).status_code == 201
    response = client.post("/api/v1/auth/register", json=body)
    assert response.status_code == 409


def test_35_clinical_viewer_cannot_bulk_export_source_history(client):
    sign_in(client, "user")
    assert client.get("/api/v1/exports/texas-history.csv").status_code == 403


def test_36_clinical_viewer_cannot_bulk_export_backtest_predictions(client):
    sign_in(client, "user")
    assert client.get("/api/v1/exports/test-predictions.csv").status_code == 403


def test_37_operations_manager_can_export_source_history(client):
    sign_in(client, "staff")
    response = client.get("/api/v1/exports/texas-history.csv")
    assert response.status_code == 200
    assert b"adult_icu_bed_utilization" in response.content


def test_38_system_administrator_can_export_backtest_predictions(client):
    sign_in(client, "admin")
    response = client.get("/api/v1/exports/test-predictions.csv")
    assert response.status_code == 200
    assert b"forecast_origin_date" in response.content


def test_39_clinical_viewer_cannot_import_aggregate_dataset(client):
    sign_in(client, "user")
    csv_body = b"state,date,adult_icu_bed_utilization\nUT,2024-01-01,0.71\n"
    response = client.post("/api/v1/datasets/upload", files={"file": ("sample_ut.csv", csv_body, "text/csv")})
    assert response.status_code == 403


def test_40_operations_manager_cannot_view_security_audit_trail(client):
    sign_in(client, "staff")
    assert client.get("/api/v1/admin/audit-logs").status_code == 403



def test_41_alert_thresholds_are_configurable_and_role_protected(client):
    sign_in(client, "staff")
    response = client.put("/api/v1/alerts/settings", json={
        "warning_pct": 65, "critical_pct": 82, "high_risk_pct": 93
    })
    assert response.status_code == 200, response.text
    assert response.json()["warning_pct"] == 65
    assert response.json()["critical_pct"] == 82
    assert response.json()["high_risk_pct"] == 93

    invalid = client.put("/api/v1/alerts/settings", json={
        "warning_pct": 90, "critical_pct": 82, "high_risk_pct": 93
    })
    assert invalid.status_code == 422

    sign_in(client, "user")
    forbidden = client.put("/api/v1/alerts/settings", json={
        "warning_pct": 60, "critical_pct": 80, "high_risk_pct": 95
    })
    assert forbidden.status_code == 403

    sign_in(client, "staff")
    reset = client.put("/api/v1/alerts/settings", json={
        "warning_pct": 70, "critical_pct": 85, "high_risk_pct": 95
    })
    assert reset.status_code == 200


def test_42_forecast_generates_deduplicated_occupancy_alert_and_lifecycle(client):
    sign_in(client, "staff")
    thresholds = client.put("/api/v1/alerts/settings", json={
        "warning_pct": 1, "critical_pct": 5, "high_risk_pct": 10
    })
    assert thresholds.status_code == 200

    forecast = client.post("/api/v1/forecast", json={"origin_date": "2024-04-13"})
    assert forecast.status_code == 200, forecast.text
    alert = forecast.json().get("alert")
    assert alert is not None
    assert alert["severity"] == "High Risk"
    assert alert["status"] == "open"
    assert alert["target_date"] == "2024-04-20"

    # Re-running the same forecast must update the same alert rather than
    # creating duplicate history entries for the same origin/target.
    rerun = client.post("/api/v1/forecast", json={"origin_date": "2024-04-13"})
    assert rerun.status_code == 200
    history = client.get("/api/v1/alerts/history?page=1&page_size=100").json()
    matching = [item for item in history["items"]
                if item["forecast_origin"] == "2024-04-13" and item["target_date"] == "2024-04-20"]
    assert len(matching) == 1

    alert_id = matching[0]["id"]
    acknowledged = client.post(f"/api/v1/alerts/{alert_id}/acknowledge")
    assert acknowledged.status_code == 200
    assert acknowledged.json()["status"] == "acknowledged"

    resolved = client.post(f"/api/v1/alerts/{alert_id}/resolve")
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"

    client.put("/api/v1/alerts/settings", json={
        "warning_pct": 70, "critical_pct": 85, "high_risk_pct": 95
    })


def test_43_clinical_viewer_can_read_but_cannot_handle_alerts(client):
    sign_in(client, "user")
    history = client.get("/api/v1/alerts/history")
    assert history.status_code == 200
    assert "counts" in history.json()

    # A non-manager cannot change the shared alert response status.
    db = SessionLocal()
    try:
        from backend.models import OccupancyAlert
        alert = db.query(OccupancyAlert).first()
        if alert is None:
            pytest.skip("No alert exists yet in the isolated test database.")
        alert_id = alert.id
    finally:
        db.close()
    response = client.post(f"/api/v1/alerts/{alert_id}/acknowledge")
    assert response.status_code == 403


def test_44_scenario_simulator_returns_transparent_comparison(client):
    sign_in(client, "staff")
    base = client.post("/api/v1/forecast", json={"origin_date": "2024-04-13"})
    assert base.status_code == 200, base.text
    staffed_beds = base.json()["staffed_beds_at_origin"]
    if staffed_beds is None or staffed_beds <= 0:
        pytest.skip("The selected historical observation has no staffed-bed count.")

    response = client.post("/api/v1/scenarios/simulate", json={
        "origin_date": "2024-04-13",
        "admissions_change_pct": 20,
        "staffed_beds_baseline": 30,
        "staffed_beds_scenario": 40,
        "average_los_change_pct": 10,
        "discharges_change_pct": -10,
    })
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["target_date"] == "2024-04-20"
    assert body["baseline"]["staffed_beds"] == 30
    assert body["scenario"]["staffed_beds"] == 40
    assert body["scenario"]["utilization_pct"] > body["baseline"]["utilization_pct"]
    capacity_only = client.post("/api/v1/scenarios/simulate", json={
        "origin_date": "2024-04-13",
        "staffed_beds_baseline": 30,
        "staffed_beds_scenario": 40,
    })
    assert capacity_only.status_code == 200, capacity_only.text
    assert capacity_only.json()["scenario"]["utilization_pct"] < capacity_only.json()["baseline"]["utilization_pct"]
    assert "not re-fitted" in body["method"]


def test_45_operational_insights_explain_forecast_limits(client):
    sign_in(client, "user")
    response = client.get("/api/v1/insights")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["forecast"]["horizon_days"] == 7
    assert body["recommendations"]
    assert "does not provide a daily 3-day trajectory" in body["recommendations"][-1]["message"]
    assert "not live hospital census" in body["limitations"]



def test_46_staff_can_manually_evaluate_latest_forecast_for_alerts(client):
    sign_in(client, "staff")
    response = client.post("/api/v1/alerts/evaluate")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["forecast"]["horizon_days"] == 7
    assert body["severity"] in {"Normal", "Warning", "Critical", "High Risk"}
    assert "alert" in body



def _next_clinic_day() -> date:
    day = date.today() + timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def register_patient(client: TestClient, email: str, name: str):
    response = client.post("/api/v1/auth/register", json={
        "email": email,
        "full_name": name,
        "password": "PatientPass!2026",
        "phone": "+20 100 123 4567",
    })
    assert response.status_code == 201, response.text
    assert response.json()["user"]["role"] == "patient"
    return response.json()["user"]


def test_47_patient_can_book_cancel_and_release_a_doctor_slot(client):
    patient = register_patient(client, "booking.patient.one@example.com", "Booking Patient One")
    catalog = client.get("/api/v1/hospital/catalog")
    assert catalog.status_code == 200, catalog.text
    doctors = catalog.json()["departments"]
    doctor = next(item["doctors"][0] for item in doctors if item["name"] == "Cardiology")
    appointment_day = _next_clinic_day()
    availability = client.get("/api/v1/hospital/availability", params={
        "doctor_id": doctor["id"], "appointment_date": appointment_day.isoformat()
    })
    assert availability.status_code == 200, availability.text
    slot = availability.json()["available_slots"][0]

    booking = client.post("/api/v1/patient/appointments", json={
        "doctor_id": doctor["id"],
        "appointment_date": appointment_day.isoformat(),
        "appointment_time": slot,
        "appointment_type": "In-person consultation",
        "reason": "Routine consultation",
    })
    assert booking.status_code == 201, booking.text
    appointment = booking.json()
    assert appointment["status"] == "Pending"
    assert appointment["patient_id"] == patient["id"]
    assert appointment["reference_code"].startswith("CP-")

    # A second booking for the same doctor/date/time must fail.
    second = register_patient(client, "booking.patient.two@example.com", "Booking Patient Two")
    conflict = client.post("/api/v1/patient/appointments", json={
        "doctor_id": doctor["id"],
        "appointment_date": appointment_day.isoformat(),
        "appointment_time": slot,
        "appointment_type": "In-person consultation",
        "reason": "Another patient",
    })
    assert conflict.status_code == 409

    # Switch back to the booking owner, cancel the request, and release the slot.
    client.post("/api/v1/auth/logout")
    owner_login = client.post("/api/v1/auth/login", json={
        "email": "booking.patient.one@example.com", "password": "PatientPass!2026"
    })
    assert owner_login.status_code == 200, owner_login.text
    cancelled = client.patch(f"/api/v1/patient/appointments/{appointment['id']}", json={"status": "Cancelled"})
    assert cancelled.status_code == 200, cancelled.text
    client.post("/api/v1/auth/logout")
    register_patient(client, "booking.patient.three@example.com", "Booking Patient Three")
    released = client.post("/api/v1/patient/appointments", json={
        "doctor_id": doctor["id"],
        "appointment_date": appointment_day.isoformat(),
        "appointment_time": slot,
        "appointment_type": "Follow-up visit",
        "reason": "Follow-up",
    })
    assert released.status_code == 201, released.text


def test_48_patient_profile_updates_are_saved_to_database(client):
    register_patient(client, "profile.patient@example.com", "Profile Patient")
    response = client.patch("/api/v1/patient/profile", json={
        "full_name": "Profile Patient Updated",
        "phone": "+20 111 222 3333",
        "date_of_birth": "1999-02-14",
        "emergency_contact": "Family contact +20 100 000 0000",
    })
    assert response.status_code == 200, response.text
    profile = response.json()["profile"]
    assert profile["full_name"] == "Profile Patient Updated"
    assert profile["phone"] == "+20 111 222 3333"
    assert profile["date_of_birth"] == "1999-02-14"
    assert client.get("/api/v1/patient/profile").json()["profile"]["full_name"] == "Profile Patient Updated"


def test_49_reception_role_can_manage_appointments_but_not_icu_analytics(client):
    sign_in(client, "admin")
    created = client.post("/api/v1/admin/users", json={
        "email": "reception.demo@icuinsight.com",
        "full_name": "Reception Demo",
        "password": "Reception@ICU2026!",
        "role": "reception",
    })
    assert created.status_code == 201, created.text
    assert created.json()["role"] == "reception"

    login = client.post("/api/v1/auth/login", json={
        "email": "reception.demo@icuinsight.com",
        "password": "Reception@ICU2026!",
    })
    assert login.status_code == 200, login.text
    assert client.get("/api/v1/appointments").status_code == 200
    assert client.get("/api/v1/dashboard").status_code == 403
    assert client.get("/api/v1/observations").status_code == 403
    assert client.get("/api/v1/admin/users").status_code == 403


def test_50_patient_cannot_read_or_update_another_patients_booking(client):
    register_patient(client, "patient.owner@example.com", "Patient Owner")
    catalog = client.get("/api/v1/hospital/catalog").json()
    doctor = catalog["departments"][0]["doctors"][0]
    appointment_day = _next_clinic_day()
    slots = client.get("/api/v1/hospital/availability", params={
        "doctor_id": doctor["id"], "appointment_date": appointment_day.isoformat()
    }).json()["available_slots"]
    booking = client.post("/api/v1/patient/appointments", json={
        "doctor_id": doctor["id"], "appointment_date": appointment_day.isoformat(),
        "appointment_time": slots[0], "appointment_type": "In-person consultation",
    })
    assert booking.status_code == 201, booking.text
    appointment_id = booking.json()["id"]

    client.post("/api/v1/auth/logout")
    register_patient(client, "patient.other@example.com", "Other Patient")
    own = client.get("/api/v1/patient/appointments")
    assert own.status_code == 200
    assert all(item["id"] != appointment_id for item in own.json()["items"])
    forbidden = client.patch(f"/api/v1/patient/appointments/{appointment_id}", json={"status": "Cancelled"})
    assert forbidden.status_code == 404



def test_51_seeded_patient_demo_account_can_sign_in_and_open_patient_portal(client):
    response = client.post("/api/v1/auth/login", json={
        "email": "patient@icuinsight.com",
        "password": "Patient@ICU2026!",
    })
    assert response.status_code == 200, response.text
    assert response.json()["user"]["role"] == "patient"
    profile = client.get("/api/v1/patient/profile")
    assert profile.status_code == 200, profile.text
    assert profile.json()["profile"]["full_name"] == "Mariam Adel (Demo Patient)"
    assert client.get("/api/v1/dashboard").status_code == 403

def test_52_reception_can_book_existing_and_new_patients_in_person(client):
    existing = register_patient(client, "frontdesk.existing@example.com", "Front Desk Existing Patient")
    assert client.get("/api/v1/reception/patients", params={"query": "Front Desk Existing"}).status_code == 403
    assert client.post("/api/v1/reception/appointments", json={}).status_code == 403
    client.post("/api/v1/auth/logout")

    sign_in(client, "admin")
    receptionist = client.post("/api/v1/admin/users", json={
        "email": "frontdesk.staff@example.com",
        "full_name": "Front Desk Staff",
        "password": "FrontDesk@ICU2026!",
        "role": "reception",
    })
    assert receptionist.status_code == 201, receptionist.text
    client.post("/api/v1/auth/logout")
    login = client.post("/api/v1/auth/login", json={
        "email": "frontdesk.staff@example.com",
        "password": "FrontDesk@ICU2026!",
    })
    assert login.status_code == 200, login.text

    search = client.get("/api/v1/reception/patients", params={"query": "Front Desk Existing"})
    assert search.status_code == 200, search.text
    matches = search.json()["items"]
    assert any(item["id"] == existing["id"] and item["phone"] == "+20 100 123 4567" for item in matches)

    catalog = client.get("/api/v1/hospital/catalog")
    assert catalog.status_code == 200, catalog.text
    doctor = catalog.json()["departments"][0]["doctors"][0]
    appointment_day = _next_clinic_day()
    slots = client.get("/api/v1/hospital/availability", params={
        "doctor_id": doctor["id"], "appointment_date": appointment_day.isoformat()
    }).json()["available_slots"]
    assert len(slots) >= 2

    existing_booking = client.post("/api/v1/reception/appointments", json={
        "patient_id": existing["id"],
        "doctor_id": doctor["id"],
        "appointment_date": appointment_day.isoformat(),
        "appointment_time": slots[0],
        "appointment_type": "Follow-up visit",
        "reason": "Front desk booking for an existing patient",
    })
    assert existing_booking.status_code == 201, existing_booking.text
    existing_item = existing_booking.json()
    assert existing_item["status"] == "Confirmed"
    assert existing_item["booking_source"] == "in_person"
    assert existing_item["created_by_name"] == "Front Desk Staff"
    assert existing_item["patient_id"] == existing["id"]

    new_booking = client.post("/api/v1/reception/appointments", json={
        "patient_full_name": "Front Desk Walk-in Patient",
        "patient_phone": "+20 111 444 8899",
        "patient_date_of_birth": "2001-03-12",
        "patient_emergency_contact": "Family contact +20 100 555 0000",
        "doctor_id": doctor["id"],
        "appointment_date": appointment_day.isoformat(),
        "appointment_time": slots[1],
        "appointment_type": "In-person consultation",
        "reason": "New patient registered at reception",
    })
    assert new_booking.status_code == 201, new_booking.text
    new_item = new_booking.json()
    assert new_item["patient_name"] == "Front Desk Walk-in Patient"
    assert new_item["patient_email"] == ""
    assert new_item["patient_phone"] == "+20 111 444 8899"
    assert new_item["booking_source"] == "in_person"
    assert new_item["status"] == "Confirmed"
    assert new_item["created_by_name"] == "Front Desk Staff"

    with SessionLocal() as db:
        internal_patient = db.scalar(select(User).where(User.id == new_item["patient_id"]))
        assert internal_patient is not None
        assert internal_patient.login_enabled is False

    duplicate = client.post("/api/v1/reception/appointments", json={
        "patient_full_name": "Must Not Be Created",
        "patient_phone": "+20 122 333 4455",
        "doctor_id": doctor["id"],
        "appointment_date": appointment_day.isoformat(),
        "appointment_time": slots[1],
        "appointment_type": "In-person consultation",
    })
    assert duplicate.status_code == 409
    with SessionLocal() as db:
        assert db.scalar(select(User.id).where(User.full_name == "Must Not Be Created")) is None


def test_53_reception_demo_account_can_sign_in_and_only_open_reception_workspace(client):
    response = client.post("/api/v1/auth/login", json={
        "email": "reception@icuinsight.com",
        "password": "Reception@ICU2026!",
    })
    assert response.status_code == 200, response.text
    assert response.json()["user"]["role"] == "reception"
    assert client.get("/api/v1/appointments").status_code == 200
    assert client.get("/api/v1/hospital/catalog").status_code == 200
    assert client.get("/api/v1/dashboard").status_code == 403
    assert client.get("/api/v1/observations").status_code == 403
    assert client.get("/api/v1/admin/users").status_code == 403


def test_54_reception_demo_provisioning_is_idempotent(client):
    ensure_demo_reception_account()
    ensure_demo_reception_account()
    with SessionLocal() as db:
        matches = db.query(User).filter(User.email == "reception@icuinsight.com").all()
        assert len(matches) == 1
        assert matches[0].role == "reception"
        assert matches[0].is_active is True
        assert matches[0].login_enabled is True
