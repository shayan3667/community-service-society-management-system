"""Community Service Society Management System. Run: python app.py"""
import os
import re
import sys
import threading
import webbrowser
from datetime import date
from inspect import cleandoc
from urllib.parse import urlsplit

import pyodbc
from flask import Flask, abort, flash, g, redirect, render_template, request, url_for

import db
from db import error_text
from demo_cases import CASES

app = Flask(__name__)
app.secret_key = os.urandom(32)  # only signs the short-lived notices after a save
app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]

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
    return render_template(
        "dashboard.html",
        totals=query("""
            SELECT (SELECT COUNT(*) FROM Volunteer) AS volunteers,
                   (SELECT COUNT(*) FROM DriveCampaign WHERE status = 'Active') AS active,
                   (SELECT COALESCE(SUM(verified_hours), 0) FROM vw_volunteer_hours) AS hours,
                   (SELECT COALESCE(SUM(cash_donated - cash_distributed), 0)
                    FROM vw_campaign_cash_balance) AS cash_left""")[0],
        balances=query("""
            SELECT c.campaign_id, c.title, c.cash_donated, c.cash_distributed,
                   c.cash_donated - c.cash_distributed AS cash_left,
                   i.items_donated, i.items_distributed,
                   i.items_donated - i.items_distributed AS items_left
            FROM vw_campaign_cash_balance c
            JOIN vw_campaign_inkind_balance i ON i.campaign_id = c.campaign_id
            ORDER BY c.campaign_id"""),
        pending=shift_rows("WHERE a.verified = 0 AND a.hours_logged > 0"))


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


if __name__ == "__main__":
    if "--open" in sys.argv:
        threading.Timer(1.5, webbrowser.open, ["http://127.0.0.1:5000"]).start()
    app.run(host="127.0.0.1", port=5000)
