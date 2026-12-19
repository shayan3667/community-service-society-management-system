USE css_management;
GO

-- TESTS ( for the report)

-- Verify Laiba's pending shift (assignment 3: campaign 1, volunteer 3)
EXEC sp_verify_shift 3;
GO
SELECT * FROM vw_volunteer_hours;          -- her hours increase
GO

-- Should FAIL (already verified):
EXEC sp_verify_shift 3;
GO

-- Should FAIL (assignment does not exist):
EXEC sp_verify_shift 999;
GO

-- Change hours on an unverified shift (assignment 10 is still unverified):
EXEC sp_log_hours 10, 7.5;
GO

-- Should FAIL (verified hours are locked):
EXEC sp_log_hours 1, 5;
GO

-- Campaign balances:
EXEC sp_campaign_balance 1;
GO
