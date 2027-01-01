"""Extension B — Incremental CDC Event Stream Simulator.

Owner: Adarsh (Student 3)
Processes INSERT, UPDATE, and DELETE (soft-delete) events deterministically
using source sequence numbers (`seq`), preventing duplicate event replay.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from src.warehouse.db_adapter import WarehouseDB
from src.warehouse.scd_manager import apply_department_scd2, apply_patient_scd2


def process_cdc_stream(db: WarehouseDB, cdc_json_path: str | Path) -> Dict[str, Any]:
    path = Path(cdc_json_path)
    events: List[dict] = json.loads(path.read_text(encoding="utf-8"))
    # Deterministic sort by sequence number
    events = sorted(events, key=lambda e: int(e["seq"]))

    stats = {"processed": 0, "skipped_duplicate": 0, "inserted": 0, "updated": 0, "deleted": 0}
    details: List[dict] = []

    for ev in events:
        seq = int(ev["seq"])
        op = ev["op"].upper()
        entity = ev["entity"].lower()
        payload = ev["payload"]
        ev_time = ev["event_time"]
        rec_key = payload.get("patient_id") or payload.get("department_id") or "UNKNOWN"

        already = db.scalar(
            "SELECT COUNT(*) FROM cdc_audit_log WHERE seq_no = ? AND entity_name = ? AND record_key = ?",
            (seq, entity, rec_key),
        )
        if already:
            stats["skipped_duplicate"] += 1
            details.append({"seq": seq, "op": op, "entity": entity, "key": rec_key, "status": "SKIPPED_DUPLICATE"})
            continue

        if entity == "patient":
            canon_key = db.scalar(
                "SELECT canonical_patient_key FROM patient_xref WHERE source_patient_id = ?",
                (rec_key,),
            )
            if op == "INSERT" and canon_key is None:
                canon_key = f"CPK_CDC_{rec_key[-5:]}"
                db.execute(
                    """INSERT INTO patient
                       (canonical_patient_key, primary_patient_id, name_token, dob, gender_code,
                        phone_token, city, registration_date, source_system, updated_at, is_active, etl_batch_id)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'CDC_STREAM')""",
                    (
                        canon_key, rec_key, payload.get("name_token"), payload.get("dob"),
                        payload.get("gender_code", "U"), payload.get("phone_token"),
                        payload.get("city"), payload.get("registration_date"),
                        payload.get("source_system", "CDC_STREAM"), payload.get("updated_at", ev_time),
                    ),
                )
                db.execute(
                    """INSERT INTO patient_xref
                       (source_system, source_patient_id, canonical_patient_key, match_rule, match_confidence, resolution_status)
                       VALUES (?, ?, ?, 'CDC_INSERT', 1.0, 'CANONICAL')""",
                    (payload.get("source_system", "CDC_STREAM"), rec_key, canon_key),
                )
                apply_patient_scd2(
                    db, canon_key, payload.get("city"), payload.get("phone_token"),
                    payload.get("gender_code", "U"), ev_time, "CDC_INSERT"
                )
                stats["inserted"] += 1
            elif op == "UPDATE" and canon_key is not None:
                row = db.execute(
                    "SELECT city, phone_token, gender_code FROM patient WHERE canonical_patient_key = ?",
                    (canon_key,),
                ).fetchone()
                new_city = payload.get("city", row[0])
                new_phone = payload.get("phone_token", row[1])
                new_gender = payload.get("gender_code", row[2])
                db.execute(
                    "UPDATE patient SET city = ?, phone_token = ?, gender_code = ?, updated_at = ? WHERE canonical_patient_key = ?",
                    (new_city, new_phone, new_gender, ev_time, canon_key),
                )
                apply_patient_scd2(db, canon_key, new_city, new_phone, new_gender, ev_time, "CDC_UPDATE")
                stats["updated"] += 1
            elif op == "DELETE" and canon_key is not None:
                db.execute(
                    "UPDATE patient SET is_active = 0, updated_at = ? WHERE canonical_patient_key = ?",
                    (ev_time, canon_key),
                )
                stats["deleted"] += 1

        elif entity == "department" and op == "UPDATE":
            db.execute(
                "UPDATE department SET department_name = ?, updated_at = ? WHERE department_id = ?",
                (payload["department_name"], ev_time, rec_key),
            )
            apply_department_scd2(
                db, rec_key, payload["department_name"],
                payload.get("department_type", "OPD"),
                payload.get("active_flag", "Y"),
                ev_time, "CDC_UPDATE",
            )
            stats["updated"] += 1

        db.execute(
            """INSERT INTO cdc_audit_log (seq_no, entity_name, record_key, operation, status, event_time, processed_at)
               VALUES (?, ?, ?, ?, 'APPLIED', ?, ?)""",
            (seq, entity, rec_key, op, ev_time, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
        stats["processed"] += 1
        details.append({"seq": seq, "op": op, "entity": entity, "key": rec_key, "status": "APPLIED"})

    db.commit()
    return {"stats": stats, "events": details}
