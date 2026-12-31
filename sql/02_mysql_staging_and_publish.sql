-- ============================================================================
-- CarePoint Healthcare Data Warehouse — Staging-and-Publish Pattern (MySQL 8.0)
-- Owner: Zaid (Student 2)
-- Prevents partially loaded target tables via transactional atomic swap/upsert.
-- ============================================================================

USE carepoint_dw;

CREATE TABLE IF NOT EXISTS stg_patient LIKE patient;
CREATE TABLE IF NOT EXISTS stg_lab_order LIKE lab_order;
CREATE TABLE IF NOT EXISTS stg_bill LIKE bill;
CREATE TABLE IF NOT EXISTS stg_payment LIKE payment;

-- Example transactional publish procedure for incremental patient load
DELIMITER //

DROP PROCEDURE IF EXISTS sp_publish_staged_bills //
CREATE PROCEDURE sp_publish_staged_bills(IN p_batch_id VARCHAR(40))
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        INSERT INTO etl_run_control (
            run_id, batch_id, source_name, load_mode, start_time, end_time,
            status, rows_read, rows_inserted, rows_updated, rows_rejected, error_summary
        ) VALUES (
            CONCAT('PUB_BILL_', p_batch_id), p_batch_id, 'bill', 'PUBLISH',
            NOW(), NOW(), 'FAILED', 0, 0, 0, 0, 'Rolled back staged bill publish on SQL error'
        );
    END;

    START TRANSACTION;

    INSERT INTO bill (
        bill_id, visit_id, bill_date, consultation_charge, lab_charge,
        pharmacy_charge, discount, net_amount, calculated_net_amount,
        net_amount_variance, bill_status, updated_at, etl_batch_id
    )
    SELECT
        s.bill_id, s.visit_id, s.bill_date, s.consultation_charge, s.lab_charge,
        s.pharmacy_charge, s.discount, s.net_amount, s.calculated_net_amount,
        s.net_amount_variance, s.bill_status, s.updated_at, p_batch_id
    FROM stg_bill s
    ON DUPLICATE KEY UPDATE
        consultation_charge   = VALUES(consultation_charge),
        lab_charge            = VALUES(lab_charge),
        pharmacy_charge       = VALUES(pharmacy_charge),
        discount              = VALUES(discount),
        net_amount            = VALUES(net_amount),
        calculated_net_amount = VALUES(calculated_net_amount),
        net_amount_variance   = VALUES(net_amount_variance),
        bill_status           = VALUES(bill_status),
        updated_at            = VALUES(updated_at),
        etl_batch_id          = VALUES(etl_batch_id);

    TRUNCATE TABLE stg_bill;

    COMMIT;
END //

DELIMITER ;
