

DROP DATABASE IF EXISTS css_management;
CREATE DATABASE css_management;
USE css_management;

--  Volunteers 

CREATE TABLE Volunteer (
    volunteer_id INT AUTO_INCREMENT PRIMARY KEY,
    cms_id       VARCHAR(20)  NOT NULL UNIQUE,
    name         VARCHAR(100) NOT NULL,
    dept         VARCHAR(50)  NOT NULL,
    semester     INT          NOT NULL,
    phone        VARCHAR(20),
    email        VARCHAR(100) UNIQUE,
    CONSTRAINT chk_volunteer_semester CHECK (semester BETWEEN 1 AND 8)
);

CREATE TABLE ExecutiveMember (
    exec_id      INT AUTO_INCREMENT PRIMARY KEY,
    volunteer_id INT         NOT NULL,
    position     VARCHAR(50) NOT NULL,
    tenure_year  YEAR        NOT NULL,
    CONSTRAINT fk_exec_volunteer FOREIGN KEY (volunteer_id)
        REFERENCES Volunteer(volunteer_id) ON DELETE CASCADE,
    CONSTRAINT uq_exec_position_year UNIQUE (position, tenure_year)
);

--  NGOs & Campaigns 

CREATE TABLE PartnerNGO (
    ngo_id        INT AUTO_INCREMENT PRIMARY KEY,
    ngo_name      VARCHAR(100) NOT NULL UNIQUE,
    focus_area    VARCHAR(100),
    focal_person  VARCHAR(100),
    contact_phone VARCHAR(20),
    city          VARCHAR(50)
);

CREATE TABLE DriveCampaign (
    campaign_id INT AUTO_INCREMENT PRIMARY KEY,
    ngo_id      INT          NOT NULL,
    title       VARCHAR(150) NOT NULL,
    drive_type  ENUM('Ration Drive','Charity Fundraiser','Orphanage Visit',
                     'School Visit','Educational Drive','Other') NOT NULL,
    location    VARCHAR(150),
    start_date  DATE NOT NULL,
    end_date    DATE NOT NULL,
    status      ENUM('Planned','Active','Completed','Cancelled')
                NOT NULL DEFAULT 'Planned',
    CONSTRAINT fk_campaign_ngo FOREIGN KEY (ngo_id)
        REFERENCES PartnerNGO(ngo_id),
    CONSTRAINT chk_campaign_dates CHECK (end_date >= start_date)
);

CREATE TABLE VolunteerAssignment (
    assignment_id INT AUTO_INCREMENT PRIMARY KEY,
    campaign_id   INT NOT NULL,
    volunteer_id  INT NOT NULL,
    task_role     VARCHAR(100),
    hours_logged  DECIMAL(4,1) NOT NULL DEFAULT 0,
    verified      BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT fk_assign_campaign FOREIGN KEY (campaign_id)
        REFERENCES DriveCampaign(campaign_id) ON DELETE CASCADE,
    CONSTRAINT fk_assign_volunteer FOREIGN KEY (volunteer_id)
        REFERENCES Volunteer(volunteer_id) ON DELETE CASCADE,
    CONSTRAINT uq_assign UNIQUE (campaign_id, volunteer_id),
    CONSTRAINT chk_hours CHECK (hours_logged >= 0 AND hours_logged <= 24)
);

--  Donors & Donations 

CREATE TABLE Donor (
    donor_id     INT AUTO_INCREMENT PRIMARY KEY,
    donor_name   VARCHAR(100) NOT NULL,
    donor_type   ENUM('Student','Faculty','External Sponsor') NOT NULL,
    contact_info VARCHAR(100)
);

CREATE TABLE Donation (
    donation_id   INT AUTO_INCREMENT PRIMARY KEY,
    donor_id      INT NOT NULL,
    campaign_id   INT NOT NULL,
    donation_type ENUM('Cash','In-Kind') NOT NULL,
    amount_or_qty DECIMAL(12,2) NOT NULL,
    donation_date DATE NOT NULL,
    CONSTRAINT fk_donation_donor FOREIGN KEY (donor_id)
        REFERENCES Donor(donor_id),
    CONSTRAINT fk_donation_campaign FOREIGN KEY (campaign_id)
        REFERENCES DriveCampaign(campaign_id),
    CONSTRAINT chk_donation_amount CHECK (amount_or_qty > 0)
);

-- ---------- MEMBER 4: Aid Distribution ----------
-- NOTE: distribution_type is the ONE column added to the proposal.
-- It lets the trigger compare Cash with Cash and In-Kind with In-Kind.
-- ngo_id is nullable: NULL means given directly to beneficiaries.

CREATE TABLE AidDistribution (
    distribution_id   INT AUTO_INCREMENT PRIMARY KEY,
    campaign_id       INT NOT NULL,
    ngo_id            INT NULL,
    distribution_type ENUM('Cash','In-Kind') NOT NULL,
    recipient_group   VARCHAR(150) NOT NULL,
    item_description  VARCHAR(200),
    quantity_or_amount DECIMAL(12,2) NOT NULL,
    dist_date         DATE NOT NULL,
    CONSTRAINT fk_dist_campaign FOREIGN KEY (campaign_id)
        REFERENCES DriveCampaign(campaign_id),
    CONSTRAINT fk_dist_ngo FOREIGN KEY (ngo_id)
        REFERENCES PartnerNGO(ngo_id),
    CONSTRAINT chk_dist_amount CHECK (quantity_or_amount > 0)
);

--  TRIGGER 
-- Blocks a disbursement if total distributed (same type) for the
-- campaign would exceed total donated (same type).

DELIMITER $$

CREATE TRIGGER trg_prevent_overdistribution
BEFORE INSERT ON AidDistribution
FOR EACH ROW
BEGIN
    DECLARE total_donated DECIMAL(12,2);
    DECLARE total_distributed DECIMAL(12,2);

    SELECT COALESCE(SUM(amount_or_qty), 0) INTO total_donated
    FROM Donation
    WHERE campaign_id = NEW.campaign_id
      AND donation_type = NEW.distribution_type;

    SELECT COALESCE(SUM(quantity_or_amount), 0) INTO total_distributed
    FROM AidDistribution
    WHERE campaign_id = NEW.campaign_id
      AND distribution_type = NEW.distribution_type;

    IF total_distributed + NEW.quantity_or_amount > total_donated THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Distribution exceeds total donations collected for this campaign';
    END IF;
END$$

DELIMITER ;
