# Community Service Society Management System

A database project for the Community Service Society at NUST MCS. It tracks volunteers and their
verified service hours, partner NGOs, campaigns, donations and the aid that is given out.

Microsoft SQL Server holds the data and enforces the rules. A small Flask website sits on top to show it working.

## Run it on any Windows PC

**1. Install these once** (skip what you already have):

```powershell
winget install --id Python.Python.3.12 --exact
winget install --id Microsoft.SQLServer.2022.Express --exact
winget install --id Microsoft.msodbcsql.18 --exact
```

SQL Server 2016 SP1 or newer works, in any edition. To browse the database, also install
[SQL Server Management Studio](https://learn.microsoft.com/ssms/install/install) (SSMS).

**2. Get the code** (this repository is private, so sign in with an account that has access):

```powershell
git clone https://github.com/shayan3667/community-service-society-management-system.git
```

**3. Double-click `start.bat`.** The first run installs the Python packages and creates the database
with sample data. Then it opens http://127.0.0.1:5000.

<details>
<summary>Run it by hand instead</summary>

```powershell
python -m pip install -r requirements.txt
python setup_db.py
python app.py
```

</details>

## Useful commands

| Task | Command |
|---|---|
| **Erase everything** and load the sample data again | `python setup_db.py --reset` |
| Run the tests (in a separate temporary database) | `python -m unittest` |

If you used `start.bat`, its packages are in `.venv`, so write `.venv\Scripts\python` instead of `python`.

## Database design

![Crow's foot ERD with eight tables](docs/erd.png)

The diagram is also in [`docs/erd.svg`](docs/erd.svg), which stays sharp at any size.

### Chen notation ERD

The same core eight-table model is shown below with rectangles for entities, ovals for attributes, and diamonds for relationships. Primary keys are underlined. Relationship labels use (minimum, maximum) participation. Foreign keys are expressed as relationships.

![Chen ERD with entity boxes and attribute ovals](docs/erd-chen.png)

[Open the scalable Chen diagram](docs/erd-chen.svg). Both diagrams cover the original core database. Account, planner, feedback and media tables are later extensions.


| Part | File in `db files/` | What it does |
|---|---|---|
| 8 tables in 3NF | `01_schema-c.sql` | Primary and foreign keys, UNIQUE and CHECK rules |
| 2 triggers | `01_schema-c.sql` | A campaign can never give out more than it collected, even when old records are edited or deleted |
| 4 views | `03_views_queries.sql` | Verified hours and certificates, cash balance, in-kind balance, NGO summary |
| 3 stored procedures | `04_procedures_c.sql` | Log hours, verify a shift, campaign balance |
| Sign-in accounts | `05_accounts.sql` | Admin, Volunteer and NGO accounts. Also added to older databases by `setup_db.py` |
| Sample data | `02_sample_data.sql` | Volunteers, NGOs, campaigns, donations and distributions |
| Test scripts | `testcases.sql`, `tests_for_stored_procedures.sql` | For SSMS. Statements marked as failing are meant to show an error |

To build the database in SSMS without the app, run files `01` to `04` in order. **File `01` deletes any existing
`css_management` database first.** `db files/original/` keeps the first version of the scripts, written for MySQL.

## Showing it

1. **DB Demo** runs 14 checks on the live database, shows SQL Server's own replies, and rolls each one back.
2. **A trigger in normal use:** add a cash distribution of Rs 15,001 to Winter Ration Drive 2026, which has Rs 15,000 left.
3. **A stored procedure and a view:** verify Taha Ahmed's waiting shift on the Dashboard. Their hours go from 5.5 to 11.5
   and their certificate status on the Volunteers page becomes Eligible.
4. **Show SQL** at the bottom of a page lists the queries it ran.

These numbers are for fresh sample data.

## If something goes wrong

| Problem | Fix |
|---|---|
| Could not connect to SQL Server | Open **Services** in Windows and start **SQL Server (SQLEXPRESS)** |
| CREATE DATABASE permission denied | Use the Windows account that installed SQL Server |
| It uses the wrong SQL Server instance | Run `setx CSS_SQL_SERVER "localhost\YOUR_INSTANCE"`, then open a new window |
| Port 5000 is in use | Close the other copy of the app |

## Good to know

- **Accounts:** open **Sign up** on the first run. The very first account can be the **Admin**; after that people sign up
  as a **Volunteer** (a CMS ID already on the list links that volunteer) or an **NGO** (an existing partner's exact name links it).
  Admins see everything. Volunteers see their own shifts, hours and certificate and can log hours. NGOs see their campaigns,
  balances, donations and aid, read-only. Everyone signs in again after the app restarts.
- The website only accepts connections from the same PC, and uses your Windows account for SQL Server.
- The 10 verified hours needed for a certificate is an assumption. To change it, edit the view in `03_views_queries.sql`
  and the note in `templates/volunteers.html`.
- In-kind items are counted together per campaign, so 10 books and 10 food packs show as 20 items.

## Project files

| File | Purpose |
|---|---|
| `app.py` | The website and its queries |
| `db.py` | Finds SQL Server and connects to it |
| `setup_db.py` | Creates or resets the database |
| `demo_cases.py` | The checks on the DB Demo page |
| `test_app.py` | Automated tests |
| `project proposal/` | The original proposal |

Made by Muhammad Shayan Sarfraz, Taha Ahmed, Laiba Batool and Noor Fatima for the Database Systems course.
