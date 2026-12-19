-- test cases: all five INSERTs must FAIL
SET QUOTED_IDENTIFIER ON;
GO
USE css_management;
GO

-- 1. Negative donation (CHECK)
INSERT INTO Donation (donor_id, campaign_id, donation_type, amount_or_qty, donation_date)
VALUES (1, 1, 'Cash', -500, CAST(GETDATE() AS DATE));
GO

-- 2. Impossible hours (CHECK)
INSERT INTO VolunteerAssignment (campaign_id, volunteer_id, task_role, hours_logged)
VALUES (5, 1, 'Helper', 30);
GO

-- 3. End date before start date (CHECK)
INSERT INTO DriveCampaign (ngo_id, title, drive_type, start_date, end_date)
VALUES (1, 'Bad Dates', 'Other', '2026-12-20', '2026-12-10');
GO

-- 4. Campaign for a non-existent NGO (FOREIGN KEY)
INSERT INTO DriveCampaign (ngo_id, title, drive_type, start_date, end_date)
VALUES (99, 'Ghost NGO', 'Other', '2026-12-10', '2026-12-20');
GO

-- 5. Distribution larger than donations (TRIGGER)
INSERT INTO AidDistribution (campaign_id, ngo_id, distribution_type, recipient_group, quantity_or_amount, dist_date)
VALUES (1, 5, 'Cash', 'Test', 999999, CAST(GETDATE() AS DATE));
GO
