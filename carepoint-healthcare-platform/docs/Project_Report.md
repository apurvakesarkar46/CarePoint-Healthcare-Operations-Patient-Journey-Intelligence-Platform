# CarePoint Healthcare Operations & Patient Journey Intelligence Platform
## Final Capstone Project Report

**Course / Event:** Day 10 — Healthcare Data Engineering Hackathon  
**Team Members:** Apurva (Student 1), Zaid (Student 2), Adarsh (Student 3), Anmol (Student 4), Srawan (Student 5)  
**Compliance:** 100% Synthetic Data (Zero Real PII / Clinical Diagnosis) • Zero Cloud Dependencies • Local Execution

---

## 1. Executive Summary

CarePoint Multi-Specialty Hospital Network operates OPD, IPD, Emergency, Diagnostic Laboratory, Pharmacy, and Billing departments that export operational data independently at staggered intervals. This causes duplicated patient identities, unlinked appointments and visits, late lab results, prescription-to-dispensing mismatches, and billing reconciliation gaps.

Our team engineered a **modular, idempotent, auditable local Healthcare Data Platform** integrating **11 CSV source datasets (46,600 raw rows)** plus **5 Day-2 incremental, incident, and CDC feeds**. Every raw record is preserved read-only, profiled, standardized, validated against strict relational and business rules, routed to either the trusted warehouse or an explicit quarantine table, reconciled end-to-end, queried by **14 SQL BI queries**, and surfaced in an executive management dashboard with complete KPI-to-SQL lineage.

---

## 2. Business Objectives & Mission Fulfillment

| Mission / Extension | Owner | Deliverable Summary | Status |
|---|---|---|---|
| **Mission A** — Source Profiling & Discovery | Apurva | Profiled 11 CSVs (46,600 rows): row counts, dtypes, null %, duplicates, non-ISO dates, invalid statuses, FK anomalies, business grain & source-to-target mapping | **Complete** |
| **Mission B** — Cleaning & Patient Identity Resolution | Apurva | Multi-format date parsing, status/gender/city normalization, deterministic `DOB + gender + phone_token` cross-system matching (`patient_xref`), zero name-only merges, collision guard, quarantine with `reason_code` | **Complete** |
| **Mission C** — Relational Data Warehouse | Zaid | MySQL 8.0 DDL (`sql/01_mysql_schema.sql`), staging-and-publish procedure, 12 core + 6 governance + 3 SCD2 tables, PK/FK/UNIQUE/CHECK constraints, surrogate keys, 21 indexes, ER diagram & data dictionary | **Complete** |
| **Mission D** — Modular Python ETL Pipeline | Adarsh | Separated `extract.py`, `transform.py`, `load.py`, `run_control.py`, `watermark_manager.py`, YAML config, structured logging, full + incremental (`updated_at`) loading for 4 datasets, idempotent reruns | **Complete** |
| **Mission E** — Patient Journey & Reconciliation | Anmol | Integrated `vw_patient_journey`, `vw_bill_payment_reconciliation`, `vw_rx_dispense_reconciliation`; flagged walk-ins, missed bookings, partial/excess dispensing, unpaid/partial/paid/overpaid/orphan payments, IPD pending discharges | **Complete** |
| **Mission F** — Data Quality Framework | Srawan | Critical & Warning rule catalog, batch-level DQ scorecard (`dq_batch_scorecard`), publication gate blocking corrupted batches, corrected rerun proof | **Complete** |
| **Mission G** — SQL Business Intelligence | Anmol | **14** SQL BI queries (`Q01`–`Q14`, covering all 12 mandatory + 2 bonus) executed directly against warehouse views/tables | **Complete** |
| **Mission H** — Management Dashboard | Anmol | Offline HTML Executive Dashboard + interactive Streamlit app with 8 KPI tiles, 6 charts, department scorecard, data freshness, ETL status, DQ gate badge & KPI-to-SQL traceability | **Complete** |
| **Incident Cards (#13–#19)** | Srawan | **All 7 of 7** simulated, safeguarded, rerun safely, and evidenced in JSON/warehouse logs | **7/7 Passed** |
| **Ext A** — SCD Type 2 History | Zaid | `patient_scd2`, `department_scd2`, `doctor_scd2` with `effective_from`, `effective_to`, `current_flag` | **Complete** |
| **Ext B** — Incremental CDC Simulation | Adarsh | Sequence-ordered `INSERT`, `UPDATE`, `DELETE` JSON stream with duplicate sequence suppression (`cdc_audit_log`) | **Complete** |
| **Ext C** — KPI Data Lineage | Srawan | End-to-end trace: KPI → BI SQL → View/Table → Raw CSV → Source Record → ETL `run_id` | **Complete** |
| **Ext D** — Performance Engineering | Zaid | Before vs After indexing latency & `EXPLAIN` plan comparison (`Q1` speedup: **1.27x**, -21.6%) | **Complete** |
| **Ext E** — PySpark Comparison | Adarsh | Graceful PySpark detector + Pandas 8,500-row baseline (**4.08 ms**) for scale-up plan | **Complete** |
| **Ext F** — Automated Testing | Srawan | 18 unit & integration `pytest` cases — **18/18 PASSED** in 0.74s | **Complete** |
| **Ext G** — Controlled Recovery | Adarsh | Date-range bill reprocessing (`2026-11-10` to `2026-11-15`: 1,109 rows audited, 0 dups) | **Complete** |

---

## 3. System Architecture & Data Model

### 3.1 End-to-End Platform Architecture
![CarePoint Architecture Diagram](architecture_diagram.png)

### 3.2 Relational Entity-Relationship Diagram (Mission C)
![CarePoint ER Diagram](er_diagram.png)

**Database Engine Transparency Note:** All canonical DDL, staging-and-publish procedures, SCD Type 2 tables, performance index scripts, and `Q01`–`Q14` BI queries are authored in **MySQL 8.0** syntax (`sql/01_mysql_schema.sql`–`sql/06_patient_journey_views.sql`). Because the sandbox container did not have outbound Ubuntu apt access to install `mariadb-server`, the bundled live execution logs, warehouse snapshot (`outputs/carepoint_dw.sqlite`), and screenshots were executed on the strict **SQLite 3.45 parity mirror** (`PRAGMA foreign_keys = ON`, `UNIQUE`, `CHECK`, indexes, views, and transactions enforced). Setting `DB_ENGINE=mysql` runs the exact same codebase on a local MySQL 8.0 server.

---

## 4. Synthetic Dataset Scale & Source Profiling Results (Mission A)

| Dataset | Raw Rows | Clean Rows Loaded | Primary Key | Notes & Injected Defects |
|---|---:|---:|---|---|
| `department_master.csv` | 10 | 10 | `department_id` | 1 inactive legacy dept (`DEPT10`) |
| `doctor_master.csv` | 44 | 44 | `doctor_id` | Active/inactive doctor flags |
| `patient_master.csv` | 5,251 | 5,032* | `canonical_patient_key` | 120 exact dups, 95 cross-system dups, 20 name-only ambiguities, 15 Incident 13 collisions, 5 null PKs |
| `appointments.csv` | 8,500 | 8,250 | `appointment_id` | 110 dups, 80 unknown patients, 35 inactive/bad depts, 25 bad status variants |
| `visits.csv` | 6,503 | 6,420 | `visit_id` | 30 unmatched appts, 28 invalid chronology (`end < start`), 25 dups |
| `lab_orders.csv` | 4,165 | 4,050 | `lab_order_id` | 65 missing/invalid visit FKs, 30 dups, 20 invalid chronology, late >24h results |
| `prescriptions.csv` | 4,800 | 4,700 | `prescription_id` | 45 dups, 35 zero/negative quantities, 20 invalid visit FKs |
| `pharmacy_dispensing.csv` | 4,497 | 4,407 | `dispense_id` | Partial/excess dispensing, 30 medicine mismatches, 40 orphan Rx, 20 dups |
| `admissions_discharge.csv` | 1,395 | 1,340 | `admission_id` | 30 missing visit FKs, 25 invalid stay durations (`discharged < admitted`) |
| `bills.csv` | 5,600 | 5,500 | `bill_id` | 60 dups, 40 revisions, ~2.5% math variance corrected in staging |
| `payments.csv` | 5,835 | 5,685 | `payment_id` | 90 duplicate `transaction_reference`, 45 orphan bills, 15 negative amounts |
| **TOTAL** | **46,600** | **50,563** incl. `patient_xref` | — | **1,245 quarantined/review records logged with reason codes** |

*\*5,020 initial canonical patients + 10 Day-2 incremental inserts + 2 CDC stream inserts = 5,032 final canonical patients (`patient_xref`: 5,123 mappings).*

---

## 5. Reconciliation & Key Analytical Findings (Missions E, G & H)

### 5.1 Financial & Pharmacy Reconciliation
- **Total Billed Revenue:** **₹14,879,570.53** across 5,500 finalized/revised bills
- **Total Successful Payments Collected:** **₹12,217,922.62** (**82.1% collection rate**)
- **Bill Reconciliation Status:** 3,903 `FULLY_PAID` • 720 `PARTIALLY_PAID` • 662 `UNPAID` • 215 `OVERPAID` • 45 orphan payments quarantined
- **Prescription vs Dispensing:** 3,673 `EXACT_DISPENSE` • 491 `PARTIAL_DISPENSE` • 243 `EXCESS_DISPENSE` • 293 `NOT_DISPENSED`
- **Patient Journey Linkage:** 4,333 appointments without visits (scheduled/cancelled/no-show) • 2,503 walk-in/emergency visits • 185 pending IPD discharges

### 5.2 Executive Management Dashboard
![CarePoint Executive Dashboard](screenshots/01_executive_dashboard_top.png)

Every KPI on the dashboard (`5,032` canonical patients, `8,250` appointments, `6,260` completed visits, `33.5%` no-show/cancel rate, `36.6 min` avg wait time, `379` pending lab orders, `82.1%` payment collection rate, `103.7 hrs` avg inpatient stay) traces directly to a documented SQL query (`Q01`–`Q14`) and underlying warehouse tables.

---

## 6. Limitations & Production Scale-Up Plan

1. **Database Engine Runtime:** Local execution mirrored MySQL 8.0 on SQLite 3.45 due to sandbox package mirror restrictions. Production deployment switches `DB_ENGINE=mysql` with zero code changes.
2. **Dataset Volume (46.6K rows vs Hospital Network 10M+ rows):** Python/Pandas processes 46.6K rows in ~6 seconds. For 1M–100M+ rows:
   - Use chunked CSV/Parquet ingestion (`pd.read_csv(..., chunksize=100000)` or `PySpark` — Extension E baseline captured: 8,500 rows in `4.08 ms` Pandas).
   - Partition MySQL fact tables (`visit`, `lab_order`, `bill`, `payment`) by `RANGE (YEAR/MONTH)` on business dates.
   - Replace in-memory upsert comparison maps with MySQL `INSERT ... ON DUPLICATE KEY UPDATE` via staged `LOAD DATA LOCAL INFILE`.
   - Schedule DAG orchestration locally via cron/Airflow with automated alerting on `dq_batch_scorecard.gate_status = 'BLOCKED'`.

---

## 7. Team Contribution Summary

- **Apurva (Student 1):** Synthetic data generator (11 CSVs + Day-2/CDC feeds), Mission A source profiling, Mission B cleaning, identity resolution (zero name-only merges, collision guard), quarantine classification, `docs/source_to_target_mapping.md`.
- **Zaid (Student 2):** Mission C MySQL 8.0 schema, staging-and-publish SQL, SQLite parity mirror, dual-engine DB adapter, Extension A SCD Type 2, Extension D 21 indexes & `EXPLAIN` benchmark, ER diagram & data dictionary.
- **Adarsh (Student 3):** Mission D modular ETL (`extract`, `transform`, `load`, `run_control`, `watermark_manager`, `pipeline`), YAML config, structured logging, idempotent reruns, Extension B CDC processor, Extension E PySpark comparison, Extension G controlled recovery.
- **Anmol (Student 4):** Mission E patient journey & reconciliation engine, Mission G 14 SQL BI queries (`Q01`–`Q14`), Mission H offline Executive HTML Dashboard + interactive Streamlit dashboard (`dashboard/app.py`).
- **Srawan (Student 5):** Mission F DQ framework & publication gate, all 7 incident cards (#13–#19), Extension C KPI data lineage, Extension F 18 automated `pytest` tests, `run_pipeline.py` orchestrator, architecture diagram, Project & Testing Reports, screenshots, and single canonical `README.md`.
