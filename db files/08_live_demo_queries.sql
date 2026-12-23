-- Website-to-database demonstration
-- Highlight one numbered SELECT and press F5 to refresh just that table.
-- Save a change on the website, then rerun the same SELECT.
-- SSMS displays a snapshot from the last execution.
-- Every query names css_management explicitly, so it also works from master.

-- 1. Volunteers: add/edit/delete a volunteer on the website.
SELECT volunteer_id, cms_id, name, dept, semester, phone, email
FROM css_management.dbo.Volunteer
ORDER BY volunteer_id DESC;

-- 2. Executive members: add/edit/delete an executive role.
SELECT exec_id, volunteer_id, position, tenure_year
FROM css_management.dbo.ExecutiveMember
ORDER BY exec_id DESC;

-- 3. Partner NGOs: add/edit/delete an NGO.
SELECT ngo_id, ngo_name, focus_area, focal_person, contact_phone, city
FROM css_management.dbo.PartnerNGO
ORDER BY ngo_id DESC;

-- 4. Campaigns: add/edit a drive or save its donation goal in Community.
SELECT campaign_id, ngo_id, title, drive_type, location,
       start_date, end_date, status, cash_goal
FROM css_management.dbo.DriveCampaign
ORDER BY campaign_id DESC;

-- 5. Volunteer assignments: assign a volunteer, log hours, or verify a shift.
SELECT assignment_id, campaign_id, volunteer_id, task_role, hours_logged, verified
FROM css_management.dbo.VolunteerAssignment
ORDER BY assignment_id DESC;

-- 6. Donors: add/edit/delete a donor.
SELECT donor_id, donor_name, donor_type, contact_info
FROM css_management.dbo.Donor
ORDER BY donor_id DESC;

-- 7. Donations: add/edit/delete a donation.
SELECT donation_id, donor_id, campaign_id, donation_type, amount_or_qty, donation_date
FROM css_management.dbo.Donation
ORDER BY donation_id DESC;

-- 8. Aid distributions: record/edit/delete aid given out.
SELECT distribution_id, campaign_id, ngo_id, distribution_type,
       recipient_group, item_description, quantity_or_amount, dist_date
FROM css_management.dbo.AidDistribution
ORDER BY distribution_id DESC;

-- 9. Accounts: create a volunteer/NGO account or delete an account as admin.
-- Password hashes are excluded from the presentation.
SELECT user_id, username, role, volunteer_id, ngo_id
FROM css_management.dbo.AppUser
ORDER BY user_id DESC;

-- 10. Weekly board: pin a note as admin, mark it done, or delete it.
SELECT task_id, user_id, title, due_date, kind, color, done,
       assigned_volunteer, assigned_ngo
FROM css_management.dbo.WeeklyTask
ORDER BY task_id DESC;

-- 11. Feedback: submit feedback in Community or delete it as admin.
SELECT feedback_id, author, author_id, body, created_at
FROM css_management.dbo.SocietyFeedback
ORDER BY feedback_id DESC;

-- 12. Campaign photos: upload a picture with a caption or delete it as admin.
-- Show metadata and stored size, keeping image bytes out of the results grid.
SELECT photo_id, campaign_id, author, caption,
       DATALENGTH(picture) AS stored_image_bytes
FROM css_management.dbo.CampaignPhoto
ORDER BY photo_id DESC;
