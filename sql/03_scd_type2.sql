-- ============================================================================
-- CarePoint Healthcare Data Warehouse — Extension A: SCD Type 2 History Tables
-- Owner: Zaid (Student 2)
-- Preserves historical attribute changes using effective_from, effective_to,
-- and current_flag for Patient, Department, and Doctor dimensions.
-- ============================================================================

USE carepoint_dw;

CREATE TABLE IF NOT EXISTS patient_scd2 (
    patient_hist_sk         BIGINT AUTO_INCREMENT PRIMARY KEY,
    canonical_patient_key   VARCHAR(20)  NOT NULL,
    city                    VARCHAR(80)  NULL,
    phone_token             VARCHAR(40)  NULL,
    gender_code             CHAR(1)      NOT NULL DEFAULT 'U',
    effective_from          DATETIME     NOT NULL,
    effective_to            DATETIME     NULL,
    current_flag            CHAR(1)      NOT NULL DEFAULT 'Y',
    change_reason           VARCHAR(80)  NULL,
    CONSTRAINT chk_pat_scd_flag CHECK (current_flag IN ('Y', 'N')),
    INDEX idx_pat_scd2_lookup (canonical_patient_key, current_flag)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS department_scd2 (
    dept_hist_sk        BIGINT AUTO_INCREMENT PRIMARY KEY,
    department_id       VARCHAR(20)  NOT NULL,
    department_name     VARCHAR(120) NOT NULL,
    department_type     VARCHAR(40)  NOT NULL,
    active_flag         CHAR(1)      NOT NULL,
    effective_from      DATETIME     NOT NULL,
    effective_to        DATETIME     NULL,
    current_flag        CHAR(1)      NOT NULL DEFAULT 'Y',
    change_reason       VARCHAR(80)  NULL,
    CONSTRAINT chk_dept_scd_flag CHECK (current_flag IN ('Y', 'N')),
    INDEX idx_dept_scd2_lookup (department_id, current_flag)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS doctor_scd2 (
    doctor_hist_sk      BIGINT AUTO_INCREMENT PRIMARY KEY,
    doctor_id           VARCHAR(20)  NOT NULL,
    department_id       VARCHAR(20)  NOT NULL,
    specialty           VARCHAR(80)  NOT NULL,
    active_flag         CHAR(1)      NOT NULL,
    effective_from      DATETIME     NOT NULL,
    effective_to        DATETIME     NULL,
    current_flag        CHAR(1)      NOT NULL DEFAULT 'Y',
    change_reason       VARCHAR(80)  NULL,
    CONSTRAINT chk_doc_scd_flag CHECK (current_flag IN ('Y', 'N')),
    INDEX idx_doc_scd2_lookup (doctor_id, current_flag)
) ENGINE=InnoDB;
