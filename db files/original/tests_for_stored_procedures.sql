-
-- TESTS ( for the report)

-- Verify Laiba's pending shift (assignment 3: campaign 1, volunteer 3)
 CALL sp_verify_shift(3);
 SELECT * FROM vw_volunteer_hours;          -- her hours increase

-- Should FAIL (already verified):
 CALL sp_verify_shift(3);

-- Should FAIL (assignment does not exist):
 CALL sp_verify_shift(999);

-- Change hours on an unverified shift (assignment 10 is still unverified):
 CALL sp_log_hours(10, 7.5);

-- Should FAIL (verified hours are locked):
 CALL sp_log_hours(1, 5);

-- Campaign balances:
 CALL sp_campaign_balance(1);