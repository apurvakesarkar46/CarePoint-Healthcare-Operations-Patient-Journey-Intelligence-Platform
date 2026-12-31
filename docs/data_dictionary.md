# CarePoint Data Warehouse — Data Dictionary (Mission C)

**Owner:** Zaid (Student 2 — MySQL Warehouse, Schema, Constraints & Extensions)  
**Target Engine:** MySQL 8.0 (`InnoDB`, `utf8mb4_unicode_ci`) with strict ANSI/SQLite parity mirror (`sql/sqlite_schema.sql`).

---

## Core Dimension & Fact Tables

### 1. `department`
- **Grain:** One row per hospital department.
- **Keys:** PK `department_sk`, UK `department_id`.
- **Constraints:** `CHECK (active_flag IN ('Y', 'N'))`.

### 2. `doctor`
- **Grain:** One row per physician/practitioner.
- **Keys:** PK `doctor_sk`, UK `doctor_id`, FK `department_id -> department(department_id)`.

### 3. `patient`
- **Grain:** One row per deduplicated canonical patient identity (synthetic tokens only, zero real PII).
- **Keys:** PK `patient_sk`, UK `canonical_patient_key`.
- **Constraints:** `CHECK (gender_code IN ('M','F','O','U'))`.
- **Important Columns:** `canonical_patient_key`, `primary_patient_id`, `name_token`, `dob`, `gender_code`, `phone_token`, `city`, `registration_date`, `source_system`, `updated_at`, `is_active`, `etl_batch_id`.

### 4. `patient_xref`
- **Grain:** One row per `(source_system, source_patient_id)` mapping to a canonical patient key.
- **Keys:** PK `xref_sk`, UK `(source_system, source_patient_id)`, FK `canonical_patient_key -> patient(canonical_patient_key)`.

### 5. `appointment`
- **Grain:** One row per unique scheduled appointment booking.
- **Keys:** PK `appointment_sk`, UK `appointment_id`, FKs to `patient`, `department`, `doctor`.
- **Indexes:** `(department_id, appointment_datetime)`, `(canonical_patient_key)`, `(status)`.

### 6. `visit`
- **Grain:** One row per clinical encounter / visit (either converted from appointment or `WALK_IN`).
- **Keys:** PK `visit_sk`, UK `visit_id`, nullable FK `appointment_id -> appointment`, FKs to `patient`, `department`.
- **Indexes:** `(department_id, checkin_time)`, `(canonical_patient_key)`, `(appointment_id)`.

### 7. `lab_order`
- **Grain:** One row per diagnostic laboratory test order for a visit.
- **Keys:** PK `lab_order_sk`, UK `lab_order_id`, FK `visit_id -> visit`.
- **Indexes:** `(visit_id)`, `(lab_status, ordered_at)`, `(updated_at)`.

### 8. `prescription`
- **Grain:** One row per prescribed medicine line item in a visit.
- **Keys:** PK `prescription_sk`, UK `prescription_id`, FK `visit_id -> visit`.
- **Constraints:** `CHECK (prescribed_quantity > 0)`.

### 9. `pharmacy_dispensing`
- **Grain:** One row per pharmacy dispensing transaction linked to a prescription.
- **Keys:** PK `dispense_sk`, UK `dispense_id`, FK `prescription_id -> prescription`.
- **Constraints:** `CHECK (dispensed_quantity >= 0)`.

### 10. `admission`
- **Grain:** One row per inpatient admission-to-discharge episode.
- **Keys:** PK `admission_sk`, UK `admission_id`, FKs to `patient` and `visit`.

### 11. `bill`
- **Grain:** One row per finalized/revised visit invoice.
- **Keys:** PK `bill_sk`, UK `bill_id`, FK `visit_id -> visit`.
- **Important Columns:** `consultation_charge`, `lab_charge`, `pharmacy_charge`, `discount`, `net_amount`, `calculated_net_amount`, `net_amount_variance`, `bill_status`, `updated_at`.

### 12. `payment`
- **Grain:** One row per payment attempt/settlement with unique `transaction_reference`.
- **Keys:** PK `payment_sk`, UK `payment_id`, UK `transaction_reference`, FK `bill_id -> bill`.
- **Constraints:** `CHECK (amount > 0)`.

---

## Governance, SCD Type 2 & Audit Tables

| Table | Purpose |
|---|---|
| `patient_scd2`, `department_scd2`, `doctor_scd2` | SCD Type 2 history (`effective_from`, `effective_to`, `current_flag`) |
| `etl_run_control` | Run-level audit (`run_id`, `batch_id`, `source_name`, `load_mode`, `start_time`, `end_time`, `status`, `rows_read`, `rows_inserted`, `rows_updated`, `rows_rejected`, `error_summary`) |
| `etl_watermarks` | High-watermark tracking for incremental loads (`patient`, `lab_order`, `bill`, `payment`) |
| `quarantine_records` | Every rejected / duplicate / unresolved record with explicit `reason_code` and `severity` |
| `dq_batch_scorecard` | Batch-level data-quality metrics and `gate_status` (`PASSED` / `BLOCKED`) |
| `cdc_audit_log` | Deduplicated CDC event audit (`seq_no`, `entity_name`, `record_key`, `operation`, `status`) |
| `recovery_audit_log` | Controlled batch/date-range reprocessing audit log |
