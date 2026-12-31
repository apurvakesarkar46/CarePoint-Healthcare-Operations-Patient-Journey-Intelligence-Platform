-- ============================================================================
-- CarePoint Healthcare Data Warehouse — Integrated Patient Journey Views
-- Owner: Zaid (Student 2 — SQL Integration Views) & consumed by Anmol (Mission E)
-- ANSI SQL compatible with both MySQL 8.0 and SQLite 3.45+
-- ============================================================================

DROP VIEW IF EXISTS vw_bill_payment_reconciliation;
CREATE VIEW vw_bill_payment_reconciliation AS
SELECT
    b.bill_id,
    b.visit_id,
    v.department_id,
    d.department_name,
    b.bill_date,
    b.consultation_charge,
    b.lab_charge,
    b.pharmacy_charge,
    b.discount,
    b.net_amount,
    COALESCE(ps.successful_paid, 0.0) AS successful_paid,
    COALESCE(ps.payment_attempts, 0) AS payment_attempts,
    ROUND(COALESCE(ps.successful_paid, 0.0) - b.net_amount, 2) AS balance_diff,
    CASE
        WHEN COALESCE(ps.successful_paid, 0.0) <= 0.00 THEN 'UNPAID'
        WHEN COALESCE(ps.successful_paid, 0.0) < b.net_amount - 0.01 THEN 'PARTIALLY_PAID'
        WHEN ABS(COALESCE(ps.successful_paid, 0.0) - b.net_amount) <= 0.01 THEN 'FULLY_PAID'
        ELSE 'OVERPAID'
    END AS reconciliation_status
FROM bill b
JOIN visit v ON v.visit_id = b.visit_id
JOIN department d ON d.department_id = v.department_id
LEFT JOIN (
    SELECT
        bill_id,
        SUM(CASE WHEN payment_status = 'SUCCESS' THEN amount ELSE 0 END) AS successful_paid,
        COUNT(*) AS payment_attempts
    FROM payment
    GROUP BY bill_id
) ps ON ps.bill_id = b.bill_id;

DROP VIEW IF EXISTS vw_rx_dispense_reconciliation;
CREATE VIEW vw_rx_dispense_reconciliation AS
SELECT
    rx.prescription_id,
    rx.visit_id,
    v.department_id,
    rx.medicine_code,
    rx.prescribed_quantity,
    COALESCE(dp.total_dispensed, 0) AS dispensed_quantity,
    COALESCE(dp.total_dispensed, 0) - rx.prescribed_quantity AS qty_variance,
    CASE
        WHEN COALESCE(dp.total_dispensed, 0) = 0 THEN 'NOT_DISPENSED'
        WHEN COALESCE(dp.total_dispensed, 0) < rx.prescribed_quantity THEN 'PARTIAL_DISPENSE'
        WHEN COALESCE(dp.total_dispensed, 0) = rx.prescribed_quantity THEN 'EXACT_DISPENSE'
        ELSE 'EXCESS_DISPENSE'
    END AS dispense_recon_status
FROM prescription rx
JOIN visit v ON v.visit_id = rx.visit_id
LEFT JOIN (
    SELECT prescription_id, SUM(dispensed_quantity) AS total_dispensed
    FROM pharmacy_dispensing
    GROUP BY prescription_id
) dp ON dp.prescription_id = rx.prescription_id;

DROP VIEW IF EXISTS vw_patient_journey;
CREATE VIEW vw_patient_journey AS
SELECT
    p.canonical_patient_key,
    p.gender_code,
    p.city,
    p.registration_date,
    a.appointment_id,
    a.appointment_datetime,
    a.status AS appointment_status,
    v.visit_id,
    d.department_name,
    v.checkin_time,
    v.consultation_start,
    v.consultation_end,
    v.visit_status,
    CASE WHEN v.appointment_id IS NULL THEN 'WALK_IN' ELSE 'SCHEDULED' END AS visit_origin,
    COALESCE(lab_s.lab_order_count, 0) AS lab_order_count,
    COALESCE(rx_s.rx_count, 0) AS rx_count,
    COALESCE(adm_s.is_admitted, 0) AS is_admitted,
    adm_s.discharge_status,
    b.bill_id,
    b.net_amount AS bill_net_amount,
    COALESCE(bpr.successful_paid, 0.0) AS paid_amount,
    bpr.reconciliation_status AS payment_recon_status
FROM patient p
LEFT JOIN visit v ON v.canonical_patient_key = p.canonical_patient_key
LEFT JOIN appointment a ON a.appointment_id = v.appointment_id
LEFT JOIN department d ON d.department_id = v.department_id
LEFT JOIN (
    SELECT visit_id, COUNT(*) AS lab_order_count
    FROM lab_order
    GROUP BY visit_id
) lab_s ON lab_s.visit_id = v.visit_id
LEFT JOIN (
    SELECT visit_id, COUNT(*) AS rx_count
    FROM prescription
    GROUP BY visit_id
) rx_s ON rx_s.visit_id = v.visit_id
LEFT JOIN (
    SELECT visit_id, 1 AS is_admitted, MAX(discharge_status) AS discharge_status
    FROM admission
    GROUP BY visit_id
) adm_s ON adm_s.visit_id = v.visit_id
LEFT JOIN bill b ON b.visit_id = v.visit_id
LEFT JOIN vw_bill_payment_reconciliation bpr ON bpr.bill_id = b.bill_id;
