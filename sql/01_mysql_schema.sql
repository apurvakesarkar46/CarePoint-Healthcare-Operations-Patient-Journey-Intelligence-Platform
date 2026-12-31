-- ============================================================================
-- CarePoint Multi-Specialty Hospital Network
-- Mission C: MySQL 8.0 Healthcare Data Warehouse Schema
-- Owner: Zaid (Student 2 — MySQL Warehouse, Schema, Constraints & Extensions)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS carepoint_dw
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE carepoint_dw;

SET FOREIGN_KEY_CHECKS = 0;

-- ---------------------------------------------------------------------------
-- 1. Dimension / Master Tables
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS department (
    department_sk       BIGINT AUTO_INCREMENT PRIMARY KEY,
    department_id       VARCHAR(20)  NOT NULL,
    department_name     VARCHAR(120) NOT NULL,
    department_type     VARCHAR(40)  NOT NULL,
    active_flag         CHAR(1)      NOT NULL DEFAULT 'Y',
    updated_at          DATETIME     NOT NULL,
    loaded_at           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_department_id UNIQUE (department_id),
    CONSTRAINT chk_dept_active CHECK (active_flag IN ('Y', 'N'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS doctor (
    doctor_sk           BIGINT AUTO_INCREMENT PRIMARY KEY,
    doctor_id           VARCHAR(20)  NOT NULL,
    doctor_token        VARCHAR(60)  NOT NULL,
    department_id       VARCHAR(20)  NOT NULL,
    specialty           VARCHAR(80)  NOT NULL,
    active_flag         CHAR(1)      NOT NULL DEFAULT 'Y',
    updated_at          DATETIME     NOT NULL,
    loaded_at           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_doctor_id UNIQUE (doctor_id),
    CONSTRAINT fk_doctor_dept FOREIGN KEY (department_id)
        REFERENCES department(department_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_doc_active CHECK (active_flag IN ('Y', 'N'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS patient (
    patient_sk              BIGINT AUTO_INCREMENT PRIMARY KEY,
    canonical_patient_key   VARCHAR(20)  NOT NULL,
    primary_patient_id      VARCHAR(30)  NOT NULL,
    name_token              VARCHAR(60)  NULL,
    dob                     DATE         NULL,
    gender_code             CHAR(1)      NOT NULL DEFAULT 'U',
    phone_token             VARCHAR(40)  NULL,
    city                    VARCHAR(80)  NULL,
    registration_date       DATE         NULL,
    source_system           VARCHAR(40)  NOT NULL,
    updated_at              DATETIME     NOT NULL,
    is_active               TINYINT(1)   NOT NULL DEFAULT 1,
    etl_batch_id            VARCHAR(40)  NULL,
    loaded_at               DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_patient_canonical UNIQUE (canonical_patient_key),
    CONSTRAINT chk_pat_gender CHECK (gender_code IN ('M', 'F', 'O', 'U'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS patient_xref (
    xref_sk                 BIGINT AUTO_INCREMENT PRIMARY KEY,
    source_system           VARCHAR(40)  NOT NULL,
    source_patient_id       VARCHAR(30)  NOT NULL,
    canonical_patient_key   VARCHAR(20)  NOT NULL,
    match_rule              VARCHAR(60)  NOT NULL,
    match_confidence        DECIMAL(4,2) NOT NULL DEFAULT 1.00,
    resolution_status       VARCHAR(30)  NOT NULL,
    created_at              DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_xref_source UNIQUE (source_system, source_patient_id),
    CONSTRAINT fk_xref_patient FOREIGN KEY (canonical_patient_key)
        REFERENCES patient(canonical_patient_key)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------------
-- 2. Operational Fact / Transaction Tables
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS appointment (
    appointment_sk          BIGINT AUTO_INCREMENT PRIMARY KEY,
    appointment_id          VARCHAR(30)  NOT NULL,
    patient_id              VARCHAR(30)  NOT NULL,
    canonical_patient_key   VARCHAR(20)  NOT NULL,
    department_id           VARCHAR(20)  NOT NULL,
    doctor_id               VARCHAR(20)  NOT NULL,
    appointment_datetime    DATETIME     NOT NULL,
    status                  VARCHAR(30)  NOT NULL,
    source_system           VARCHAR(40)  NOT NULL,
    etl_batch_id            VARCHAR(40)  NULL,
    loaded_at               DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_appointment_id UNIQUE (appointment_id),
    CONSTRAINT fk_appt_patient FOREIGN KEY (canonical_patient_key) REFERENCES patient(canonical_patient_key),
    CONSTRAINT fk_appt_dept    FOREIGN KEY (department_id)         REFERENCES department(department_id),
    CONSTRAINT fk_appt_doctor  FOREIGN KEY (doctor_id)             REFERENCES doctor(doctor_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS visit (
    visit_sk                BIGINT AUTO_INCREMENT PRIMARY KEY,
    visit_id                VARCHAR(30)  NOT NULL,
    appointment_id          VARCHAR(30)  NULL,
    patient_id              VARCHAR(30)  NOT NULL,
    canonical_patient_key   VARCHAR(20)  NOT NULL,
    department_id           VARCHAR(20)  NOT NULL,
    checkin_time            DATETIME     NOT NULL,
    consultation_start      DATETIME     NULL,
    consultation_end        DATETIME     NULL,
    visit_status            VARCHAR(30)  NOT NULL,
    etl_batch_id            VARCHAR(40)  NULL,
    loaded_at               DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_visit_id UNIQUE (visit_id),
    CONSTRAINT fk_visit_appt    FOREIGN KEY (appointment_id)        REFERENCES appointment(appointment_id),
    CONSTRAINT fk_visit_patient FOREIGN KEY (canonical_patient_key) REFERENCES patient(canonical_patient_key),
    CONSTRAINT fk_visit_dept    FOREIGN KEY (department_id)         REFERENCES department(department_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS lab_order (
    lab_order_sk            BIGINT AUTO_INCREMENT PRIMARY KEY,
    lab_order_id            VARCHAR(30)  NOT NULL,
    visit_id                VARCHAR(30)  NOT NULL,
    test_code               VARCHAR(30)  NOT NULL,
    ordered_at              DATETIME     NOT NULL,
    sample_collected_at     DATETIME     NULL,
    result_ready_at         DATETIME     NULL,
    lab_status              VARCHAR(30)  NOT NULL,
    updated_at              DATETIME     NOT NULL,
    etl_batch_id            VARCHAR(40)  NULL,
    loaded_at               DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_lab_order_id UNIQUE (lab_order_id),
    CONSTRAINT fk_lab_visit FOREIGN KEY (visit_id) REFERENCES visit(visit_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS prescription (
    prescription_sk         BIGINT AUTO_INCREMENT PRIMARY KEY,
    prescription_id         VARCHAR(30)  NOT NULL,
    visit_id                VARCHAR(30)  NOT NULL,
    medicine_code           VARCHAR(30)  NOT NULL,
    prescribed_quantity     INT          NOT NULL,
    prescribed_at           DATETIME     NOT NULL,
    prescription_status     VARCHAR(30)  NOT NULL,
    etl_batch_id            VARCHAR(40)  NULL,
    loaded_at               DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_prescription_id UNIQUE (prescription_id),
    CONSTRAINT fk_rx_visit FOREIGN KEY (visit_id) REFERENCES visit(visit_id),
    CONSTRAINT chk_rx_qty CHECK (prescribed_quantity > 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS pharmacy_dispensing (
    dispense_sk             BIGINT AUTO_INCREMENT PRIMARY KEY,
    dispense_id             VARCHAR(30)  NOT NULL,
    prescription_id         VARCHAR(30)  NOT NULL,
    medicine_code           VARCHAR(30)  NOT NULL,
    dispensed_quantity      INT          NOT NULL,
    dispensed_at            DATETIME     NOT NULL,
    dispense_status         VARCHAR(30)  NOT NULL,
    etl_batch_id            VARCHAR(40)  NULL,
    loaded_at               DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_dispense_id UNIQUE (dispense_id),
    CONSTRAINT fk_disp_rx FOREIGN KEY (prescription_id) REFERENCES prescription(prescription_id),
    CONSTRAINT chk_disp_qty CHECK (dispensed_quantity >= 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS admission (
    admission_sk            BIGINT AUTO_INCREMENT PRIMARY KEY,
    admission_id            VARCHAR(30)  NOT NULL,
    patient_id              VARCHAR(30)  NOT NULL,
    canonical_patient_key   VARCHAR(20)  NOT NULL,
    visit_id                VARCHAR(30)  NOT NULL,
    ward_id                 VARCHAR(30)  NOT NULL,
    admitted_at             DATETIME     NOT NULL,
    discharged_at           DATETIME     NULL,
    discharge_status        VARCHAR(30)  NOT NULL,
    etl_batch_id            VARCHAR(40)  NULL,
    loaded_at               DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_admission_id UNIQUE (admission_id),
    CONSTRAINT fk_adm_patient FOREIGN KEY (canonical_patient_key) REFERENCES patient(canonical_patient_key),
    CONSTRAINT fk_adm_visit   FOREIGN KEY (visit_id)              REFERENCES visit(visit_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS bill (
    bill_sk                 BIGINT AUTO_INCREMENT PRIMARY KEY,
    bill_id                 VARCHAR(30)    NOT NULL,
    visit_id                VARCHAR(30)    NOT NULL,
    bill_date               DATE           NOT NULL,
    consultation_charge     DECIMAL(12,2)  NOT NULL DEFAULT 0.00,
    lab_charge              DECIMAL(12,2)  NOT NULL DEFAULT 0.00,
    pharmacy_charge         DECIMAL(12,2)  NOT NULL DEFAULT 0.00,
    discount                DECIMAL(12,2)  NOT NULL DEFAULT 0.00,
    net_amount              DECIMAL(12,2)  NOT NULL DEFAULT 0.00,
    calculated_net_amount   DECIMAL(12,2)  NOT NULL DEFAULT 0.00,
    net_amount_variance     DECIMAL(12,2)  NOT NULL DEFAULT 0.00,
    bill_status             VARCHAR(30)    NOT NULL,
    updated_at              DATETIME       NOT NULL,
    etl_batch_id            VARCHAR(40)    NULL,
    loaded_at               DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_bill_id UNIQUE (bill_id),
    CONSTRAINT fk_bill_visit FOREIGN KEY (visit_id) REFERENCES visit(visit_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS payment (
    payment_sk              BIGINT AUTO_INCREMENT PRIMARY KEY,
    payment_id              VARCHAR(30)    NOT NULL,
    bill_id                 VARCHAR(30)    NOT NULL,
    payment_datetime        DATETIME       NOT NULL,
    amount                  DECIMAL(12,2)  NOT NULL,
    payment_mode            VARCHAR(30)    NOT NULL,
    payment_status          VARCHAR(30)    NOT NULL,
    transaction_reference   VARCHAR(60)    NOT NULL,
    updated_at              DATETIME       NOT NULL,
    etl_batch_id            VARCHAR(40)    NULL,
    loaded_at               DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_payment_id UNIQUE (payment_id),
    CONSTRAINT uq_payment_txn_ref UNIQUE (transaction_reference),
    CONSTRAINT fk_payment_bill FOREIGN KEY (bill_id) REFERENCES bill(bill_id),
    CONSTRAINT chk_pay_amount CHECK (amount > 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------------
-- 3. Governance, Audit, Run-Control, Watermark & Quarantine Tables
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS etl_run_control (
    run_id          VARCHAR(60)  PRIMARY KEY,
    batch_id        VARCHAR(40)  NOT NULL,
    source_name     VARCHAR(60)  NOT NULL,
    load_mode       VARCHAR(20)  NOT NULL,
    start_time      DATETIME     NOT NULL,
    end_time        DATETIME     NULL,
    status          VARCHAR(20)  NOT NULL,
    rows_read       INT          NOT NULL DEFAULT 0,
    rows_inserted   INT          NOT NULL DEFAULT 0,
    rows_updated    INT          NOT NULL DEFAULT 0,
    rows_rejected   INT          NOT NULL DEFAULT 0,
    error_summary   TEXT         NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS etl_watermarks (
    source_name         VARCHAR(60) PRIMARY KEY,
    watermark_column    VARCHAR(40) NOT NULL,
    last_watermark      DATETIME    NOT NULL,
    updated_at          DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS quarantine_records (
    quarantine_id       BIGINT AUTO_INCREMENT PRIMARY KEY,
    batch_id            VARCHAR(40)  NOT NULL,
    source_table        VARCHAR(60)  NOT NULL,
    source_record_id    VARCHAR(100) NOT NULL,
    source_system       VARCHAR(40)  NOT NULL,
    reason_code         VARCHAR(60)  NOT NULL,
    severity            VARCHAR(20)  NOT NULL,
    details             TEXT         NULL,
    logged_at           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dq_batch_scorecard (
    scorecard_id        BIGINT AUTO_INCREMENT PRIMARY KEY,
    batch_id            VARCHAR(40)  NOT NULL,
    source_table        VARCHAR(60)  NOT NULL,
    total_records       INT          NOT NULL,
    accepted_records    INT          NOT NULL,
    rejected_records    INT          NOT NULL,
    duplicate_records   INT          NOT NULL,
    unresolved_records  INT          NOT NULL,
    late_arriving       INT          NOT NULL DEFAULT 0,
    warning_count       INT          NOT NULL DEFAULT 0,
    critical_failures   INT          NOT NULL DEFAULT 0,
    gate_status         VARCHAR(20)  NOT NULL,
    evaluated_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS cdc_audit_log (
    cdc_id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    seq_no          BIGINT       NOT NULL,
    entity_name     VARCHAR(40)  NOT NULL,
    record_key      VARCHAR(60)  NOT NULL,
    operation       VARCHAR(10)  NOT NULL,
    status          VARCHAR(20)  NOT NULL,
    event_time      DATETIME     NOT NULL,
    processed_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_cdc_seq_op UNIQUE (seq_no, entity_name, record_key)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS recovery_audit_log (
    recovery_id     VARCHAR(60)  PRIMARY KEY,
    target_batch_id VARCHAR(40)  NOT NULL,
    dataset_name    VARCHAR(60)  NOT NULL,
    date_from       DATE         NULL,
    date_to         DATE         NULL,
    rows_reprocessed INT         NOT NULL DEFAULT 0,
    status          VARCHAR(20)  NOT NULL,
    executed_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

SET FOREIGN_KEY_CHECKS = 1;
