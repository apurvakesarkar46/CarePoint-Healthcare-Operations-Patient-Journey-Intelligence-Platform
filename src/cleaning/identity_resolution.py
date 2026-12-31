"""Mission B — Patient Identity Resolution & Cross-Reference Engine.

Owner: Apurva (Student 1 — Data Discovery, Identity Resolution & Cleaning)
NEVER merges records based on name alone. Uses deterministic multi-attribute
matching (dob + gender_code + phone_token) and flags identity collisions and
name-only ambiguities into review/quarantine outputs.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

import pandas as pd


def resolve_patient_identities(
    patients_std: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Resolve standardized patient records into:
    1. canonical_patients: deduplicated master patient rows with canonical_patient_key
    2. patient_xref: mapping (source_system, source_patient_id) -> canonical_patient_key
    3. identity_exceptions: collisions (Incident 13), null keys, and name-only ambiguities
    """
    df = patients_std.copy()
    exceptions: List[dict] = []

    # 1. Quarantine null patient_id rows immediately
    null_mask = df["patient_id"].isna() | (df["patient_id"].astype(str).str.strip() == "")
    for _, row in df[null_mask].iterrows():
        exceptions.append(
            {
                "source_table": "patient_master",
                "source_record_id": "NULL_KEY",
                "source_system": row.get("source_system", "UNKNOWN"),
                "reason_code": "NULL_PRIMARY_KEY",
                "severity": "CRITICAL",
                "details": f"Missing patient_id for name_token={row.get('name_token')}",
            }
        )
    valid_df = df[~null_mask].copy()
    valid_df["updated_at_sort"] = pd.to_datetime(valid_df["updated_at"], errors="coerce")
    valid_df = valid_df.sort_values(
        by=["patient_id", "updated_at_sort"], ascending=[True, False], na_position="last"
    )

    # 2. Detect Incident 13: Identity Collisions (same patient_id with conflicting DOB or phone_token)
    accepted_rows = []
    seen_pid_signature: Dict[str, Tuple[str, str, str]] = {}

    for _, row in valid_df.iterrows():
        pid = str(row["patient_id"]).strip()
        dob = "" if pd.isna(row["dob"]) else str(row["dob"]).strip()[:10]
        phone = "" if pd.isna(row["phone_token"]) else str(row["phone_token"]).strip()
        src = "" if pd.isna(row["source_system"]) else str(row["source_system"]).strip()

        if pid not in seen_pid_signature:
            seen_pid_signature[pid] = (dob, phone, src)
            accepted_rows.append(row.to_dict())
        else:
            prev_dob, prev_phone, prev_src = seen_pid_signature[pid]
            dob_conflict = bool(dob and prev_dob and dob != prev_dob)
            phone_conflict = bool(phone and prev_phone and phone != prev_phone)
            if dob_conflict or phone_conflict:
                # Incident 13! Do NOT merge or overwrite the existing patient!
                exceptions.append(
                    {
                        "source_table": "patient_master",
                        "source_record_id": f"{src}:{pid}",
                        "source_system": src,
                        "reason_code": "IDENTITY_COLLISION_REVIEW",
                        "severity": "CRITICAL",
                        "details": (
                            f"patient_id={pid} reused across {prev_src} and {src} "
                            f"(dob: {prev_dob} vs {dob}, phone: {prev_phone} vs {phone}). Unsafe merge prevented."
                        ),
                    }
                )
            else:
                # Same person duplicate export -> keep latest (already sorted desc), log duplicate
                exceptions.append(
                    {
                        "source_table": "patient_master",
                        "source_record_id": f"{src}:{pid}",
                        "source_system": src,
                        "reason_code": "EXACT_DUPLICATE_DEDUPED",
                        "severity": "WARNING",
                        "details": f"Older duplicate export for patient_id={pid} superseded by latest updated_at.",
                    }
                )

    dedup_df = pd.DataFrame(accepted_rows)

    # 3. Cross-system deterministic person matching (DOB + gender_code + phone_token)
    #    NEVER match on name_token alone!
    signature_to_canon: Dict[Tuple[str, str, str], str] = {}
    name_to_pids: Dict[str, List[Tuple[str, str]]] = {}
    canon_seq = 1
    canon_records: Dict[str, dict] = {}
    xref_rows: List[dict] = []

    for _, row in dedup_df.sort_values("patient_id").iterrows():
        pid = str(row["patient_id"])
        src = str(row.get("source_system") or "HIS_OPD")
        dob = "" if pd.isna(row["dob"]) else str(row["dob"])[:10]
        gender = "" if pd.isna(row["gender_code"]) else str(row["gender_code"])
        phone = "" if pd.isna(row["phone_token"]) else str(row["phone_token"])
        name_tok = "" if pd.isna(row["name_token"]) else str(row["name_token"])

        strong_key = (dob, gender, phone) if (dob and gender and phone) else None
        if strong_key and strong_key in signature_to_canon:
            canon_key = signature_to_canon[strong_key]
            match_rule = "DOB_GENDER_PHONE_EXACT"
            confidence = 1.00
            status = "MATCHED"
        else:
            canon_key = f"CPK{canon_seq:06d}"
            canon_seq += 1
            if strong_key:
                signature_to_canon[strong_key] = canon_key
            match_rule = "PRIMARY_SOURCE_RECORD"
            confidence = 1.00
            status = "CANONICAL"
            canon_records[canon_key] = {
                "canonical_patient_key": canon_key,
                "primary_patient_id": pid,
                "name_token": row["name_token"],
                "dob": row["dob"],
                "gender_code": gender if gender else "U",
                "phone_token": row["phone_token"] if phone else None,
                "city": row["city"],
                "registration_date": row["registration_date"],
                "source_system": src,
                "updated_at": row["updated_at"],
                "is_active": 1,
            }

        # Check for ambiguous same-name-only record (never merge!)
        if name_tok:
            prev_list = name_to_pids.get(name_tok, [])
            for prev_pid, prev_ck in prev_list:
                if prev_ck != canon_key:
                    exceptions.append(
                        {
                            "source_table": "patient_master",
                            "source_record_id": f"{src}:{pid}",
                            "source_system": src,
                            "reason_code": "UNRESOLVED_NAME_ONLY_MATCH",
                            "severity": "WARNING",
                            "details": (
                                f"Same name_token={name_tok} as {prev_pid} ({prev_ck}) "
                                f"but DOB/phone/gender differ. Kept separate for steward review."
                            ),
                        }
                    )
            name_to_pids.setdefault(name_tok, []).append((pid, canon_key))

        xref_rows.append(
            {
                "source_system": src,
                "source_patient_id": pid,
                "canonical_patient_key": canon_key,
                "match_rule": match_rule,
                "match_confidence": confidence,
                "resolution_status": status,
            }
        )

    canonical_df = pd.DataFrame(list(canon_records.values()))
    xref_df = pd.DataFrame(xref_rows)
    exc_df = pd.DataFrame(exceptions)
    return canonical_df, xref_df, exc_df
