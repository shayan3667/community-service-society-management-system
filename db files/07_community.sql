USE css_management;
GO
IF COL_LENGTH('DriveCampaign','cash_goal') IS NULL
 ALTER TABLE DriveCampaign ADD cash_goal INT NULL CHECK(cash_goal > 0);
IF OBJECT_ID('SocietyFeedback') IS NULL
 CREATE TABLE SocietyFeedback(feedback_id INT IDENTITY PRIMARY KEY, author NVARCHAR(50) NOT NULL, body NVARCHAR(1000) NOT NULL, created_at DATETIME2 DEFAULT SYSDATETIME());
IF OBJECT_ID('CampaignPhoto') IS NULL
 CREATE TABLE CampaignPhoto(photo_id INT IDENTITY PRIMARY KEY, campaign_id INT NOT NULL REFERENCES DriveCampaign(campaign_id) ON DELETE CASCADE, author NVARCHAR(50) NOT NULL, caption NVARCHAR(160) NOT NULL, picture VARBINARY(MAX) NOT NULL);
GO
IF COL_LENGTH('WeeklyTask','assigned_volunteer') IS NULL
 ALTER TABLE WeeklyTask ADD assigned_volunteer INT NULL REFERENCES Volunteer(volunteer_id), assigned_ngo INT NULL REFERENCES PartnerNGO(ngo_id);
GO
IF COL_LENGTH('SocietyFeedback','author_id') IS NULL
 ALTER TABLE SocietyFeedback ADD author_id INT NULL REFERENCES AppUser(user_id) ON DELETE SET NULL;
GO
