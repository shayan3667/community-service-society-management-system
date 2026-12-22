"""Creates the database with sample data.

python setup_db.py          create it, or do nothing if it already exists
python setup_db.py --reset  ERASE it and load the sample data again
"""
import re
import sys
from pathlib import Path

import pyodbc

import db

SCRIPTS = ["01_schema-c.sql", "02_sample_data.sql", "03_views_queries.sql", "04_procedures_c.sql",
           "05_accounts.sql", "06_weekly_tasks.sql", "07_community.sql"]


def run_script(cursor, name, database=db.DATABASE):
    """Runs a .sql file batch by batch. GO is an SSMS separator, not SQL."""
    sql = (Path(__file__).parent / "db files" / name).read_text(encoding="utf-8")
    for batch in re.split(r"(?im)^\s*GO\s*$", sql.replace("css_management", database)):
        if batch.strip():
            cursor.execute(batch)
            while cursor.nextset():  # errors in later statements only appear here
                pass


def build(database, server):
    conn = db.connect("master", server, autocommit=True)
    try:
        for script in SCRIPTS:
            run_script(conn.cursor(), script, database)
    finally:
        conn.close()


def find_server(database):
    """Returns (server, already has the database?)."""
    reachable, error = [], None
    for server in db.servers():
        try:
            conn = db.connect("master", server)
        except pyodbc.Error as e:
            error = e
            continue
        exists = conn.execute("SELECT DB_ID(?)", database).fetchval() is not None
        conn.close()
        if exists:
            return server, True
        reachable.append(server)
    if not reachable:
        raise SystemExit(f"Could not connect to SQL Server. Is its Windows service running?\n{db.error_text(error)}")
    return reachable[0], False


if __name__ == "__main__":
    server, exists = find_server(db.DATABASE)
    if exists and "--reset" not in sys.argv:
        conn = db.connect("master", server, autocommit=True)
        try:
            run_script(conn.cursor(), "05_accounts.sql")
            run_script(conn.cursor(), "06_weekly_tasks.sql")
            run_script(conn.cursor(), "07_community.sql")
        finally:
            conn.close()
        print(f"{db.DATABASE} already exists on {server}, so its data was not changed.")
        print("To erase it and load the sample data again: python setup_db.py --reset")
    else:
        build(db.DATABASE, server)
        print(f"{db.DATABASE} is ready on {server} with sample data.")
