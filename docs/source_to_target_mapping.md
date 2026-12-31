# Source-to-Target Mapping & Business Grain Specification

**Owner:** Apurva (Student 1 — Data Discovery, Identity Resolution & Cleaning)  
**Missions Covered:** Mission A (Source Profiling & Data Discovery) & Mission B (Cleaning and Patient Identity Resolution)

---

## 1. Source Datasets, Business Grain & Target Warehouse Tables

| Source File | Source System(s) | Business Grain (1 Row Represents) | Natural / Source Key | Target Warehouse Table | Load Strategy |
|---|---|---|---|---|---|
| `department_master.csv` | HIS_MASTER | One hospital department | `department_id` | `department` (SCD Type 2: `department_scd2`) | Full + CDC |
| `doctor_master.csv` | HIS_MASTER | One physician/practitioner profile | `doctor_id` | `doctor` | Full |
| `patient_master.csv` | HIS_OPD, HIS_IPD, ER_REG, WEB_PORTAL, PARTNER_CLINIC | One patient registration record per source export | `(source_system, patient_id)` | `patient` + `patient_xref` + `patient_scd2` | Full + Incremental (`updated_at`) + CDC |
| `appointments.csv` | OPD_SYS, WEB_PORTAL, ER_TRIAGE, IPD_DESK, MOBILE_APP | One scheduled appointment booking | `appointment_id` | `appointment` | Full |
| `visits.csv` | HIS_OPD, HIS_ER, HIS_IPD | One clinical encounter / visit | `visit_id` | `visit` | Full |
| `lab_orders.csv` | LIS_LAB | One diagnostic test order per visit | `lab_order_id` | `lab_order` | Full + Incremental (`updated_at`) |
| `prescriptions.csv` | HIS_EHR | One medicine line item prescribed during a visit | `prescription_id` | `prescription` | Full |
| `pharmacy_dispensing.csv` | PHARMACY_POS | One pharmacy dispensing transaction | `dispense_id` | `pharmacy_dispensing` | Full |
| `admissions_discharge.csv` | IPD_ADT | One inpatient admission-to-discharge episode | `admission_id` | `admission` | Full |
| `bills.csv` | BILLING_SYS | One visit invoice / bill header | `bill_id` | `bill` | Full + Incremental (`updated_at`) |
| `payments.csv` | PAYMENT_GW | One payment attempt / settlement transaction | `payment_id` (`transaction_reference` unique for SUCCESS) | `payment` | Full + Incremental (`updated_at`) |

---

## 2. Classification Policy (No Silent Drops)

Every source row is explicitly classified into one of four outcomes:
- **ACCEPTED / CLEAN**: Passed all critical rules; promoted to warehouse staging and target table.
- **CORRECTED**: Deterministic standardization applied (date format parsing, city/gender/status normalization, recomputed `net_amount` flagged when marked `PENDING_REVIEW`).
- **QUARANTINED**: Critical validation failure (null PK, invalid FK, impossible chronology, negative payment amount, duplicate transaction key, prescription/medicine mismatch). Stored in `quarantine_records` and exported CSVs with explicit `reason_code` and `rule_severity`.
- **UNRESOLVED**: Ambiguous patient identity match (e.g., same `name_token` only, or same `patient_id` across two systems with conflicting DOB/gender/phone). Never auto-merged; routed to `quarantine_records` / `identity_review_queue` for steward resolution.

---

## 3. Patient Identity Resolution Rules (Mission B)

1. **Exact Source Key Match (Deduplicate):** Same `(source_system, patient_id)` + matching `dob` + matching `phone_token` → keep record with latest `updated_at` (tie-break: complete attributes).
2. **Cross-System Person Match (Auto-Link to Canonical Key):** Different `patient_id` or `source_system`, **AND** matching `dob` **AND** matching standardized `gender_code` **AND** matching `phone_token` → assign same surrogate `canonical_patient_key` in `patient_xref` (`match_rule = 'DOB_GENDER_PHONE_EXACT'`, `match_confidence = 1.0`).
3. **Identity Collision (Incident 13 — NEVER Merge):** Same `patient_id` reused across two source systems with conflicting `dob` OR conflicting `phone_token` → assign separate canonical keys (suffix source namespace if accepted as distinct person) OR quarantine the colliding partner record under `REASON_CODE = 'IDENTITY_COLLISION_REVIEW'`.
4. **Name-Only Similarity (NEVER Auto-Merge):** Matching `name_token` ONLY with different `dob`/`phone_token` → assign distinct canonical keys and log an `UNRESOLVED_NAME_ONLY_MATCH` exception for manual review.
5. **No PII Policy:** All personal fields are synthetic tokens (`NAME_TOK_XXXXX`, `PH_XXXXXX`). Analytical views expose only `canonical_patient_key` and operational attributes.

---

## 4. Standardization Rules

| Field | Transformation |
|---|---|
| Column names | `snake_case`, trimmed lowercase |
| Dates / Timestamps | Parsed across `%Y-%m-%d %H:%M:%S`, `%d/%m/%Y %H:%M`, `%d-%b-%Y %H:%M:%S`, `%Y/%m/%d %H:%M`, `%Y-%m-%d`, `%d/%m/%Y`, `%d-%m-%Y` → ISO `YYYY-MM-DD HH:MM:SS` |
| `gender_code` | `M/m/Male/MALE` → `M`; `F/f/Female/FEMALE` → `F`; `O/o/Other` → `O`; else `U` |
| `city` | Trimmed Title Case; `Bangalore`/`Bombay` mapped to `Bengaluru`/`Mumbai`; `New Delhi` → `Delhi` |
| `appointment.status` | `completed/Done/COMPLETE` → `COMPLETED`; `no-show/No Show/NOSHOW` → `NO_SHOW`; `canceled/Cancelled/CANCEL` → `CANCELLED`; `scheduled/Booked` → `SCHEDULED` |
| Financial fields | Rounded to 2 decimal places (`DECIMAL(12,2)`) |
