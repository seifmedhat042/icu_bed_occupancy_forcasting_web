"""Add patient profiles, hospital doctors and persisted appointments."""

from alembic import op
import sqlalchemy as sa

revision = "20261208_0005"
down_revision = "20261206_0004"
branch_labels = None
depends_on = None


DOCTORS = [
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


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "doctors" not in tables:
        op.create_table(
            "doctors",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(length=160), nullable=False),
            sa.Column("department", sa.String(length=100), nullable=False),
            sa.Column("specialty", sa.String(length=160), nullable=False, server_default=""),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("name", "department", name="uq_doctor_name_department"),
        )

    if "patient_profiles" not in tables:
        op.create_table(
            "patient_profiles",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("phone", sa.String(length=40), nullable=True),
            sa.Column("date_of_birth", sa.Date(), nullable=True),
            sa.Column("emergency_contact", sa.String(length=180), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("user_id", name="uq_patient_profiles_user_id"),
        )

    if "appointments" not in tables:
        op.create_table(
            "appointments",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("reference_code", sa.String(length=32), nullable=False),
            sa.Column("patient_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("doctor_id", sa.Integer(), sa.ForeignKey("doctors.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("appointment_date", sa.Date(), nullable=False),
            sa.Column("appointment_time", sa.String(length=8), nullable=False),
            sa.Column("appointment_type", sa.String(length=80), nullable=False, server_default="In-person consultation"),
            sa.Column("reason", sa.String(length=500), nullable=False, server_default=""),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="Pending"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("reference_code", name="uq_appointments_reference_code"),
        )

    index_specs = [
        ("ix_doctors_name", "doctors", ["name"], False, None),
        ("ix_doctors_department", "doctors", ["department"], False, None),
        ("ix_patient_profiles_user_id", "patient_profiles", ["user_id"], True, None),
        ("ix_appointments_reference_code", "appointments", ["reference_code"], True, None),
        ("ix_appointments_patient_id", "appointments", ["patient_id"], False, None),
        ("ix_appointments_doctor_id", "appointments", ["doctor_id"], False, None),
        ("ix_appointments_appointment_date", "appointments", ["appointment_date"], False, None),
        ("ix_appointments_status", "appointments", ["status"], False, None),
        ("ix_appointments_created_at", "appointments", ["created_at"], False, None),
        ("ix_appointments_patient_date", "appointments", ["patient_id", "appointment_date"], False, None),
        ("ix_appointments_date_status", "appointments", ["appointment_date", "status"], False, None),
    ]
    existing = {item["name"] for table in ("doctors", "patient_profiles", "appointments")
                for item in sa.inspect(bind).get_indexes(table)}
    for name, table, columns, unique, _ in index_specs:
        if name not in existing:
            op.create_index(name, table, columns, unique=unique)

    existing = {item["name"] for item in sa.inspect(bind).get_indexes("appointments")}
    if "uq_appointments_active_doctor_slot" not in existing:
        op.create_index(
            "uq_appointments_active_doctor_slot",
            "appointments",
            ["doctor_id", "appointment_date", "appointment_time"],
            unique=True,
            postgresql_where=sa.text("status <> 'Cancelled'"),
            sqlite_where=sa.text("status <> 'Cancelled'"),
        )

    doctors_table = sa.table(
        "doctors",
        sa.column("name", sa.String()),
        sa.column("department", sa.String()),
        sa.column("specialty", sa.String()),
        sa.column("is_active", sa.Boolean()),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    from datetime import datetime, timezone
    bind.execute(
        sa.text(
            "INSERT INTO doctors (name, department, specialty, is_active, created_at) "
            "VALUES (:name, :department, :specialty, TRUE, :created_at) "
            "ON CONFLICT (name, department) DO NOTHING"
        ),
        [
            {"name": name, "department": department, "specialty": specialty,
             "created_at": datetime.now(timezone.utc)}
            for name, department, specialty in DOCTORS
        ],
    )


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "appointments" in tables:
        for name in (
            "uq_appointments_active_doctor_slot",
            "ix_appointments_date_status",
            "ix_appointments_patient_date",
            "ix_appointments_created_at",
            "ix_appointments_status",
            "ix_appointments_appointment_date",
            "ix_appointments_doctor_id",
            "ix_appointments_patient_id",
            "ix_appointments_reference_code",
        ):
            indexes = {item["name"] for item in sa.inspect(bind).get_indexes("appointments")}
            if name in indexes:
                op.drop_index(name, table_name="appointments")
        op.drop_table("appointments")
    if "patient_profiles" in tables:
        indexes = {item["name"] for item in sa.inspect(bind).get_indexes("patient_profiles")}
        if "ix_patient_profiles_user_id" in indexes:
            op.drop_index("ix_patient_profiles_user_id", table_name="patient_profiles")
        op.drop_table("patient_profiles")
    if "doctors" in tables:
        indexes = {item["name"] for item in sa.inspect(bind).get_indexes("doctors")}
        for name in ("ix_doctors_department", "ix_doctors_name"):
            if name in indexes:
                op.drop_index(name, table_name="doctors")
        op.drop_table("doctors")
