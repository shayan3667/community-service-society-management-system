-- Sign-in accounts. Each account is an Admin, a Volunteer or an NGO.
-- Safe to run again: setup_db.py runs it on existing databases too.

USE css_management;
GO
IF OBJECT_ID('AppUser') IS NULL
BEGIN
    CREATE TABLE AppUser (
        user_id       INT IDENTITY(1,1) PRIMARY KEY,
        username      VARCHAR(50)  NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        role          VARCHAR(10)  NOT NULL,
        volunteer_id  INT NULL,
        ngo_id        INT NULL,
        CONSTRAINT fk_user_volunteer FOREIGN KEY (volunteer_id)
            REFERENCES Volunteer(volunteer_id) ON DELETE CASCADE,
        CONSTRAINT fk_user_ngo FOREIGN KEY (ngo_id)
            REFERENCES PartnerNGO(ngo_id) ON DELETE CASCADE,
        CONSTRAINT chk_user_role CHECK (
            (role = 'Admin'     AND volunteer_id IS NULL     AND ngo_id IS NULL) OR
            (role = 'Volunteer' AND volunteer_id IS NOT NULL AND ngo_id IS NULL) OR
            (role = 'NGO'       AND ngo_id IS NOT NULL       AND volunteer_id IS NULL))
    );
    -- One account per volunteer and per NGO.
    CREATE UNIQUE INDEX uq_user_volunteer ON AppUser(volunteer_id) WHERE volunteer_id IS NOT NULL;
    CREATE UNIQUE INDEX uq_user_ngo ON AppUser(ngo_id) WHERE ngo_id IS NOT NULL;
END
GO
