SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
GO
USE css_management;
GO

--  verified hours per volunteer + certificate eligibility
-- (Assumed rule: 10 verified hours needed.)
CREATE OR ALTER VIEW vw_volunteer_hours AS
SELECT v.volunteer_id, v.cms_id, v.name,
       COALESCE(SUM(CASE WHEN va.verified = 1 THEN va.hours_logged END), 0) AS verified_hours,
       CASE WHEN COALESCE(SUM(CASE WHEN va.verified = 1 THEN va.hours_logged END), 0) >= 10
            THEN 'Eligible' ELSE 'Not Yet' END AS certificate_status
FROM Volunteer v
LEFT JOIN VolunteerAssignment va ON v.volunteer_id = va.volunteer_id
GROUP BY v.volunteer_id, v.cms_id, v.name;
GO

--  campaign fund balances (cash)
CREATE OR ALTER VIEW vw_campaign_cash_balance AS
SELECT c.campaign_id, c.title,
       COALESCE((SELECT SUM(amount_or_qty) FROM Donation d
                 WHERE d.campaign_id = c.campaign_id AND d.donation_type = 'Cash'), 0) AS cash_donated,
       COALESCE((SELECT SUM(quantity_or_amount) FROM AidDistribution a
                 WHERE a.campaign_id = c.campaign_id AND a.distribution_type = 'Cash'), 0) AS cash_distributed
FROM DriveCampaign c;
GO

--  campaign inventory balances (in-kind items)
CREATE OR ALTER VIEW vw_campaign_inkind_balance AS
SELECT c.campaign_id, c.title,
       COALESCE((SELECT SUM(amount_or_qty) FROM Donation d
                 WHERE d.campaign_id = c.campaign_id AND d.donation_type = 'In-Kind'), 0) AS items_donated,
       COALESCE((SELECT SUM(quantity_or_amount) FROM AidDistribution a
                 WHERE a.campaign_id = c.campaign_id AND a.distribution_type = 'In-Kind'), 0) AS items_distributed
FROM DriveCampaign c;
GO

--  NGO-wise contribution summary (multi-table JOIN + GROUP BY)
-- COUNT(DISTINCT) because the join repeats a campaign once per donation.
CREATE OR ALTER VIEW vw_ngo_summary AS
SELECT n.ngo_id, n.ngo_name,
       COUNT(DISTINCT c.campaign_id) AS total_campaigns,
       COALESCE(SUM(CASE WHEN d.donation_type = 'Cash' THEN d.amount_or_qty END), 0) AS total_cash,
       COALESCE(SUM(CASE WHEN d.donation_type = 'In-Kind' THEN d.amount_or_qty END), 0) AS total_items
FROM PartnerNGO n
LEFT JOIN DriveCampaign c ON c.ngo_id = n.ngo_id
LEFT JOIN Donation d ON d.campaign_id = c.campaign_id
GROUP BY n.ngo_id, n.ngo_name;
GO
