"""Community Service Society Management System. Run: python app.py"""
import os
import re
import sys
import threading
import webbrowser
from datetime import date, timedelta
from inspect import cleandoc
from urllib.parse import urlsplit

import pyodbc
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import db
from db import error_text
from demo_cases import CASES

app = Flask(__name__)
app.secret_key = os.urandom(32)  # signs the sign-in cookie, so everyone signs in again after a restart
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024
app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

ROLES = ["Admin", "Volunteer", "NGO"]
OPEN_PAGES = {"login", "signup", "static"}
# Admins can open every page. The others only these.
ROLE_PAGES = {"Volunteer": {"dashboard", "contributions", "logout", "shift_action", "community", "feedback", "upload_photo", "photo", "board_toggle"},
              "NGO": {"dashboard", "contributions", "logout", "community", "feedback", "upload_photo", "photo", "board_toggle"}}

DEPTS = ["Software Engineering", "Computer Engineering", "Electrical Engineering", "Computer Science"]
DRIVE_TYPES = ["Ration Drive", "Charity Fundraiser", "Orphanage Visit", "School Visit", "Educational Drive", "Other"]
KINDS = ["Cash", "In-Kind"]
VOLUNTEERS = "SELECT volunteer_id AS id, CONCAT(name, ' (', cms_id, ')') AS label FROM Volunteer ORDER BY name"
NGOS = "SELECT ngo_id AS id, ngo_name AS label FROM PartnerNGO ORDER BY ngo_name"
CAMPAIGNS = "SELECT campaign_id AS id, title AS label FROM DriveCampaign ORDER BY start_date DESC"
DONORS = "SELECT donor_id AS id, donor_name AS label FROM Donor ORDER BY donor_name"

# Table and column names in SQL come only from here, never from the request.
# Field: (column, label, input type or list of choices or SQL for choices, required)
FORMS = {
    "volunteer": ("Volunteer", "volunteer_id", "volunteers", [
        ("cms_id", "CMS ID", "text", True), ("name", "Name", "text", True),
        ("dept", "Department", DEPTS, True), ("semester", "Semester (1 to 8)", "number", True),
        ("phone", "Phone", "tel", False), ("email", "Email", "email", False)]),
    "executive": ("ExecutiveMember", "exec_id", "volunteers", [
        ("volunteer_id", "Volunteer", VOLUNTEERS, True), ("position", "Position", "text", True),
        ("tenure_year", "Tenure year", "number", True)]),
    "ngo": ("PartnerNGO", "ngo_id", "campaigns", [
        ("ngo_name", "NGO name", "text", True), ("focus_area", "Focus area", "text", False),
        ("focal_person", "Focal person", "text", False), ("contact_phone", "Contact phone", "tel", False),
        ("city", "City", "text", False)]),
    "campaign": ("DriveCampaign", "campaign_id", "campaigns", [
        ("title", "Title", "text", True), ("ngo_id", "Partner NGO", NGOS, True),
        ("drive_type", "Drive type", DRIVE_TYPES, True), ("location", "Location", "text", False),
        ("start_date", "Start date", "date", True), ("end_date", "End date", "date", True),
        ("status", "Status", ["Planned", "Active", "Completed", "Cancelled"], True)]),
    "shift": ("VolunteerAssignment", "assignment_id", "shifts", [
        ("campaign_id", "Campaign", CAMPAIGNS, True), ("volunteer_id", "Volunteer", VOLUNTEERS, True),
        ("task_role", "Task or role", "text", False)]),
    "donor": ("Donor", "donor_id", "ledger", [
        ("donor_name", "Donor name", "text", True),
        ("donor_type", "Donor type", ["Student", "Faculty", "External Sponsor"], True),
        ("contact_info", "Contact", "text", False)]),
    "donation": ("Donation", "donation_id", "ledger", [
        ("campaign_id", "Campaign", CAMPAIGNS, True), ("donor_id", "Donor", DONORS, True),
        ("donation_type", "Type", KINDS, True), ("amount_or_qty", "Amount (Rs) or quantity", "number", True),
        ("donation_date", "Date", "date", True)]),
    "distribution": ("AidDistribution", "distribution_id", "ledger", [
        ("campaign_id", "Campaign", CAMPAIGNS, True), ("distribution_type", "Type", KINDS, True),
        ("quantity_or_amount", "Amount (Rs) or quantity", "number", True),
        ("recipient_group", "Recipient", "text", True),
        ("ngo_id", "Through NGO (blank if given directly)", NGOS, False),
        ("item_description", "Description", "text", False), ("dist_date", "Date", "date", True)]),
}


def literal(value):
    """Formats a parameter for the Show SQL panel only. Real queries always send it separately."""
    if value is None:
        return "NULL"
    return str(value) if isinstance(value, int) else "'" + str(value).replace("'", "''") + "'"


def query(sql, args=()):
    """Run SQL, remember it for the Show SQL panel, and return the last result as dicts."""
    if "db" not in g:
        g.db = db.connect(db.DATABASE)
    sql = cleandoc(sql)
    values = iter(args)
    g.setdefault("queries", []).append("".join(
        literal(next(values)) if part == "?" else part for part in re.split(r"(\?)", sql)))
    cur = g.db.execute(sql, *args)
    rows = []
    while True:
        if cur.description:
            names = [column[0] for column in cur.description]
            rows = [dict(zip(names, row)) for row in cur.fetchall()]
        if not cur.nextset():
            return rows


def saved(message):
    """Commit, then carry the SQL that ran over to the next page."""
    g.db.commit()
    flash(message, "ok")
    flash("\n\n".join(g.queries), "sql")


@app.before_request
def same_origin_only():
    origin = request.headers.get("Origin")
    if request.method == "POST" and origin and urlsplit(origin).netloc != request.host:
        abort(403)


@app.before_request
def signed_in_only():
    if request.endpoint is None or request.endpoint in OPEN_PAGES:  # None: the page does not exist
        return None
    user = session.get("user")
    if not user:
        return redirect(url_for("login"))
    if not query("SELECT user_id FROM AppUser WHERE user_id = ?", (user["user_id"],)):
        session.clear()
        return redirect(url_for("login"))
    if user["role"] != "Admin" and request.endpoint not in ROLE_PAGES[user["role"]]:
        flash("That page is only for admins.", "error")
        return redirect(url_for("dashboard"))
    return None


@app.teardown_appcontext
def close_db(_):
    if "db" in g:
        g.pop("db").close()  # closing rolls back anything uncommitted


@app.template_filter("num")
def num(value):
    return f"{value:,.2f}".rstrip("0").rstrip(".")


@app.errorhandler(pyodbc.Error)
def database_down(e):
    return render_template("error.html", error=error_text(e)), 500


@app.get("/")
def dashboard():
    user = session["user"]
    if user["role"] == "Volunteer":
        return volunteer_home(user["volunteer_id"])
    if user["role"] == "NGO":
        return ngo_home(user["ngo_id"])
    return render_template(
        "dashboard.html",
        totals=query("""
            SELECT (SELECT COUNT(*) FROM Volunteer) AS volunteers,
                   (SELECT COUNT(*) FROM DriveCampaign WHERE status = 'Active') AS active,
                   (SELECT COALESCE(SUM(verified_hours), 0) FROM vw_volunteer_hours) AS hours,
                   (SELECT COALESCE(SUM(cash_donated - cash_distributed), 0)
                    FROM vw_campaign_cash_balance) AS cash_left""")[0],
        balances=balance_rows(),
        pending=shift_rows("WHERE a.verified = 0 AND a.hours_logged > 0"))


def volunteer_home(volunteer_id):
    me = query("""
        SELECT v.*, h.verified_hours, h.certificate_status
        FROM Volunteer v
        JOIN vw_volunteer_hours h ON h.volunteer_id = v.volunteer_id
        WHERE v.volunteer_id = ?""", (volunteer_id,))
    if not me:  # the volunteer was deleted, and their account with it
        return logout()
    return render_template(
        "volunteer_home.html", me=me[0],
        shifts=shift_rows("WHERE a.volunteer_id = ?", (volunteer_id,)),
        campaigns=query("""
            SELECT c.*, n.ngo_name
            FROM DriveCampaign c
            JOIN PartnerNGO n ON n.ngo_id = c.ngo_id
            WHERE c.status IN ('Planned', 'Active')
            ORDER BY c.start_date"""))


def ngo_home(ngo_id):
    ngo = query("""
        SELECT n.*, s.total_campaigns, s.total_cash, s.total_items
        FROM PartnerNGO n
        JOIN vw_ngo_summary s ON s.ngo_id = n.ngo_id
        WHERE n.ngo_id = ?""", (ngo_id,))
    if not ngo:
        return logout()
    return render_template(
        "ngo_home.html", ngo=ngo[0],
        campaigns=query("""
            SELECT * FROM DriveCampaign WHERE ngo_id = ? ORDER BY start_date DESC""", (ngo_id,)),
        balances=balance_rows("WHERE d.ngo_id = ?", (ngo_id,)),
        donations=donation_rows("WHERE c.ngo_id = ?", (ngo_id,)),
        distributions=distribution_rows("WHERE a.ngo_id = ? OR c.ngo_id = ?", (ngo_id, ngo_id)),
        shifts=shift_rows("WHERE c.ngo_id = ?", (ngo_id,)))


def balance_rows(where="", args=()):
    return query(f"""
        SELECT c.campaign_id, c.title, c.cash_donated, c.cash_distributed,
               c.cash_donated - c.cash_distributed AS cash_left,
               i.items_donated, i.items_distributed,
               i.items_donated - i.items_distributed AS items_left
        FROM vw_campaign_cash_balance c
        JOIN vw_campaign_inkind_balance i ON i.campaign_id = c.campaign_id
        JOIN DriveCampaign d ON d.campaign_id = c.campaign_id
        {where}
        ORDER BY c.campaign_id""", args)


def shift_rows(where="", args=()):
    return query(f"""
        SELECT a.assignment_id, a.task_role, a.hours_logged, a.verified,
               v.name, c.campaign_id, c.title, c.status
        FROM VolunteerAssignment a
        JOIN Volunteer v ON v.volunteer_id = a.volunteer_id
        JOIN DriveCampaign c ON c.campaign_id = a.campaign_id
        {where}
        ORDER BY a.verified, c.start_date DESC, v.name""", args)


def donation_rows(where="", args=()):
    return query(f"""
        SELECT d.*, n.donor_name, c.title
        FROM Donation d
        JOIN Donor n ON n.donor_id = d.donor_id
        JOIN DriveCampaign c ON c.campaign_id = d.campaign_id
        {where}
        ORDER BY d.donation_date DESC, d.donation_id DESC""", args)


def distribution_rows(where="", args=()):
    return query(f"""
        SELECT a.*, n.ngo_name, c.title
        FROM AidDistribution a
        LEFT JOIN PartnerNGO n ON n.ngo_id = a.ngo_id
        JOIN DriveCampaign c ON c.campaign_id = a.campaign_id
        {where}
        ORDER BY a.dist_date DESC, a.distribution_id DESC""", args)


@app.get("/volunteers")
def volunteers():
    return render_template(
        "volunteers.html",
        volunteers=query("""
            SELECT v.*, h.verified_hours, h.certificate_status
            FROM Volunteer v
            JOIN vw_volunteer_hours h ON h.volunteer_id = v.volunteer_id
            ORDER BY h.verified_hours DESC, v.name"""),
        executives=query("""
            SELECT e.*, v.name
            FROM ExecutiveMember e
            JOIN Volunteer v ON v.volunteer_id = e.volunteer_id
            ORDER BY e.tenure_year DESC, e.exec_id"""))


@app.get("/campaigns")
def campaigns():
    return render_template(
        "campaigns.html",
        campaigns=query("""
            SELECT c.*, n.ngo_name
            FROM DriveCampaign c
            JOIN PartnerNGO n ON n.ngo_id = c.ngo_id
            ORDER BY c.start_date DESC"""),
        ngos=query("""
            SELECT n.*, s.total_campaigns, s.total_cash, s.total_items
            FROM PartnerNGO n
            JOIN vw_ngo_summary s ON s.ngo_id = n.ngo_id
            ORDER BY n.ngo_name"""))


@app.get("/campaigns/<int:campaign_id>")
def campaign(campaign_id):
    found = query("""
        SELECT c.*, n.ngo_name
        FROM DriveCampaign c
        JOIN PartnerNGO n ON n.ngo_id = c.ngo_id
        WHERE c.campaign_id = ?""", (campaign_id,))
    if not found:
        abort(404)
    return render_template(
        "campaign.html", c=found[0],
        balance=query("EXEC sp_campaign_balance ?", (campaign_id,)),
        shifts=shift_rows("WHERE a.campaign_id = ?", (campaign_id,)),
        donations=donation_rows("WHERE d.campaign_id = ?", (campaign_id,)),
        distributions=distribution_rows("WHERE a.campaign_id = ?", (campaign_id,)))


@app.get("/shifts")
def shifts():
    return render_template("shifts.html", shifts=shift_rows())


@app.post("/shifts/<int:assignment_id>/<any(log, verify):action>")
def shift_action(assignment_id, action):
    user = session["user"]
    if user["role"] == "Volunteer":  # volunteers may only log hours on their own shifts
        owner = query("SELECT volunteer_id FROM VolunteerAssignment WHERE assignment_id = ?", (assignment_id,))
        if action != "log" or not owner or owner[0]["volunteer_id"] != user["volunteer_id"]:
            abort(403)
    try:
        if action == "log":
            query("EXEC sp_log_hours ?, ?", (assignment_id, request.form.get("hours") or None))
            saved("Hours logged.")
        else:
            query("EXEC sp_verify_shift ?", (assignment_id,))
            saved("Shift verified. Its hours now count towards the certificate.")
    except pyodbc.Error as e:
        flash(error_text(e), "error")
        flash("\n\n".join(g.get("queries", [])), "sql")
    return redirect(url_for("dashboard" if request.form.get("from") == "dashboard" else "shifts"))


@app.get("/ledger")
def ledger():
    return render_template(
        "ledger.html", donations=donation_rows(), distributions=distribution_rows(),
        donors=query("""
            SELECT n.donor_id, n.donor_name, n.donor_type, n.contact_info,
                   COUNT(d.donation_id) AS donations,
                   COALESCE(SUM(CASE WHEN d.donation_type = 'Cash' THEN d.amount_or_qty END), 0) AS cash
            FROM Donor n
            LEFT JOIN Donation d ON d.donor_id = n.donor_id
            GROUP BY n.donor_id, n.donor_name, n.donor_type, n.contact_info
            ORDER BY cash DESC, n.donor_name"""))


@app.route("/<any(volunteer, executive, ngo, campaign, shift, donor, donation, distribution):kind>/new",
           methods=["GET", "POST"])
@app.route("/<any(volunteer, executive, ngo, campaign, donor, donation, distribution):kind>/<int:row_id>/edit",
           methods=["GET", "POST"])
def edit(kind, row_id=None):
    table, pk, back, fields = FORMS[kind]
    columns = [f[0] for f in fields]
    error = None
    if row_id is None:
        values = {f[0]: date.today().isoformat() for f in fields if f[2] == "date"} | request.args.to_dict()
    else:
        found = query(f"SELECT {', '.join(columns)} FROM {table} WHERE {pk} = ?", (row_id,))
        if not found:
            abort(404)
        values = found[0]

    if request.method == "POST":
        values = {c: request.form.get(c, "").strip() or None for c in columns}
        try:
            for column, label, input_type, required in fields:
                if input_type == "tel" and values[column] and not re.fullmatch(r"[0-9]+", values[column]):
                    raise ValueError(f"{label} must contain digits only (0–9).")
            if row_id is None:
                query(f"INSERT INTO {table} ({', '.join(columns)})\nVALUES ({', '.join('?' * len(columns))})",
                      list(values.values()))
            else:
                query(f"UPDATE {table}\nSET {', '.join(c + ' = ?' for c in columns)}\nWHERE {pk} = ?",
                      [*values.values(), row_id])
            saved(f"{kind.capitalize()} saved.")
            if kind in ("shift", "donation", "distribution"):
                return redirect(url_for("campaign", campaign_id=values["campaign_id"]))
            return redirect(url_for(back))
        except ValueError as e:
            error = str(e)
        except pyodbc.Error as e:
            if "db" not in g:
                raise  # could not connect at all: show the error page
            g.db.rollback()
            error = error_text(e)

    inputs = [(column, label, kind_, required,
               [(r["id"], r["label"]) for r in query(kind_)] if str(kind_).startswith("SELECT")
               else [(o, o) for o in kind_] if isinstance(kind_, list) else None)
              for column, label, kind_, required in fields]
    page = render_template("form.html", kind=kind, row_id=row_id, inputs=inputs,
                           values=values, error=error, back=back)
    return page, 400 if error else 200


def sign_in(user_id):
    user = query("SELECT user_id, username, role, volunteer_id, ngo_id FROM AppUser WHERE user_id = ?",
                 (user_id,))[0]
    session.clear()
    session["user"] = user


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        found = query("SELECT user_id, password_hash FROM AppUser WHERE username = ?",
                      (request.form.get("username", "").strip(),))
        if found and check_password_hash(found[0]["password_hash"], request.form.get("password", "")):
            sign_in(found[0]["user_id"])
            return redirect(url_for("dashboard"))
        error = "Wrong username or password."
    no_admin = not query("SELECT 1 FROM AppUser WHERE role = 'Admin'")
    return render_template("login.html", error=error, no_admin=no_admin), 401 if error else 200


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


def blank(name):
    return request.form.get(name, "").strip() or None


@app.route("/signup", methods=["GET", "POST"])
def signup():
    # Only the very first account may be an admin. After that, people sign up as volunteers or NGOs.
    roles = ROLES if not query("SELECT 1 FROM AppUser WHERE role = 'Admin'") else ROLES[1:]
    error = None
    if request.method == "POST":
        try:
            user_id = create_account(roles)
            g.db.commit()
            sign_in(user_id)
            flash("Welcome! Your account is ready.", "ok")
            return redirect(url_for("dashboard"))
        except ValueError as e:
            error = str(e)
        except pyodbc.Error as e:
            if "db" not in g:
                raise
            error = error_text(e)
        g.db.rollback()
    page = render_template("signup.html", roles=roles, depts=DEPTS, values=request.form, error=error)
    return page, 400 if error else 200


def create_account(roles):
    """Checks the sign-up form and adds the account, plus its volunteer or NGO if new. Raises ValueError."""
    role, username, password = request.form.get("role"), blank("username") or "", request.form.get("password", "")
    if role not in roles:
        raise ValueError("Choose whether you are a volunteer or an NGO.")
    if not re.fullmatch(r"[A-Za-z0-9_.]{3,50}", username):
        raise ValueError("The username needs 3 to 50 letters, digits, dots or underscores.")
    if len(password) < 8:
        raise ValueError("The password needs at least 8 characters.")
    if password != request.form.get("confirm"):
        raise ValueError("The two passwords are different.")
    if query("SELECT 1 FROM AppUser WHERE username = ?", (username,)):
        raise ValueError("That username is taken. Try another one.")

    for field in ("phone", "contact_phone"):
        if blank(field) and not re.fullmatch(r"[0-9]+", blank(field)):
            raise ValueError("Phone numbers must contain digits only (0-9).")
    volunteer_id = ngo_id = None
    if role == "Volunteer":
        # shortcut: anyone who knows a CMS ID can claim that volunteer. Fine while the app only runs on
        # one PC; add email verification before putting it online.
        found = query("""
            SELECT v.volunteer_id, u.user_id
            FROM Volunteer v
            LEFT JOIN AppUser u ON u.volunteer_id = v.volunteer_id
            WHERE v.cms_id = ?""", (blank("cms_id"),))
        if found and found[0]["user_id"]:
            raise ValueError("This CMS ID already has an account. Sign in instead.")
        if found:
            volunteer_id = found[0]["volunteer_id"]
        else:
            if not all(blank(c) for c in ("cms_id", "name", "dept", "semester")):
                raise ValueError("New volunteers need a CMS ID, name, department and semester.")
            volunteer_id = query("""
                INSERT INTO Volunteer (cms_id, name, dept, semester, phone, email)
                OUTPUT INSERTED.volunteer_id
                VALUES (?, ?, ?, ?, ?, ?)""",
                [blank(c) for c in ("cms_id", "name", "dept", "semester", "phone", "email")])[0]["volunteer_id"]
    elif role == "NGO":
        found = query("""
            SELECT n.ngo_id, u.user_id
            FROM PartnerNGO n
            LEFT JOIN AppUser u ON u.ngo_id = n.ngo_id
            WHERE n.ngo_name = ?""", (blank("ngo_name"),))
        if found and found[0]["user_id"]:
            raise ValueError("This NGO already has an account. Sign in instead.")
        if found:
            ngo_id = found[0]["ngo_id"]
        else:
            if not blank("ngo_name"):
                raise ValueError("Enter the NGO's name.")
            ngo_id = query("""
                INSERT INTO PartnerNGO (ngo_name, focus_area, focal_person, contact_phone, city)
                OUTPUT INSERTED.ngo_id
                VALUES (?, ?, ?, ?, ?)""",
                [blank(c) for c in ("ngo_name", "focus_area", "focal_person", "contact_phone", "city")])[0]["ngo_id"]

    # Runs outside query() so the password hash never shows in the Show SQL panel.
    return g.db.execute("""
        INSERT INTO AppUser (username, password_hash, role, volunteer_id, ngo_id)
        OUTPUT INSERTED.user_id
        VALUES (?, ?, ?, ?, ?)""", username, generate_password_hash(password), role, volunteer_id, ngo_id).fetchval()


@app.get("/contributions")
def contributions():
    return render_template("contributions.html")


@app.route("/demo", methods=["GET", "POST"])
def demo():
    chosen = request.form.get("case", type=int)
    if request.method == "POST" and not (chosen is None or 0 <= chosen < len(CASES)):
        abort(404)
    results = {}
    if request.method == "POST":
        for i in range(len(CASES)) if chosen is None else [chosen]:
            results[i] = run_case(CASES[i])
    return render_template("demo.html", cases=CASES, results=results)


def run_case(case):
    _, _, preparation, sql, expected = case
    rows, error = [], None
    try:
        rows = query("SET NOCOUNT ON;\n" + preparation + sql)
    except pyodbc.Error as e:
        if "db" not in g:
            raise
        error = error_text(e)
    g.db.rollback()
    # The message must match, so a broken preparation step cannot pass as a block.
    passed = error is None if expected is None else expected in (error or "")
    return {"rows": rows, "error": error, "passed": passed}


@app.route("/volunteer/<int:volunteer_id>/delete", methods=["GET", "POST"])
def delete_volunteer(volunteer_id):
    found = query("SELECT volunteer_id, name FROM Volunteer WHERE volunteer_id = ?", (volunteer_id,))
    if not found:
        abort(404)
    if request.method == "POST":
        query("DELETE FROM WeeklyTask WHERE assigned_volunteer=?", (volunteer_id,))
        query("DELETE FROM Volunteer WHERE volunteer_id = ?", (volunteer_id,))
        saved("Volunteer deleted, together with their assignments, executive roles and linked account.")
        return redirect(url_for("volunteers"))
    return render_template("delete_volunteer.html", volunteer=found[0])


@app.context_processor
def weekly_board():
    if request.endpoint != "dashboard" or not session.get("user"):
        return {}
    me = session["user"]
    try:
        start = date.fromisoformat(request.args.get("week", ""))
    except ValueError:
        start = date.today()
    start -= timedelta(days=start.weekday())
    end = start + timedelta(days=7)
    tasks = query("""
        SELECT t.*, COALESCE(v.name,n.ngo_name,u.username) AS username,
               CASE WHEN v.volunteer_id IS NOT NULL THEN 'Volunteer' WHEN n.ngo_id IS NOT NULL THEN 'NGO' ELSE u.role END AS role
        FROM WeeklyTask t LEFT JOIN Volunteer v ON v.volunteer_id=t.assigned_volunteer
        LEFT JOIN PartnerNGO n ON n.ngo_id=t.assigned_ngo
        JOIN AppUser u ON u.user_id = t.user_id
        WHERE t.due_date >= ? AND t.due_date < ?
        """ + ("" if me["role"] == "Admin" else " AND (t.user_id = ? OR t.assigned_volunteer = ? OR t.assigned_ngo = ?)") +
        " ORDER BY t.due_date, t.done, t.task_id",
        (start, end) if me["role"] == "Admin" else (start, end, me["user_id"], me["volunteer_id"], me["ngo_id"]))
    return dict(board_days=[start + timedelta(days=i) for i in range(7)],
                board_tasks=tasks, board_start=start, board_previous=start-timedelta(days=7),
                board_next=end, board_today=date.today(),
                board_people=query("SELECT CONVERT(varchar(30),user_id) user_id, username, role FROM AppUser WHERE role='Admin' UNION ALL SELECT CONCAT('v',volunteer_id),name,'Volunteer' FROM Volunteer UNION ALL SELECT CONCAT('n',ngo_id),ngo_name,'NGO' FROM PartnerNGO ORDER BY role,username")
                if me["role"] == "Admin" else [])


@app.post("/board/add")
def board_add():
    me = session["user"]
    title = request.form.get("title", "").strip()
    kind = request.form.get("kind")
    color = request.form.get("color")
    try:
        due = date.fromisoformat(request.form.get("due_date", ""))
        target = request.form.get("user_id", str(me["user_id"]))
        prefix = target[:1]
        assigned_v = int(target[1:]) if prefix == "v" else None
        assigned_n = int(target[1:]) if prefix == "n" else None
        owner = me["user_id"] if prefix in ("v", "n") else int(target)
    except ValueError:
        abort(400)
    if not title or len(title) > 160 or kind not in ("Task", "Drive", "Shift") or color not in ("lemon", "rose", "mint", "lavender"):
        abort(400)
    if not query("SELECT user_id FROM AppUser WHERE user_id = ?", (owner,)):
        abort(400)
    if assigned_v is not None and not query("SELECT volunteer_id FROM Volunteer WHERE volunteer_id=?", (assigned_v,)):
        abort(400)
    if assigned_n is not None and not query("SELECT ngo_id FROM PartnerNGO WHERE ngo_id=?", (assigned_n,)):
        abort(400)
    query("INSERT INTO WeeklyTask (user_id,title,due_date,kind,color,assigned_volunteer,assigned_ngo) VALUES (?,?,?,?,?,?,?)",
          (owner, title, due, kind, color, assigned_v, assigned_n))
    saved("Note pinned to the weekly board.")
    return redirect(url_for("dashboard", week=due.isoformat()) + "#weekly-board")


@app.post("/board/<int:task_id>/toggle")
def board_toggle(task_id):
    me = session["user"]
    notes = query("SELECT user_id, due_date, assigned_volunteer, assigned_ngo FROM WeeklyTask WHERE task_id = ?", (task_id,))
    if not notes:
        abort(404)
    note = notes[0]
    if (me["role"] != "Admin" and note["user_id"] != me["user_id"]
            and not (me["volunteer_id"] and me["volunteer_id"] == note["assigned_volunteer"])
            and not (me["ngo_id"] and me["ngo_id"] == note["assigned_ngo"])):
        abort(403)
    query("UPDATE WeeklyTask SET done = 1 - CONVERT(int, done) WHERE task_id = ?", (task_id,))
    saved("Weekly note updated.")
    return redirect(url_for("dashboard", week=notes[0]["due_date"].isoformat()) + "#weekly-board")


from community import register as register_community

register_community(app, query, saved, FORMS)

if __name__ == "__main__":
    if "--open" in sys.argv:
        threading.Timer(1.5, webbrowser.open, ["http://127.0.0.1:5000"]).start()
    app.run(host="127.0.0.1", port=5000)
