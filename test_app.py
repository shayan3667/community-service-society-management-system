"""Runs against a separate css_management_test database, so real data is untouched.
Run: python -m unittest"""
import threading
import unittest

import pyodbc

import app as web
import db
import setup_db
from demo_cases import CASES

TEST_DB = "css_management_test"


def setUpModule():
    global server
    server, _ = setup_db.find_server(db.DATABASE)
    setup_db.build(TEST_DB, server)
    db.DATABASE = TEST_DB


def tearDownModule():
    conn = db.connect("master", server, autocommit=True)
    conn.execute(f"DROP DATABASE {TEST_DB}")
    conn.close()


def rows(sql):
    conn = db.connect(TEST_DB, server)
    try:
        cur = conn.execute(sql)
        return [dict(zip([c[0] for c in cur.description], row)) for row in cur.fetchall()]
    finally:
        conn.close()


def signed_in(username, password="password1"):
    client = web.app.test_client()
    reply = client.post("/login", data={"username": username, "password": password})
    assert reply.status_code == 302, reply.data
    return client


def sign_up(**form):
    client = web.app.test_client()
    return client, client.post("/signup", data={"password": "password1", "confirm": "password1"} | form)


class AppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not rows("SELECT 1 x FROM AppUser WHERE username = 'admin'"):
            _, reply = sign_up(role="Admin", username="admin")
            assert reply.status_code == 302, reply.data

    def setUp(self):
        self.client = signed_in("admin")

    def test_every_page_loads(self):
        pages = ["/", "/volunteers", "/campaigns", "/campaigns/1", "/shifts", "/ledger", "/demo", "/contributions"]
        pages += [f"/{kind}/new" for kind in web.FORMS]
        pages += [f"/{kind}/1/edit" for kind in web.FORMS if kind != "shift"]
        for page in pages:
            with self.subTest(page):
                self.assertEqual(self.client.get(page).status_code, 200)
        for page in ["/campaigns/999", "/donor/999/edit", "/shift/1/edit"]:
            with self.subTest(page):
                self.assertEqual(self.client.get(page).status_code, 404)

    def test_every_demo_case_and_rollback(self):
        counts = """SELECT (SELECT COUNT(*) FROM Volunteer) v, (SELECT COUNT(*) FROM DriveCampaign) c,
                    (SELECT COUNT(*) FROM Donation) d, (SELECT COUNT(*) FROM AidDistribution) a"""
        before = rows(counts)
        with web.app.test_request_context():
            for case in CASES:
                with self.subTest(case[1]):
                    result = web.run_case(case)
                    self.assertTrue(result["passed"], result)
        self.assertEqual(rows(counts), before)
        self.assertIn(f"{len(CASES)} of {len(CASES)} behaved".encode(), self.client.post("/demo").data)

    def test_views(self):
        hours = {r["cms_id"]: (float(r["verified_hours"]), r["certificate_status"])
                 for r in rows("SELECT * FROM vw_volunteer_hours")}
        self.assertEqual(hours["401001"], (8.5, "Not Yet"))
        hope = rows("SELECT * FROM vw_ngo_summary WHERE ngo_name = 'Hope Education Trust'")[0]
        self.assertEqual((hope["total_campaigns"], hope["total_cash"], hope["total_items"]), (2, 11000, 150))
        items = rows("SELECT * FROM vw_campaign_inkind_balance WHERE campaign_id = 1")[0]
        self.assertEqual((items["items_donated"], items["items_distributed"]), (200, 180))

    def test_save_edit_and_database_rejection(self):
        form = {"campaign_id": 5, "donor_id": 1, "donation_type": "Cash", "amount_or_qty": "100",
                "donation_date": "2026-12-19"}
        self.assertEqual(self.client.post("/donation/new", data=form).status_code, 302)
        new_id = rows("SELECT MAX(donation_id) id FROM Donation")[0]["id"]
        self.client.post(f"/donation/{new_id}/edit", data=form | {"amount_or_qty": "150"})
        self.assertEqual(rows(f"SELECT amount_or_qty a FROM Donation WHERE donation_id = {new_id}")[0]["a"], 150)

        aid = {"campaign_id": 5, "distribution_type": "Cash", "recipient_group": "Too much",
               "quantity_or_amount": "151", "dist_date": "2026-12-19"}
        reply = self.client.post("/distribution/new", data=aid)
        self.assertEqual(reply.status_code, 400)
        self.assertIn(b"Distribution exceeds total donations", reply.data)
        self.assertFalse(rows("SELECT 1 FROM AidDistribution WHERE recipient_group = 'Too much'"))

    def test_shift_is_logged_verified_then_locked(self):
        self.client.post("/shifts/10/log", data={"hours": "7.5"})
        self.client.post("/shifts/10/verify")
        reply = self.client.post("/shifts/10/log", data={"hours": "9"}, follow_redirects=True)
        self.assertIn(b"already verified", reply.data)
        self.assertEqual(rows("SELECT hours_logged h, verified v FROM VolunteerAssignment WHERE assignment_id = 10"),
                         [{"h": 7.5, "v": True}])

    def test_optional_email_and_unicode_names(self):
        for cms_id in ("900001", "900002"):
            form = {"cms_id": cms_id, "name": "عائشہ O'Neil?", "dept": "Computer Science", "semester": "1"}
            self.assertEqual(self.client.post("/volunteer/new", data=form).status_code, 302)
        self.assertIn("عائشہ".encode(), self.client.get("/volunteers").data)

    def test_simultaneous_distributions_cannot_overspend(self):
        # Campaign 1 has Rs 15,000 left, and both people try to give out all of it.
        barrier, outcomes = threading.Barrier(2), []

        def give():
            conn = db.connect(TEST_DB, server)
            barrier.wait()
            try:
                conn.execute("""INSERT INTO AidDistribution (campaign_id, distribution_type, recipient_group,
                                quantity_or_amount, dist_date) VALUES (1, 'Cash', 'Race', 15000, GETDATE())""")
                conn.commit()
                outcomes.append("saved")
            except pyodbc.Error:
                outcomes.append("blocked")
            finally:
                conn.close()

        threads = [threading.Thread(target=give) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sorted(outcomes), ["blocked", "saved"])

    def test_sign_in_is_needed(self):
        anonymous = web.app.test_client()
        for page in ["/", "/ledger", "/contributions"]:
            with self.subTest(page):
                self.assertTrue(anonymous.get(page).headers["Location"].endswith("/login"))
        self.assertEqual(anonymous.get("/signup").status_code, 200)
        self.assertEqual(anonymous.post("/login", data={"username": "admin", "password": "wrong"}).status_code, 401)

    def test_sign_up_rules(self):
        _, reply = sign_up(role="Admin", username="second_admin")
        self.assertIn(b"volunteer or an NGO", reply.data)  # only the first account can be an admin
        _, reply = sign_up(role="Volunteer", username="admin", cms_id="401002")
        self.assertIn(b"username is taken", reply.data)
        _, reply = sign_up(role="Volunteer", username="short", cms_id="401002", confirm="different")
        self.assertIn(b"passwords are different", reply.data)
        _, reply = sign_up(role="Volunteer", username="newbie", cms_id="999999", name="New Person")
        self.assertIn(b"need a CMS ID, name, department and semester", reply.data)
        self.assertFalse(rows("SELECT 1 x FROM AppUser WHERE username IN ('second_admin', 'short', 'newbie')"))

    def test_volunteer_view(self):
        # Laiba (401003) is already a volunteer, so the CMS ID alone links the account.
        client, reply = sign_up(role="Volunteer", username="laiba", cms_id="401003")
        self.assertEqual(reply.status_code, 302)
        _, again = sign_up(role="Volunteer", username="laiba2", cms_id="401003")
        self.assertIn(b"already has an account", again.data)
        home = client.get("/").data.decode()
        self.assertIn("Laiba Batool", home)
        self.assertNotIn(">Verify<", home)
        self.assertTrue(client.get("/ledger").headers["Location"].endswith("/"))

        mine = rows("""SELECT a.assignment_id id FROM VolunteerAssignment a JOIN Volunteer v ON v.volunteer_id = a.volunteer_id
                       WHERE v.cms_id = '401003' AND a.verified = 0""")[0]["id"]
        other = rows("""SELECT a.assignment_id id FROM VolunteerAssignment a JOIN Volunteer v ON v.volunteer_id = a.volunteer_id
                        WHERE v.cms_id <> '401003'""")[0]["id"]
        self.assertEqual(client.post(f"/shifts/{mine}/verify").status_code, 403)
        self.assertEqual(client.post(f"/shifts/{other}/log", data={"hours": "3"}).status_code, 403)
        self.assertEqual(client.post(f"/shifts/{mine}/log", data={"hours": "3"}).status_code, 302)
        self.assertEqual(rows(f"SELECT hours_logged h FROM VolunteerAssignment WHERE assignment_id = {mine}")[0]["h"], 3)

    def test_new_volunteer_and_ngo_views(self):
        client, reply = sign_up(role="Volunteer", username="fresh", cms_id="555555", name="Fresh Face",
                                dept="Computer Science", semester="2")
        self.assertEqual(reply.status_code, 302)
        self.assertIn(b"Fresh Face", client.get("/").data)

        client, reply = sign_up(role="NGO", username="hope", ngo_name="Hope Education Trust")
        self.assertEqual(reply.status_code, 302)
        home = client.get("/").data.decode()
        self.assertIn("Hope Education Trust", home)
        self.assertNotIn("/edit", home)
        self.assertTrue(client.get("/volunteers").headers["Location"].endswith("/"))
        self.assertEqual(client.get("/contributions").status_code, 200)

    def test_other_sites_cannot_post(self):
        self.assertEqual(self.client.post("/demo", headers={"Origin": "http://evil.example"}).status_code, 403)
        self.assertEqual(self.client.post("/demo", headers={"Origin": "http://localhost"}).status_code, 200)


if __name__ == "__main__":
    unittest.main()
