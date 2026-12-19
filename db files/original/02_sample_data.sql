
USE css_management;


INSERT INTO Volunteer (cms_id, name, dept, semester, phone, email) VALUES
('401001','Muhammad Shayan Sarfraz','Software Engineering',3,'0300-1111111','shayan@mcs.edu.pk'),
('401002','Taha Ahmed','Software Engineering',3,'0300-2222222','taha@mcs.edu.pk'),
('401003','Laiba Batool','Software Engineering',3,'0300-3333333','laiba@mcs.edu.pk'),
('401004','Noor Fatima','Software Engineering',3,'0300-4444444','noor@mcs.edu.pk'),
('401005','Ali Raza','Computer Engineering',5,'0300-5555555','ali@mcs.edu.pk'),
('401006','Hira Khan','Electrical Engineering',4,'0300-6666666','hira@mcs.edu.pk'),
('401007','Usman Tariq','Computer Science',6,'0300-7777777','usman@mcs.edu.pk'),
('401008','Ayesha Malik','Software Engineering',2,'0300-8888888','ayesha@mcs.edu.pk');

INSERT INTO ExecutiveMember (volunteer_id, position, tenure_year) VALUES
(5,'President',2026),
(6,'Finance Lead',2026),
(7,'Logistics Head',2026);


INSERT INTO PartnerNGO (ngo_name, focus_area, focal_person, contact_phone, city) VALUES
('Edhi Welfare Support','Emergency Relief','Bilal Hussain','051-1110001','Rawalpindi'),
('Hope Education Trust','Education','Sana Iqbal','051-1110002','Islamabad'),
('Roshni Orphan Care','Orphan Support','Farhan Ahmed','051-1110003','Rawalpindi'),
('Zindagi Health Foundation','Healthcare','Dr. Maria Shah','051-1110004','Islamabad'),
('Khidmat Ration Network','Food Relief','Imran Sheikh','051-1110005','Rawalpindi');

INSERT INTO DriveCampaign (ngo_id, title, drive_type, location, start_date, end_date, status) VALUES
(5,'Winter Ration Drive 2026','Ration Drive','Rawalpindi','2026-11-01','2026-12-10','Active'),
(2,'Books for Schools','Educational Drive','Islamabad','2026-10-05','2026-10-30','Completed'),
(3,'Orphanage Visit Day','Orphanage Visit','Roshni Home, Rawalpindi','2026-11-20','2026-11-20','Completed'),
(1,'Charity Fundraiser Night','Charity Fundraiser','NUST MCS Auditorium','2026-12-15','2026-12-15','Completed'),
(4,'Free Medical Camp Support','Other','Islamabad','2027-01-10','2027-01-12','Planned'),
(2,'Government School Visit','School Visit','Rawalpindi','2026-12-05','2026-12-05','Completed');

INSERT INTO VolunteerAssignment (campaign_id, volunteer_id, task_role, hours_logged, verified) VALUES
(1,1,'Packing Lead',6.0,TRUE),
(1,2,'Distribution',5.5,TRUE),
(1,3,'Registration Desk',4.0,FALSE),
(2,4,'Book Collection',3.0,TRUE),
(2,1,'Transport',2.5,TRUE),
(3,3,'Coordinator',5.0,TRUE),
(3,8,'Activity Helper',4.5,TRUE),
(4,5,'Event Manager',8.0,TRUE),
(4,6,'Cash Desk',7.0,TRUE),
(4,2,'Stage Support',6.0,FALSE),
(6,7,'Teaching Assistant',4.0,TRUE),
(6,4,'Teaching Assistant',4.0,TRUE);


INSERT INTO Donor (donor_name, donor_type, contact_info) VALUES
('Ahmed Khan','Student','ahmed.k@mcs.edu.pk'),
('Dr. Saima Rauf','Faculty','saima.r@mcs.edu.pk'),
('Prof. Kamran Ali','Faculty','kamran.a@mcs.edu.pk'),
('Bright Future Traders','External Sponsor','0321-9000001'),
('Nadeem Foods Pvt Ltd','External Sponsor','0321-9000002'),
('Zainab Qureshi','Student','zainab.q@mcs.edu.pk'),
('Hassan Mirza','Student','hassan.m@mcs.edu.pk'),
('Al-Noor Bookstore','External Sponsor','0321-9000003');

-- Donations: distributions below must stay within these totals
INSERT INTO Donation (donor_id, campaign_id, donation_type, amount_or_qty, donation_date) VALUES
(4,1,'Cash',50000,'2026-11-05'),
(2,1,'Cash',20000,'2026-11-10'),
(1,1,'Cash',5000,'2026-11-12'),
(5,1,'In-Kind',200,'2026-11-15'),       -- 200 food packs
(8,2,'In-Kind',150,'2026-10-10'),       -- 150 books
(6,2,'Cash',3000,'2026-10-12'),
(3,3,'Cash',10000,'2026-11-18'),
(7,3,'In-Kind',40,'2026-11-19'),        -- 40 gift packs
(4,4,'Cash',60000,'2026-12-10'),
(2,4,'Cash',15000,'2026-12-11'),
(1,4,'Cash',2000,'2026-12-14'),
(3,6,'Cash',8000,'2026-12-01');

--  (trigger checks these against donations) 
INSERT INTO AidDistribution (campaign_id, ngo_id, distribution_type, recipient_group, item_description, quantity_or_amount, dist_date) VALUES
(1,5,'Cash','Khidmat Ration Network','Funds for ration purchase',60000,'2026-11-25'),
(1,NULL,'In-Kind','Flood-affected families, Rawalpindi','Food packs',180,'2026-12-01'),
(2,2,'In-Kind','Government primary schools','Books',140,'2026-10-25'),
(3,3,'Cash','Roshni Orphan Care','Activity and gift funds',9000,'2026-11-20'),
(4,1,'Cash','Edhi Welfare Support','Fundraiser proceeds',70000,'2026-12-16'),
(6,2,'Cash','Hope Education Trust','Stationery for students',7000,'2026-12-06');
