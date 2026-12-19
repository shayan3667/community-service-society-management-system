
USE css_management;

DELIMITER $$


-- 1. Log hours for a volunteer assignment
--    Volunteer/coordinator records hours. Verified hours are locked.

DROP PROCEDURE IF EXISTS sp_log_hours$$
CREATE PROCEDURE sp_log_hours(IN p_assignment_id INT, IN p_hours DECIMAL(4,1))
BEGIN
    DECLARE v_count INT;
    DECLARE v_verified BOOLEAN;

    SELECT COUNT(*) INTO v_count
    FROM VolunteerAssignment
    WHERE assignment_id = p_assignment_id;

    IF v_count = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Assignment not found';
    END IF;

    SELECT verified INTO v_verified
    FROM VolunteerAssignment
    WHERE assignment_id = p_assignment_id;

    IF v_verified THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Hours are already verified and cannot be changed';
    END IF;

    IF p_hours <= 0 OR p_hours > 24 THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Hours must be greater than 0 and at most 24';
    END IF;

    UPDATE VolunteerAssignment
    SET hours_logged = p_hours
    WHERE assignment_id = p_assignment_id;

    SELECT 'Hours logged' AS result, p_assignment_id AS assignment_id, p_hours AS hours_logged;
END$$


-- 2. Verify a volunteer shift 
--    An executive member approves the logged hours.

DROP PROCEDURE IF EXISTS sp_verify_shift$$
CREATE PROCEDURE sp_verify_shift(IN p_assignment_id INT)
BEGIN
    DECLARE v_count INT;
    DECLARE v_hours DECIMAL(4,1);
    DECLARE v_verified BOOLEAN;
    DECLARE v_status VARCHAR(20);

    SELECT COUNT(*) INTO v_count
    FROM VolunteerAssignment
    WHERE assignment_id = p_assignment_id;

    IF v_count = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Assignment not found';
    END IF;

    SELECT va.hours_logged, va.verified, c.status
      INTO v_hours, v_verified, v_status
    FROM VolunteerAssignment va
    JOIN DriveCampaign c ON va.campaign_id = c.campaign_id
    WHERE va.assignment_id = p_assignment_id;

    IF v_verified THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Shift is already verified';
    END IF;

    IF v_hours <= 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No hours logged for this shift';
    END IF;

    IF v_status NOT IN ('Active', 'Completed') THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Hours can only be verified for Active or Completed campaigns';
    END IF;

    UPDATE VolunteerAssignment
    SET verified = TRUE
    WHERE assignment_id = p_assignment_id;

    SELECT 'Shift verified' AS result, p_assignment_id AS assignment_id, v_hours AS hours_verified;
END$$


-- 3. Campaign balance: donated vs distributed vs remaining
--    Shown separately for Cash and In-Kind.

DROP PROCEDURE IF EXISTS sp_campaign_balance$$
CREATE PROCEDURE sp_campaign_balance(IN p_campaign_id INT)
BEGIN
    DECLARE v_count INT;

    SELECT COUNT(*) INTO v_count
    FROM DriveCampaign
    WHERE campaign_id = p_campaign_id;

    IF v_count = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Campaign not found';
    END IF;

    SELECT type, donated, distributed, donated - distributed AS remaining
    FROM (
        SELECT t.kind AS type,
               COALESCE((SELECT SUM(d.amount_or_qty)
                         FROM Donation d
                         WHERE d.campaign_id = p_campaign_id
                           AND d.donation_type = t.kind), 0) AS donated,
               COALESCE((SELECT SUM(a.quantity_or_amount)
                         FROM AidDistribution a
                         WHERE a.campaign_id = p_campaign_id
                           AND a.distribution_type = t.kind), 0) AS distributed
        FROM (SELECT 'Cash' AS kind UNION SELECT 'In-Kind') t
    ) x;
END$$

DELIMITER ;


