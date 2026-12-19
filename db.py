"""Finds the local SQL Server and connects to it with Windows sign-in."""
import os
import re
import winreg

import pyodbc

DATABASE = "css_management"
pyodbc.pooling = False  # a pooled connection would break when setup_db.py recreates the database


def servers():
    """CSS_SQL_SERVER if set, otherwise every SQL Server instance installed on this PC."""
    if os.environ.get("CSS_SQL_SERVER"):
        return [os.environ["CSS_SQL_SERVER"]]
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                             r"SOFTWARE\Microsoft\Microsoft SQL Server\Instance Names\SQL",
                             access=winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
    except FileNotFoundError:
        raise SystemExit("SQL Server is not installed on this PC. See README.md.")
    names = sorted(winreg.EnumValue(key, i)[0] for i in range(winreg.QueryInfoKey(key)[1]))
    return ["localhost" if n == "MSSQLSERVER" else rf"localhost\{n}" for n in names]


def connect(database=None, server=None, autocommit=False):
    """Without a server, uses the first instance that has the database."""
    drivers = sorted(d for d in pyodbc.drivers() if re.fullmatch(r"ODBC Driver \d+ for SQL Server", d))
    if not drivers:
        raise SystemExit("ODBC Driver for SQL Server is not installed. See README.md.")
    error = None
    for name in [server] if server else servers():
        try:
            return pyodbc.connect(
                f"DRIVER={{{drivers[-1]}}};SERVER={name};DATABASE={database or DATABASE};"
                "Trusted_Connection=yes;TrustServerCertificate=yes", timeout=5, autocommit=autocommit)
        except pyodbc.Error as e:
            error = e
    raise error


def error_text(e):
    """Turns a driver error into 'SQL Server error 547: The INSERT statement conflicted...'"""
    found = re.search(r"\[SQL Server\](.*?) \((\d+)\)(?= \(SQL|;|$)", str(e.args[-1]), re.S)
    return f"SQL Server error {found[2]}: {found[1]}" if found else str(e.args[-1])
