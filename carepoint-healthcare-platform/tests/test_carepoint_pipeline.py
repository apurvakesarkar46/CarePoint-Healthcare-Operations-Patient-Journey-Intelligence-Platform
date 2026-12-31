"""Extension F — Automated Unit & Integration Test Suite (pytest).

Owner: Srawan (Student 5 — DQ, Incidents, Testing, Docs & Integration Lead)
Covers:
  - Transformations & standardization rules
  - Patient identity resolution (no name-only merge, collision guard)
  - Warehouse schema, PK/FK/UNIQUE/CHECK constraints
  - Idempotent reruns (zero duplicate records or double-counted payments)
  - Reconciliation logic (billing & pharmacy)
  - Data quality publication gate (blocks bad batch, passes corrected rerun)
  - All 7 incident cards (#13-#19) evidence
  - SCD Type 2 history versioning & CDC replay deduplication
  - 14 SQL BI queries output integrity
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.cleaning.cleaner import parse_timestamp, standardize_patients
from src.cleaning.identity_resolution import resolve_patient_identities
from src.etl.load import load_table_idempotent
from src.quality.dq_framework import check_publication_gate
from src.warehouse.db_adapter import WarehouseDB
from src.warehouse.schema_manager import initialize_warehouse

DW_PATH = ROOT / "outputs" / "carepoint_dw.sqlite"
OUT_DIR = ROOT / "outputs"


@pytest.fixture(scope="module")
def db():
    assert DW_PATH.exists(), "Run `python3 run_pipeline.py` before running pytest."
    conn = WarehouseDB(engine="sqlite", sqlite_path=DW_PATH)
    yield conn
    conn.close()


# ---------------------------------------------------------------------------
# 1. Unit Tests — Cleaning & Standardization
# ---------------------------------------------------------------------------

def test_parse_timestamp_multiple_formats():
    assert parse_timestamp("2026-11-15 09:30:00") == "2026-11-15 09:30:00"
    assert parse_timestamp("15/11/2026 09:30") == "2026-11-15 09:30:00"
    assert parse_timestamp("15-Nov-2026 09:30:00") == "2026-11-15 09:30:00"
    assert parse_timestamp("15-11-2026", date_only=True) == "2026-11-15"
    assert parse_timestamp(None) is None


def test_standardize_patient_gender_and_city():
    df = pd.DataFrame([
        {"patient_id": "P1", "name_token": "N1", "dob": "01/02/1990", "gender_code": "Female", "phone_token": "PH1", "city": "Bangalore", "registration_date": "2026-11-01", "updated_at": "2026-11-01 10:00:00", "source_system": "HIS_OPD"},
        {"patient_id": "P2", "name_token": "N2", "dob": "1985-05-05", "gender_code": "male", "phone_token": "PH2", "city": "BOMBAY ", "registration_date": "2026-11-01", "updated_at": "2026-11-01 11:00:00", "source_system": "ER_REG"},
    ])
    std = standardize_patients(df)
    assert std.loc[0, "gender_code"] == "F"
    assert std.loc[0, "city"] == "Bengaluru"
    assert std.loc[0, "dob"] == "1990-02-01"
    assert std.loc[1, "gender_code"] == "M"
    assert std.loc[1, "city"] == "Mumbai"


# ---------------------------------------------------------------------------
# 2. Unit Tests — Patient Identity Resolution (No Name-Only Merge / Collision)
# ---------------------------------------------------------------------------

def test_identity_resolution_never_merges_name_only():
    df = pd.DataFrame([
        {"patient_id": "P100", "name_token": "SAME_NAME", "dob": "1990-01-01", "gender_code": "M", "phone_token": "PH_A", "city": "Pune", "registration_date": "2026-11-01", "updated_at": "2026-11-01 10:00:00", "source_system": "HIS_OPD"},
        {"patient_id": "P200", "name_token": "SAME_NAME", "dob": "1975-09-09", "gender_code": "M", "phone_token": "PH_B", "city": "Delhi", "registration_date": "2026-11-02", "updated_at": "2026-11-02 10:00:00", "source_system": "WEB_PORTAL"},
    ])
    canon, xref, exc = resolve_patient_identities(df)
    assert len(canon) == 2
    assert canon["canonical_patient_key"].nunique() == 2
    assert "UNRESOLVED_NAME_ONLY_MATCH" in exc["reason_code"].values


def test_identity_resolution_blocks_collision():
    df = pd.DataFrame([
        {"patient_id": "PAT999", "name_token": "PERSON_A", "dob": "1980-01-01", "gender_code": "F", "phone_token": "PH_111", "city": "Mumbai", "registration_date": "2026-11-01", "updated_at": "2026-11-01 10:00:00", "source_system": "HIS_OPD"},
        {"patient_id": "PAT999", "name_token": "PERSON_B", "dob": "2001-07-14", "gender_code": "M", "phone_token": "PH_999", "city": "Chennai", "registration_date": "2026-11-10", "updated_at": "2026-11-10 10:00:00", "source_system": "PARTNER_CLINIC"},
    ])
    canon, _, exc = resolve_patient_identities(df)
    assert len(canon) == 1
    assert "IDENTITY_COLLISION_REVIEW" in exc["reason_code"].values


def test_identity_resolution_links_same_person_across_systems():
    df = pd.DataFrame([
        {"patient_id": "PAT001", "name_token": "TOK1", "dob": "1988-03-03", "gender_code": "F", "phone_token": "PH_SAME", "city": "Pune", "registration_date": "2026-11-01", "updated_at": "2026-11-01 09:00:00", "source_system": "HIS_OPD"},
        {"patient_id": "ER001", "name_token": "TOK1", "dob": "1988-03-03", "gender_code": "F", "phone_token": "PH_SAME", "city": "Pune", "registration_date": "2026-11-05", "updated_at": "2026-11-05 09:00:00", "source_system": "ER_REG"},
    ])
    canon, xref, _ = resolve_patient_identities(df)
    assert len(canon) == 1
    assert len(xref) == 2
    assert xref["canonical_patient_key"].nunique() == 1


# ---------------------------------------------------------------------------
# 3. Unit Tests — Data Quality Gate
# ---------------------------------------------------------------------------

def test_quality_gate_blocks_corrupted_batch_and_passes_clean():
    bad = pd.DataFrame([{"payment_id": "P1", "amount": -100.0}, {"payment_id": None, "amount": 50.0}])
    assert check_publication_gate(bad, "payment_id", "amount")["allowed_to_publish"] is False
    good = pd.DataFrame([{"payment_id": "P1", "amount": 100.0}, {"payment_id": "P2", "amount": 50.0}])
    assert check_publication_gate(good, "payment_id", "amount")["allowed_to_publish"] is True


# ---------------------------------------------------------------------------
# 4. Integration Tests — Warehouse Schema, Constraints & Scale
# ---------------------------------------------------------------------------

def test_warehouse_scale_exceeds_hackathon_minimums(db):
    assert db.row_count("patient") >= 5000
    assert db.row_count("appointment") >= 8000
    assert db.row_count("visit") >= 6000
    assert db.row_count("bill") >= 5000
    assert db.row_count("payment") >= 5000


def test_warehouse_foreign_key_constraint_enforced(tmp_path):
    temp_db = WarehouseDB(engine="sqlite", sqlite_path=tmp_path / "fk_test.sqlite")
    initialize_warehouse(temp_db, ROOT / "sql", create_indexes=False)
    with pytest.raises(sqlite3.IntegrityError):
        temp_db.execute(
            """INSERT INTO payment (payment_id, bill_id, payment_datetime, amount, payment_mode, payment_status, transaction_reference, updated_at)
               VALUES ('PAY_BAD', 'BILL_DOES_NOT_EXIST', '2026-11-01 10:00:00', 100.0, 'UPI', 'SUCCESS', 'TXN_FK_FAIL', '2026-11-01 10:00:00')"""
        )
    with pytest.raises(sqlite3.IntegrityError):
        temp_db.execute(
            """INSERT INTO prescription (prescription_id, visit_id, medicine_code, prescribed_quantity, prescribed_at, prescription_status)
               VALUES ('RX_NEG', 'VIS_NO', 'MED101', -5, '2026-11-01 10:00:00', 'ACTIVE')"""
        )
    temp_db.close()


def test_warehouse_zero_bad_chronology_in_trusted_tables(db):
    bad_visits = db.scalar(
        "SELECT COUNT(*) FROM visit WHERE consultation_end IS NOT NULL AND consultation_start IS NOT NULL AND consultation_end < consultation_start"
    )
    bad_adms = db.scalar(
        "SELECT COUNT(*) FROM admission WHERE discharged_at IS NOT NULL AND discharged_at < admitted_at"
    )
    bad_labs = db.scalar(
        "SELECT COUNT(*) FROM lab_order WHERE result_ready_at IS NOT NULL AND result_ready_at < ordered_at"
    )
    assert bad_visits == 0
    assert bad_adms == 0
    assert bad_labs == 0


def test_warehouse_zero_negative_payments(db):
    assert db.scalar("SELECT COUNT(*) FROM payment WHERE amount <= 0") == 0


def test_warehouse_unique_transaction_references(db):
    total = db.row_count("payment")
    distinct_txn = db.scalar("SELECT COUNT(DISTINCT transaction_reference) FROM payment")
    assert total == distinct_txn


# ---------------------------------------------------------------------------
# 5. Integration Tests — Idempotency, Incidents, Reconciliation, SCD2, CDC, BI
# ---------------------------------------------------------------------------

def test_idempotent_rerun_proof_artifact():
    proof = json.loads((OUT_DIR / "idempotency_proof.json").read_text(encoding="utf-8"))
    assert proof["is_idempotent"] is True
    assert proof["counts_before"] == proof["counts_after"]
    assert proof["total_paid_before"] == proof["total_paid_after"]


def test_all_seven_incident_cards_passed():
    inc = json.loads((OUT_DIR / "incident_cards_evidence.json").read_text(encoding="utf-8"))
    assert inc["total_incidents_tested"] == 7
    assert inc["all_passed"] is True
    for key, val in inc["incidents"].items():
        assert val["status"] == "PASSED", f"Incident {key} did not pass"


def test_reconciliation_totals_consistent(db):
    recon = json.loads((OUT_DIR / "reconciliation_summary.json").read_text(encoding="utf-8"))
    assert recon["billing_reconciliation"]["total_billed"] > 0
    assert recon["billing_reconciliation"]["total_successful_paid"] > 0
    assert recon["billing_reconciliation"]["orphan_payments_quarantined"] > 0
    assert recon["pharmacy_reconciliation"]["partial_dispense"] > 0
    assert recon["pharmacy_reconciliation"]["excess_dispense"] > 0


def test_scd_type2_versions_exist(db):
    expired_patients = db.scalar("SELECT COUNT(*) FROM patient_scd2 WHERE current_flag = 'N'")
    expired_depts = db.scalar("SELECT COUNT(*) FROM department_scd2 WHERE current_flag = 'N'")
    assert expired_patients >= 1
    assert expired_depts >= 1


def test_cdc_deduplicated_sequence_applied(db):
    cdc = json.loads((OUT_DIR / "cdc_simulation_result.json").read_text(encoding="utf-8"))
    assert cdc["stats"]["skipped_duplicate"] >= 1
    assert cdc["stats"]["inserted"] >= 1
    assert cdc["stats"]["updated"] >= 1
    assert cdc["stats"]["deleted"] >= 1


def test_bi_queries_at_least_twelve_executed():
    catalog = json.loads((OUT_DIR / "bi_queries_catalog.json").read_text(encoding="utf-8"))
    assert len(catalog) >= 12
    for qid, meta in catalog.items():
        csv_file = OUT_DIR / meta["csv_file"]
        assert csv_file.exists(), f"Missing BI output CSV for {qid}"
        assert meta["row_count"] > 0, f"Empty BI result for {qid}"


def test_dashboard_and_lineage_artifacts_exist():
    assert (OUT_DIR / "executive_dashboard.html").exists()
    lineage = json.loads((OUT_DIR / "data_lineage.json").read_text(encoding="utf-8"))
    assert len(lineage["kpi_lineage_traces"]) >= 3
