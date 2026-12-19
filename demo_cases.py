"""Live checks for the DB Demo page. Each runs as one batch that is rolled back,
and creates the rows it needs so the result does not depend on the current data."""

CAMPAIGN = """INSERT INTO DriveCampaign (ngo_id, title, drive_type, start_date, end_date, status)
SELECT MIN(ngo_id), 'Demo Campaign', 'Other', '2026-12-01', '2026-12-31', 'Active' FROM PartnerNGO;
DECLARE @campaign INT = SCOPE_IDENTITY();
"""
SHIFT = CAMPAIGN + """INSERT INTO Volunteer (cms_id, name, dept, semester)
VALUES ('DEMO-1', 'Demo Volunteer', 'Software Engineering', 3);
DECLARE @volunteer INT = SCOPE_IDENTITY();
INSERT INTO VolunteerAssignment (campaign_id, volunteer_id, task_role)
VALUES (@campaign, @volunteer, 'Helper');
DECLARE @shift INT = SCOPE_IDENTITY();
"""
FUNDS = CAMPAIGN + """INSERT INTO Donation (donor_id, campaign_id, donation_type, amount_or_qty, donation_date)
SELECT MIN(donor_id), @campaign, 'Cash', 1000, GETDATE() FROM Donor;
DECLARE @donation INT = SCOPE_IDENTITY();
INSERT INTO AidDistribution (campaign_id, distribution_type, recipient_group, quantity_or_amount, dist_date)
VALUES (@campaign, 'Cash', 'Demo families', 800, GETDATE());
DECLARE @distribution INT = SCOPE_IDENTITY();
"""
VERIFIED = SHIFT + """EXEC sp_log_hours @shift, 10;
EXEC sp_verify_shift @shift;
"""
OVER = "Distribution exceeds total donations"
GIVEN = "already been distributed"

# (kind, title, preparation SQL, SQL being tested, text the error must contain or None if it succeeds)
CASES = [
    ("CHECK", "Negative donation", CAMPAIGN,
     """INSERT INTO Donation (donor_id, campaign_id, donation_type, amount_or_qty, donation_date)
SELECT MIN(donor_id), @campaign, 'Cash', -500, GETDATE() FROM Donor;""", "chk_donation_amount"),
    ("CHECK", "30 hours in one shift", SHIFT,
     "UPDATE VolunteerAssignment SET hours_logged = 30 WHERE assignment_id = @shift;", "chk_hours"),
    ("CHECK", "Campaign ends before it starts", "",
     """INSERT INTO DriveCampaign (ngo_id, title, drive_type, start_date, end_date)
SELECT MIN(ngo_id), 'Bad Dates', 'Other', '2026-12-20', '2026-12-10' FROM PartnerNGO;""", "chk_campaign_dates"),
    ("FOREIGN KEY", "Campaign for an NGO that does not exist", "",
     """INSERT INTO DriveCampaign (ngo_id, title, drive_type, start_date, end_date)
VALUES (0, 'Ghost NGO', 'Other', '2026-12-10', '2026-12-20');""", "fk_campaign_ngo"),
    ("UNIQUE", "Same volunteer assigned twice", SHIFT,
     """INSERT INTO VolunteerAssignment (campaign_id, volunteer_id, task_role)
VALUES (@campaign, @volunteer, 'Second role');""", "uq_assign"),
    ("TRIGGER", "Distribute more than was donated", FUNDS,
     """INSERT INTO AidDistribution (campaign_id, distribution_type, recipient_group, quantity_or_amount, dist_date)
VALUES (@campaign, 'Cash', 'Too much', 201, GETDATE());""", OVER),
    ("TRIGGER", "Two rows in one INSERT that are only too much together", FUNDS,
     """INSERT INTO AidDistribution (campaign_id, distribution_type, recipient_group, quantity_or_amount, dist_date)
VALUES (@campaign, 'Cash', 'Group A', 150, GETDATE()),
       (@campaign, 'Cash', 'Group B', 150, GETDATE());""", OVER),
    ("TRIGGER", "Raise an existing distribution above donations", FUNDS,
     "UPDATE AidDistribution SET quantity_or_amount = 1001 WHERE distribution_id = @distribution;", OVER),
    ("TRIGGER", "Reduce a donation that was already distributed", FUNDS,
     "UPDATE Donation SET amount_or_qty = 799 WHERE donation_id = @donation;", GIVEN),
    ("TRIGGER", "Delete a donation that was already distributed", FUNDS,
     "DELETE FROM Donation WHERE donation_id = @donation;", GIVEN),
    ("PROCEDURE", "Log and verify a shift, then read the hours view", VERIFIED,
     "SELECT * FROM vw_volunteer_hours WHERE volunteer_id = @volunteer;", None),
    ("PROCEDURE", "Change hours after verification", VERIFIED,
     "EXEC sp_log_hours @shift, 12;", "already verified"),
    ("PROCEDURE", "Verify a shift that does not exist", "", "EXEC sp_verify_shift 0;", "Assignment not found"),
    ("PROCEDURE", "Campaign balance", FUNDS, "EXEC sp_campaign_balance @campaign;", None),
]
