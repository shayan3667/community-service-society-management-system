SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
GO
USE css_management;
GO

-- 1. Log hours for a volunteer assignment
--    Volunteer/coordinator records hours. Verified hours are locked.
CREATE OR ALTER PROCEDURE sp_log_hours
    @assignment_id INT,
    @hours DECIMAL(4,1)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @verified BIT;

    SELECT @verified = verified
    FROM VolunteerAssignment
    WHERE assignment_id = @assignment_id;

    IF @verified IS NULL
        THROW 50001, 'Assignment not found', 1;

    IF @verified = 1
        THROW 50002, 'Hours are already verified and cannot be changed', 1;

    IF @hours IS NULL OR @hours <= 0 OR @hours > 24
        THROW 50003, 'Hours must be greater than 0 and at most 24', 1;

    UPDATE VolunteerAssignment
    SET hours_logged = @hours
    WHERE assignment_id = @assignment_id;

    SELECT 'Hours logged' AS result, @assignment_id AS assignment_id, @hours AS hours_logged;
END
GO

-- 2. Verify a volunteer shift
--    An executive member approves the logged hours.
CREATE OR ALTER PROCEDURE sp_verify_shift
    @assignment_id INT
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @hours DECIMAL(4,1), @verified BIT, @status VARCHAR(20);

    SELECT @hours = va.hours_logged, @verified = va.verified, @status = c.status
    FROM VolunteerAssignment va
    JOIN DriveCampaign c ON va.campaign_id = c.campaign_id
    WHERE va.assignment_id = @assignment_id;

    IF @verified IS NULL
        THROW 50001, 'Assignment not found', 1;

    IF @verified = 1
        THROW 50004, 'Shift is already verified', 1;

    IF @hours <= 0
        THROW 50005, 'No hours logged for this shift', 1;

    IF @status NOT IN ('Active', 'Completed')
        THROW 50006, 'Hours can only be verified for Active or Completed campaigns', 1;

    UPDATE VolunteerAssignment
    SET verified = 1
    WHERE assignment_id = @assignment_id;

    SELECT 'Shift verified' AS result, @assignment_id AS assignment_id, @hours AS hours_verified;
END
GO

-- 3. Campaign balance: donated vs distributed vs remaining
--    Shown separately for Cash and In-Kind.
CREATE OR ALTER PROCEDURE sp_campaign_balance
    @campaign_id INT
AS
BEGIN
    SET NOCOUNT ON;

    IF NOT EXISTS (SELECT 1 FROM DriveCampaign WHERE campaign_id = @campaign_id)
        THROW 50007, 'Campaign not found', 1;

    -- [distributed] needs brackets: DISTRIBUTED is a reserved word in SQL Server.
    SELECT type, donated, [distributed], donated - [distributed] AS remaining
    FROM (
        SELECT t.kind AS type,
               COALESCE((SELECT SUM(d.amount_or_qty)
                         FROM Donation d
                         WHERE d.campaign_id = @campaign_id
                           AND d.donation_type = t.kind), 0) AS donated,
               COALESCE((SELECT SUM(a.quantity_or_amount)
                         FROM AidDistribution a
                         WHERE a.campaign_id = @campaign_id
                           AND a.distribution_type = t.kind), 0) AS [distributed]
        FROM (VALUES ('Cash'), ('In-Kind')) AS t(kind)
    ) x;
END
GO
