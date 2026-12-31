-- ============================================================================
-- CarePoint Healthcare Data Warehouse — Extension D: Indexes & Performance
-- Owner: Zaid (Student 2)
-- Secondary indexes tuned for BI analytics, reconciliation joins, and
-- incremental watermark scans.
-- ============================================================================

USE carepoint_dw;

-- Appointment analytics & journey joins
CREATE INDEX idx_appt_dept_dt        ON appointment (department_id, appointment_datetime);
CREATE INDEX idx_appt_patient        ON appointment (canonical_patient_key);
CREATE INDEX idx_appt_status         ON appointment (status);

-- Visit timing & revisit queries
CREATE INDEX idx_visit_dept_checkin  ON visit (department_id, checkin_time);
CREATE INDEX idx_visit_patient       ON visit (canonical_patient_key);
CREATE INDEX idx_visit_appt          ON visit (appointment_id);

-- Lab turnaround & pending monitor
CREATE INDEX idx_lab_visit           ON lab_order (visit_id);
CREATE INDEX idx_lab_status_ordered  ON lab_order (lab_status, ordered_at);
CREATE INDEX idx_lab_updated_at      ON lab_order (updated_at);

-- Pharmacy reconciliation
CREATE INDEX idx_rx_visit            ON prescription (visit_id);
CREATE INDEX idx_disp_rx             ON pharmacy_dispensing (prescription_id);

-- IPD length of stay
CREATE INDEX idx_adm_patient         ON admission (canonical_patient_key);
CREATE INDEX idx_adm_status          ON admission (discharge_status, admitted_at);

-- Billing & Payment reconciliation + incremental loads
CREATE INDEX idx_bill_visit          ON bill (visit_id);
CREATE INDEX idx_bill_date           ON bill (bill_date);
CREATE INDEX idx_bill_updated_at     ON bill (updated_at);
CREATE INDEX idx_pay_bill_status     ON payment (bill_id, payment_status);
CREATE INDEX idx_pay_updated_at      ON payment (updated_at);

-- Benchmark EXPLAIN query (run before & after index creation in MySQL 8.0)
-- EXPLAIN ANALYZE
SELECT
    d.department_name,
    b.bill_date,
    COUNT(DISTINCT b.bill_id) AS bills_count,
    ROUND(SUM(b.net_amount), 2) AS total_net_revenue,
    ROUND(SUM(COALESCE(p.paid_amt, 0)), 2) AS total_collected
FROM bill b
JOIN visit v ON v.visit_id = b.visit_id
JOIN department d ON d.department_id = v.department_id
LEFT JOIN (
    SELECT bill_id, SUM(amount) AS paid_amt
    FROM payment
    WHERE payment_status = 'SUCCESS'
    GROUP BY bill_id
) p ON p.bill_id = b.bill_id
GROUP BY d.department_name, b.bill_date
ORDER BY b.bill_date DESC, total_net_revenue DESC;
