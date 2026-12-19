-- Community Service Society Management System (Microsoft SQL Server 2016 SP1 or newer)
-- WARNING: drops and recreates the css_management database.

SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
GO
USE master;
GO
IF DB_ID('css_management') IS NOT NULL
BEGIN
    ALTER DATABASE css_management SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
    DROP DATABASE css_management;
END
GO
CREATE DATABASE css_management;
GO
USE css_management;
GO

--  Volunteers

CREATE TABLE Volunteer (
    volunteer_id INT IDENTITY(1,1) PRIMARY KEY,
    cms_id       VARCHAR(20)   NOT NULL UNIQUE,
    name         NVARCHAR(100) NOT NULL,
    dept         VARCHAR(50)   NOT NULL,
    semester     INT           NOT NULL,
    phone        VARCHAR(20),
    email        VARCHAR(100),
    CONSTRAINT chk_volunteer_semester CHECK (semester BETWEEN 1 AND 8)
);

-- A plain UNIQUE would allow only one volunteer without an email in SQL Server.
CREATE UNIQUE INDEX uq_volunteer_email ON Volunteer(email) WHERE email IS NOT NULL;

CREATE TABLE ExecutiveMember (
    exec_id      INT IDENTITY(1,1) PRIMARY KEY,
    volunteer_id INT         NOT NULL,
    position     VARCHAR(50) NOT NULL,
    tenure_year  SMALLINT    NOT NULL,
    CONSTRAINT fk_exec_volunteer FOREIGN KEY (volunteer_id)
        REFERENCES Volunteer(volunteer_id) ON DELETE CASCADE,
    CONSTRAINT uq_exec_position_year UNIQUE (position, tenure_year),
    CONSTRAINT chk_exec_year CHECK (tenure_year BETWEEN 1901 AND 2155)
);

--  NGOs & Campaigns

CREATE TABLE PartnerNGO (
    ngo_id        INT IDENTITY(1,1) PRIMARY KEY,
    ngo_name      NVARCHAR(100) NOT NULL UNIQUE,
    focus_area    NVARCHAR(100),
    focal_person  NVARCHAR(100),
    contact_phone VARCHAR(20),
    city          NVARCHAR(50)
);

CREATE TABLE DriveCampaign (
    campaign_id INT IDENTITY(1,1) PRIMARY KEY,
    ngo_id      INT           NOT NULL,
    title       NVARCHAR(150) NOT NULL,
    drive_type  VARCHAR(30)   NOT NULL,
    location    NVARCHAR(150),
    start_date  DATE          NOT NULL,
    end_date    DATE          NOT NULL,
    status      VARCHAR(20)   NOT NULL DEFAULT 'Planned',
    CONSTRAINT fk_campaign_ngo FOREIGN KEY (ngo_id)
        REFERENCES PartnerNGO(ngo_id),
    CONSTRAINT chk_campaign_type CHECK (drive_type IN
        ('Ration Drive','Charity Fundraiser','Orphanage Visit',
         'School Visit','Educational Drive','Other')),
    CONSTRAINT chk_campaign_status CHECK (status IN
        ('Planned','Active','Completed','Cancelled')),
    CONSTRAINT chk_campaign_dates CHECK (end_date >= start_date)
);

CREATE TABLE VolunteerAssignment (
    assignment_id INT IDENTITY(1,1) PRIMARY KEY,
    campaign_id   INT NOT NULL,
    volunteer_id  INT NOT NULL,
    task_role     NVARCHAR(100),
    hours_logged  DECIMAL(4,1) NOT NULL DEFAULT 0,
    verified      BIT NOT NULL DEFAULT 0,
    CONSTRAINT fk_assign_campaign FOREIGN KEY (campaign_id)
        REFERENCES DriveCampaign(campaign_id) ON DELETE CASCADE,
    CONSTRAINT fk_assign_volunteer FOREIGN KEY (volunteer_id)
        REFERENCES Volunteer(volunteer_id) ON DELETE CASCADE,
    CONSTRAINT uq_assign UNIQUE (campaign_id, volunteer_id),
    CONSTRAINT chk_hours CHECK (hours_logged >= 0 AND hours_logged <= 24)
);

--  Donors & Donations

CREATE TABLE Donor (
    donor_id     INT IDENTITY(1,1) PRIMARY KEY,
    donor_name   NVARCHAR(100) NOT NULL,
    donor_type   VARCHAR(20)   NOT NULL,
    contact_info NVARCHAR(100),
    CONSTRAINT chk_donor_type CHECK (donor_type IN ('Student','Faculty','External Sponsor'))
);

CREATE TABLE Donation (
    donation_id   INT IDENTITY(1,1) PRIMARY KEY,
    donor_id      INT NOT NULL,
    campaign_id   INT NOT NULL,
    donation_type VARCHAR(10) NOT NULL,
    amount_or_qty DECIMAL(12,2) NOT NULL,
    donation_date DATE NOT NULL,
    CONSTRAINT fk_donation_donor FOREIGN KEY (donor_id)
        REFERENCES Donor(donor_id),
    CONSTRAINT fk_donation_campaign FOREIGN KEY (campaign_id)
        REFERENCES DriveCampaign(campaign_id),
    CONSTRAINT chk_donation_type CHECK (donation_type IN ('Cash','In-Kind')),
    CONSTRAINT chk_donation_amount CHECK (amount_or_qty > 0)
);

--  Aid Distribution
-- NOTE: distribution_type is the ONE column added to the proposal.
-- It lets the trigger compare Cash with Cash and In-Kind with In-Kind.
-- ngo_id is nullable: NULL means given directly to beneficiaries.

CREATE TABLE AidDistribution (
    distribution_id    INT IDENTITY(1,1) PRIMARY KEY,
    campaign_id        INT NOT NULL,
    ngo_id             INT NULL,
    distribution_type  VARCHAR(10) NOT NULL,
    recipient_group    NVARCHAR(150) NOT NULL,
    item_description   NVARCHAR(200),
    quantity_or_amount DECIMAL(12,2) NOT NULL,
    dist_date          DATE NOT NULL,
    CONSTRAINT fk_dist_campaign FOREIGN KEY (campaign_id)
        REFERENCES DriveCampaign(campaign_id),
    CONSTRAINT fk_dist_ngo FOREIGN KEY (ngo_id)
        REFERENCES PartnerNGO(ngo_id),
    CONSTRAINT chk_dist_type CHECK (distribution_type IN ('Cash','In-Kind')),
    CONSTRAINT chk_dist_amount CHECK (quantity_or_amount > 0)
);
GO

--  TRIGGERS
-- SQL Server fires a trigger once per statement, so "inserted" and "deleted"
-- can hold many rows. THROW cancels the whole statement.

-- Blocks adding or editing a distribution if the campaign would then have
-- given out more than it collected (same type).
CREATE TRIGGER trg_prevent_overdistribution
ON AidDistribution
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM (SELECT DISTINCT campaign_id, distribution_type FROM inserted) i
        WHERE (SELECT SUM(a.quantity_or_amount) FROM AidDistribution a
               WHERE a.campaign_id = i.campaign_id
                 AND a.distribution_type = i.distribution_type)
            > COALESCE((SELECT SUM(d.amount_or_qty) FROM Donation d
                        WHERE d.campaign_id = i.campaign_id
                          AND d.donation_type = i.distribution_type), 0)
    )
    BEGIN
        THROW 50010, 'Distribution exceeds total donations collected for this campaign', 1;
    END
END
GO

-- Blocks reducing, moving or deleting a donation whose value was already
-- distributed. Checks the campaign the donation is leaving ("deleted").
CREATE TRIGGER trg_protect_donation
ON Donation
AFTER UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM (SELECT DISTINCT campaign_id, donation_type FROM deleted) x
        WHERE (SELECT SUM(a.quantity_or_amount) FROM AidDistribution a
               WHERE a.campaign_id = x.campaign_id
                 AND a.distribution_type = x.donation_type)
            > COALESCE((SELECT SUM(d.amount_or_qty) FROM Donation d
                        WHERE d.campaign_id = x.campaign_id
                          AND d.donation_type = x.donation_type), 0)
    )
    BEGIN
        THROW 50011, 'Donation cannot be changed or deleted: its value has already been distributed', 1;
    END
END
GO
