
USE css_management;

--  verified hours per volunteer + certificate eligibility 
-- (Assumed rule: 10 verified hours needed. )
CREATE OR REPLACE VIEW vw_volunteer_hours AS
SELECT v.volunteer_id, v.cms_id, v.name,
       COALESCE(SUM(CASE WHEN va.verified THEN va.hours_logged END), 0) AS verified_hours,
       CASE WHEN COALESCE(SUM(CASE WHEN va.verified THEN va.hours_logged END), 0) >= 10
            THEN 'Eligible' ELSE 'Not Yet' END AS certificate_status
FROM Volunteer v
LEFT JOIN VolunteerAssignment va ON v.volunteer_id = va.volunteer_id
GROUP BY v.volunteer_id, v.cms_id, v.name;

-- campaigns per NGO 
SELECT n.ngo_name, COUNT(c.campaign_id) AS total_campaigns
FROM PartnerNGO n
LEFT JOIN DriveCampaign c ON n.ngo_id = c.ngo_id
GROUP BY n.ngo_id, n.ngo_name;

--  campaign fund balances (cash) 
CREATE OR REPLACE VIEW vw_campaign_cash_balance AS
SELECT c.campaign_id, c.title,
       COALESCE((SELECT SUM(amount_or_qty) FROM Donation d
                 WHERE d.campaign_id = c.campaign_id AND d.donation_type = 'Cash'), 0) AS cash_donated,
       COALESCE((SELECT SUM(quantity_or_amount) FROM AidDistribution a
                 WHERE a.campaign_id = c.campaign_id AND a.distribution_type = 'Cash'), 0) AS cash_distributed
FROM DriveCampaign c;

-- NGO-wise contribution summary (multi-table JOIN + GROUP BY)
SELECT n.ngo_name, c.title, SUM(d.amount_or_qty) AS total_cash
FROM Donation d
JOIN DriveCampaign c ON d.campaign_id = c.campaign_id
JOIN PartnerNGO n ON c.ngo_id = n.ngo_id
WHERE d.donation_type = 'Cash'
GROUP BY n.ngo_name, c.title;

-- test the trigger (this INSERT must FAIL) 
INSERT INTO AidDistribution (campaign_id, ngo_id, distribution_type, recipient_group, quantity_or_amount, dist_date)
VALUES (1, 5, 'Cash', 'Test', 999999, CURDATE());
