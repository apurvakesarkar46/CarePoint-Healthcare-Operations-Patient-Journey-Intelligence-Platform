-- ============================================================================
-- CarePoint Healthcare Data Warehouse — Local Relational Mirror Schema (SQLite)
-- Owner: Zaid (Student 2)
-- Strict parity mirror of sql/01_mysql_schema.sql & sql/03_scd_type2.sql
-- Enables zero-server local execution with PRAGMA foreign_keys = ON.
-- ============================================================================

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS department (
    department_sk       INTEGER PRIMARY KEY AUTOINCREMENT,
    department_id       TEXT NOT NULL UNIQUE,
    department_name     TEXT NOT NULL,
    department_type     TEXT NOT NULL,
    active_flag         TEXT NOT NULL DEFAULT 'Y' CHECK (active_flag IN ('Y', 'N')),
    updated_at          TEXT NOT NULL,
    loaded_at           TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS doctor (
    doctor_sk           INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id           TEXT NOT NULL UNIQUE,
    doctor_token        TEXT NOT NULL,
    department_id       TEXT NOT NULL REFERENCES department(department_id),
    specialty           TEXT NOT NULL,
    active_flag         TEXT NOT NULL DEFAULT 'Y' CHECK (active_flag IN ('Y', 'N')),
    updated_at          TEXT NOT NULL,
    loaded_at           TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS patient (
    patient_sk              INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_patient_key   TEXT NOT NULL UNIQUE,
    primary_patient_id      TEXT NOT NULL,
    name_token              TEXT,
    dob                     TEXT,
    gender_code             TEXT NOT NULL DEFAULT 'U' CHECK (gender_code IN ('M', 'F', 'O', 'U')),
    phone_token             TEXT,
    city                    TEXT,
    registration_date       TEXT,
    source_system           TEXT NOT NULL,
    updated_at              TEXT NOT NULL,
    is_active               INTEGER NOT NULL DEFAULT 1,
    etl_batch_id            TEXT,
    loaded_at               TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS patient_xref (
    xref_sk                 INTEGER PRIMARY KEY AUTOINCREMENT,
    source_system           TEXT NOT NULL,
    source_patient_id       TEXT NOT NULL,
    canonical_patient_key   TEXT NOT NULL REFERENCES patient(canonical_patient_key),
    match_rule              TEXT NOT NULL,
    match_confidence        REAL NOT NULL DEFAULT 1.00,
    resolution_status       TEXT NOT NULL,
    created_at              TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (source_system, source_patient_id)
);

CREATE TABLE IF NOT EXISTS appointment (
    appointment_sk          INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id          TEXT NOT NULL UNIQUE,
    patient_id              TEXT NOT NULL,
    canonical_patient_key   TEXT NOT NULL REFERENCES patient(canonical_patient_key),
    department_id           TEXT NOT NULL REFERENCES department(department_id),
    doctor_id               TEXT NOT NULL REFERENCES doctor(doctor_id),
    appointment_datetime    TEXT NOT NULL,
    status                  TEXT NOT NULL,
    source_system           TEXT NOT NULL,
    etl_batch_id            TEXT,
    loaded_at               TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS visit (
    visit_sk                INTEGER PRIMARY KEY AUTOINCREMENT,
    visit_id                TEXT NOT NULL UNIQUE,
    appointment_id          TEXT REFERENCES appointment(appointment_id),
    patient_id              TEXT NOT NULL,
    canonical_patient_key   TEXT NOT NULL REFERENCES patient(canonical_patient_key),
    department_id           TEXT NOT NULL REFERENCES department(department_id),
    checkin_time            TEXT NOT NULL,
    consultation_start      TEXT,
    consultation_end        TEXT,
    visit_status            TEXT NOT NULL,
    etl_batch_id            TEXT,
    loaded_at               TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS lab_order (
    lab_order_sk            INTEGER PRIMARY KEY AUTOINCREMENT,
    lab_order_id            TEXT NOT NULL UNIQUE,
    visit_id                TEXT NOT NULL REFERENCES visit(visit_id),
    test_code               TEXT NOT NULL,
    ordered_at              TEXT NOT NULL,
    sample_collected_at     TEXT,
    result_ready_at         TEXT,
    lab_status              TEXT NOT NULL,
    updated_at              TEXT NOT NULL,
    etl_batch_id            TEXT,
    loaded_at               TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS prescription (
    prescription_sk         INTEGER PRIMARY KEY AUTOINCREMENT,
    prescription_id         TEXT NOT NULL UNIQUE,
    visit_id                TEXT NOT NULL REFERENCES visit(visit_id),
    medicine_code           TEXT NOT NULL,
    prescribed_quantity     INTEGER NOT NULL CHECK (prescribed_quantity > 0),
    prescribed_at           TEXT NOT NULL,
    prescription_status     TEXT NOT NULL,
    etl_batch_id            TEXT,
    loaded_at               TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pharmacy_dispensing (
    dispense_sk             INTEGER PRIMARY KEY AUTOINCREMENT,
    dispense_id             TEXT NOT NULL UNIQUE,
    prescription_id         TEXT NOT NULL REFERENCES prescription(prescription_id),
    medicine_code           TEXT NOT NULL,
    dispensed_quantity      INTEGER NOT NULL CHECK (dispensed_quantity >= 0),
    dispensed_at            TEXT NOT NULL,
    dispense_status         TEXT NOT NULL,
    etl_batch_id            TEXT,
    loaded_at               TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS admission (
    admission_sk            INTEGER PRIMARY KEY AUTOINCREMENT,
    admission_id            TEXT NOT NULL UNIQUE,
    patient_id              TEXT NOT NULL,
    canonical_patient_key   TEXT NOT NULL REFERENCES patient(canonical_patient_key),
    visit_id                TEXT NOT NULL REFERENCES visit(visit_id),
    ward_id                 TEXT NOT NULL,
    admitted_at             TEXT NOT NULL,
    discharged_at           TEXT,
    discharge_status        TEXT NOT NULL,
    etl_batch_id            TEXT,
    loaded_at               TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS bill (
    bill_sk                 INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_id                 TEXT NOT NULL UNIQUE,
    visit_id                TEXT NOT NULL REFERENCES visit(visit_id),
    bill_date               TEXT NOT NULL,
    consultation_charge     REAL NOT NULL DEFAULT 0.00,
    lab_charge              REAL NOT NULL DEFAULT 0.00,
    pharmacy_charge         REAL NOT NULL DEFAULT 0.00,
    discount                REAL NOT NULL DEFAULT 0.00,
    net_amount              REAL NOT NULL DEFAULT 0.00,
    calculated_net_amount   REAL NOT NULL DEFAULT 0.00,
    net_amount_variance     REAL NOT NULL DEFAULT 0.00,
    bill_status             TEXT NOT NULL,
    updated_at              TEXT NOT NULL,
    etl_batch_id            TEXT,
    loaded_at               TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS payment (
    payment_sk              INTEGER PRIMARY KEY AUTOINCREMENT,
    payment_id              TEXT NOT NULL UNIQUE,
    bill_id                 TEXT NOT NULL REFERENCES bill(bill_id),
    payment_datetime        TEXT NOT NULL,
    amount                  REAL NOT NULL CHECK (amount > 0),
    payment_mode            TEXT NOT NULL,
    payment_status          TEXT NOT NULL,
    transaction_reference   TEXT NOT NULL UNIQUE,
    updated_at              TEXT NOT NULL,
    etl_batch_id            TEXT,
    loaded_at               TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS patient_scd2 (
    patient_hist_sk         INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_patient_key   TEXT NOT NULL,
    city                    TEXT,
    phone_token             TEXT,
    gender_code             TEXT NOT NULL DEFAULT 'U',
    effective_from          TEXT NOT NULL,
    effective_to            TEXT,
    current_flag            TEXT NOT NULL DEFAULT 'Y' CHECK (current_flag IN ('Y', 'N')),
    change_reason           TEXT
);

CREATE TABLE IF NOT EXISTS department_scd2 (
    dept_hist_sk            INTEGER PRIMARY KEY AUTOINCREMENT,
    department_id           TEXT NOT NULL,
    department_name         TEXT NOT NULL,
    department_type         TEXT NOT NULL,
    active_flag             TEXT NOT NULL,
    effective_from          TEXT NOT NULL,
    effective_to            TEXT,
    current_flag            TEXT NOT NULL DEFAULT 'Y' CHECK (current_flag IN ('Y', 'N')),
    change_reason           TEXT
);

CREATE TABLE IF NOT EXISTS doctor_scd2 (
    doctor_hist_sk          INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id               TEXT NOT NULL,
    department_id           TEXT NOT NULL,
    specialty               TEXT NOT NULL,
    active_flag             TEXT NOT NULL,
    effective_from          TEXT NOT NULL,
    effective_to            TEXT,
    current_flag            TEXT NOT NULL DEFAULT 'Y' CHECK (current_flag IN ('Y', 'N')),
    change_reason           TEXT
);

CREATE TABLE IF NOT EXISTS etl_run_control (
    run_id          TEXT PRIMARY KEY,
    batch_id        TEXT NOT NULL,
    source_name     TEXT NOT NULL,
    load_mode       TEXT NOT NULL,
    start_time      TEXT NOT NULL,
    end_time        TEXT,
    status          TEXT NOT NULL,
    rows_read       INTEGER NOT NULL DEFAULT 0,
    rows_inserted   INTEGER NOT NULL DEFAULT 0,
    rows_updated    INTEGER NOT NULL DEFAULT 0,
    rows_rejected   INTEGER NOT NULL DEFAULT 0,
    error_summary   TEXT
);

CREATE TABLE IF NOT EXISTS etl_watermarks (
    source_name         TEXT PRIMARY KEY,
    watermark_column    TEXT NOT NULL,
    last_watermark      TEXT NOT NULL,
    updated_at          TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS quarantine_records (
    quarantine_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id            TEXT NOT NULL,
    source_table        TEXT NOT NULL,
    source_record_id    TEXT NOT NULL,
    source_system       TEXT NOT NULL,
    reason_code         TEXT NOT NULL,
    severity            TEXT NOT NULL,
    details             TEXT,
    logged_at           TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dq_batch_scorecard (
    scorecard_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id            TEXT NOT NULL,
    source_table        TEXT NOT NULL,
    total_records       INTEGER NOT NULL,
    accepted_records    INTEGER NOT NULL,
    rejected_records    INTEGER NOT NULL,
    duplicate_records   INTEGER NOT NULL,
    unresolved_records  INTEGER NOT NULL,
    late_arriving       INTEGER NOT NULL DEFAULT 0,
    warning_count       INTEGER NOT NULL DEFAULT 0,
    critical_failures   INTEGER NOT NULL DEFAULT 0,
    gate_status         TEXT NOT NULL,
    evaluated_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS cdc_audit_log (
    cdc_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    seq_no          INTEGER NOT NULL,
    entity_name     TEXT NOT NULL,
    record_key      TEXT NOT NULL,
    operation       TEXT NOT NULL,
    status          TEXT NOT NULL,
    event_time      TEXT NOT NULL,
    processed_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (seq_no, entity_name, record_key)
);

CREATE TABLE IF NOT EXISTS recovery_audit_log (
    recovery_id      TEXT PRIMARY KEY,
    target_batch_id  TEXT NOT NULL,
    dataset_name     TEXT NOT NULL,
    date_from        TEXT,
    date_to          TEXT,
    rows_reprocessed INTEGER NOT NULL DEFAULT 0,
    status           TEXT NOT NULL,
    executed_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
