# CarePoint Source Profiling & Data Discovery Report (Mission A)

- **Datasets profiled:** 11
- **Total raw rows scanned:** 46,600

## Dataset Summary

| Dataset | Rows | Cols | Business Key | Distinct Keys | Null Keys | Exact Dups | Key Dups | Non-ISO Dates | Invalid Statuses |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `department_master` | 10 | 5 | `department_id` | 10 | 0 | 0 | 0 | 0 | 0 |
| `doctor_master` | 44 | 6 | `doctor_id` | 44 | 0 | 0 | 0 | 0 | 0 |
| `patient_master` | 5,251 | 9 | `patient_id` | 5,111 | 5 | 0 | 135 | 607 | 0 |
| `appointments` | 8,500 | 7 | `appointment_id` | 8,390 | 0 | 110 | 110 | 409 | 709 |
| `visits` | 6,503 | 8 | `visit_id` | 6,478 | 0 | 25 | 25 | 0 | 0 |
| `lab_orders` | 4,165 | 8 | `lab_order_id` | 4,135 | 0 | 30 | 30 | 0 | 0 |
| `prescriptions` | 4,800 | 6 | `prescription_id` | 4,755 | 0 | 45 | 45 | 0 | 0 |
| `pharmacy_dispensing` | 4,497 | 6 | `dispense_id` | 4,477 | 0 | 20 | 20 | 0 | 0 |
| `admissions_discharge` | 1,395 | 7 | `admission_id` | 1,395 | 0 | 0 | 0 | 0 | 0 |
| `bills` | 5,600 | 10 | `bill_id` | 5,500 | 0 | 60 | 100 | 0 | 0 |
| `payments` | 5,835 | 8 | `payment_id` | 5,745 | 0 | 90 | 90 | 0 | 0 |

## Cross-Table Foreign-Key Anomalies

| Check | Count |
|---|---:|
| `appointments_unknown_patient` | 80 |
| `appointments_unknown_department` | 17 |
| `appointments_inactive_department` | 35 |
| `appointments_unknown_doctor` | 0 |
| `visits_unknown_patient` | 0 |
| `visits_unmatched_appointment` | 30 |
| `lab_orders_missing_or_invalid_visit` | 65 |
| `prescriptions_invalid_visit` | 20 |
| `pharmacy_unmatched_prescription` | 40 |
| `admissions_missing_or_invalid_visit` | 30 |
| `bills_invalid_visit` | 0 |
| `payments_orphan_bill` | 45 |