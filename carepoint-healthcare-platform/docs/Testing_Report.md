# CarePoint Healthcare Operations & Patient Journey Intelligence Platform
## Comprehensive Testing, Data Quality & Incident Verification Report

**Owner / QA Lead:** Srawan (Student 5 — DQ, Incidents, Testing, Docs & Integration Lead)  
**Test Framework:** `pytest 9.2.0` on Python `3.12.16`  
**Overall Test Result:** **18 / 18 PASSED (100%) in 0.74s** • **All 7 / 7 Incident Cards PASSED** • **Idempotency VERIFIED**

---

## 1. Automated Test Suite Summary (`tests/test_carepoint_pipeline.py`)

| # | Test Case | Category | Assertion / Verification | Status |
|---|---|---|---|---|
| 1 | `test_parse_timestamp_multiple_formats` | Unit (Cleaning) | Parses ISO, `dd/mm/YYYY`, `dd-Mon-YYYY`, `dd-mm-YYYY`, and `None` safely | **PASS** |
| 2 | `test_standardize_patient_gender_and_city` | Unit (Cleaning) | Normalizes `Female`→`F`, `male`→`M`, `Bangalore`→`Bengaluru`, `BOMBAY`→`Mumbai` | **PASS** |
| 3 | `test_identity_resolution_never_merges_name_only` | Unit (Identity) | Same `name_token` with differing DOB/phone remains 2 canonical keys + logs `UNRESOLVED_NAME_ONLY_MATCH` | **PASS** |
| 4 | `test_identity_resolution_blocks_collision` | Unit (Identity) | Reused `patient_id` with conflicting DOB/phone blocked + logged `IDENTITY_COLLISION_REVIEW` | **PASS** |
| 5 | `test_identity_resolution_links_same_person_across_systems` | Unit (Identity) | Matching `dob + gender + phone_token` links `HIS_OPD` + `ER_REG` to 1 canonical key | **PASS** |
| 6 | `test_quality_gate_blocks_corrupted_batch_and_passes_clean` | Unit (DQ Gate) | Negative amount / NULL PK blocks publication; clean rerun passes gate | **PASS** |
| 7 | `test_warehouse_scale_exceeds_hackathon_minimums` | Integration (Scale) | Verifies `patient>=5000`, `appt>=8000`, `visit>=6000`, `bill>=5000`, `payment>=5000` | **PASS** |
| 8 | `test_warehouse_foreign_key_constraint_enforced` | Integration (DDL) | Orphan payment FK and negative Rx `CHECK` raise `IntegrityError` | **PASS** |
| 9 | `test_warehouse_zero_bad_chronology_in_trusted_tables` | Integration (DQ) | 0 visits (`end<start`), 0 admissions (`discharge<admit`), 0 labs (`ready<ordered`) | **PASS** |
| 10 | `test_warehouse_zero_negative_payments` | Integration (DQ) | 0 rows with `payment.amount <= 0` in warehouse | **PASS** |
| 11 | `test_warehouse_unique_transaction_references` | Integration (DQ) | `COUNT(*) == COUNT(DISTINCT transaction_reference)` | **PASS** |
| 12 | `test_idempotent_rerun_proof_artifact` | Integration (ETL) | Run 1 == Run 2 counts & payment sum (**₹12,217,922.62**) | **PASS** |
| 13 | `test_all_seven_incident_cards_passed` | Integration (Incidents) | All 7/7 incident cards (#13–#19) executed and passed | **PASS** |
| 14 | `test_reconciliation_totals_consistent` | Integration (Recon) | Billed/collected > 0, orphan payments quarantined, partial & excess Rx captured | **PASS** |
| 15 | `test_scd_type2_versions_exist` | Integration (Ext A) | Historical expired (`current_flag='N'`) rows exist in `patient_scd2` & `department_scd2` | **PASS** |
| 16 | `test_cdc_deduplicated_sequence_applied` | Integration (Ext B) | Duplicate CDC `seq=1003` skipped; INSERT/UPDATE/DELETE applied | **PASS** |
| 17 | `test_bi_queries_at_least_twelve_executed` | Integration (BI) | All 14 SQL BI queries (`Q01`–`Q14`) exported non-empty CSVs | **PASS** |
| 18 | `test_dashboard_and_lineage_artifacts_exist` | Integration (Gov) | Executive HTML dashboard & 3+ KPI lineage traces exist | **PASS** |

---

## 2. Idempotency Rerun Proof (Mission D)

Running the exact same full batch (`BATCH_2026_12_01_FULL`) twice produced **0 inserts and 0 updates** across all 12 warehouse tables:

| Table | Count After Run 1 | Count After Run 2 | Delta |
|---|---:|---:|---:|
| `patient` | 5,020 | 5,020 | **0** |
| `appointment` | 8,250 | 8,250 | **0** |
| `visit` | 6,420 | 6,420 | **0** |
| `bill` | 5,500 | 5,500 | **0** |
| `payment` | 5,685 | 5,685 | **0** |
| **Total Successful Payments** | **₹12,217,922.62** | **₹12,217,922.62** | **₹0.00** |

---

## 3. All 7 Real-World Incident Cards — Evidence Log

| Incident | Scenario | Safeguard & Measured Evidence | Status |
|---|---|---|---|
| **#13** | Patient Identity Collision | 15 colliding `PARTNER_CLINIC` records blocked (`IDENTITY_COLLISION_REVIEW`); 20 name-only records kept separate | **PASSED** |
| **#14** | Late Laboratory Result | Day-2 `updated_at` high-watermark load flipped 25 pending labs → `RESULT_READY` (`404 → 379` pending) + versioned 12 `patient_scd2` rows | **PASSED** |
| **#15** | Duplicate Payment File | Replayed 40 `SUCCESS` payment rows → **0 inserted, 0 updated, 40 skipped**; collection total unchanged | **PASSED** |
| **#16** | Prescription Mismatch | 40 unmatched `prescription_id` rows + 30 `MEDICINE_CODE_MISMATCH` rows quarantined prior to load | **PASSED** |
| **#17** | Partial ETL Failure | Triggered FK failure on bill batch → rolled back cleanly; restart inserted **0** duplicates across patient/appt/bill | **PASSED** |
| **#18** | Billing Correction | Revised 15 bills (+₹500 lab charge each); `vw_bill_payment_reconciliation` automatically recomputed balances | **PASSED** |
| **#19** | Invalid Chronology | 28 invalid consultations, 25 invalid stays, and 20 invalid labs quarantined → **0** negative durations in warehouse | **PASSED** |

---

## 4. Governance, DQ Scorecard & Performance Evidence

![Governance Evidence](screenshots/05_bi_dq_incidents_evidence.png)

## 5. Live Pipeline & Pytest Terminal Verification

![Pytest and Pipeline Console](screenshots/06_pytest_pipeline_terminal.png)

---

## 6. Extension Verification Summary

- **CDC Simulation (Ext B):** 6 input events (`seq` 1001–1005 with duplicate `seq=1003`) → 5 applied (`2 INSERT`, `2 UPDATE`, `1 soft DELETE`), `1 SKIPPED_DUPLICATE`.
- **Controlled Recovery (Ext G):** Reprocessed `bills` window `2026-11-10` to `2026-11-15` (`1,109` rows scanned, `0` inserted duplicates, logged in `recovery_audit_log`).
- **Index Performance Benchmark (Ext D):** `Q1_revenue_reconciliation_join` improved from **11.32 ms** to **8.88 ms** (**1.27x speedup**, **-21.6%** latency reduction) with full `EXPLAIN QUERY PLAN` traces captured in `outputs/performance_benchmark.json`.
- **KPI Data Lineage (Ext C):** Full source-to-KPI trace saved in `outputs/data_lineage.json` for Payment Collection Rate, Average Waiting Time, and Pending Lab Orders.
- **Combined 5-ZIP Integration Verification:** All 5 member ZIP archives were extracted independently into a clean temporary directory, checked for **zero overlapping paths**, confirmed to contain **exactly 1 `README.md`**, and executed end-to-end (`python3 run_pipeline.py && pytest -v`).
