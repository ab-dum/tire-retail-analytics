"""
load_to_azure.py: Load step (L of ELT) for the tire-retail-analytics project.

Reads anonymized CSVs and bulk-inserts them into raw tables in Azure SQL Database.
Connection secrets are read from a local .env file (NEVER committed to git).

Which CSV goes to which table (and how each column is typed) is defined in the
TABLES config below, so adding a new source means adding a config entry, not code.

Prerequisites:
    1) Microsoft ODBC Driver 18 for SQL Server  (system install)
    2) pip install pyodbc
    3) a .env file next to this script (copy .env.example and fill in the password)
    4) the target tables already exist in Azure SQL (CREATE TABLE ...)

Usage:
    python load_to_azure.py                  # load all tables
    python load_to_azure.py purchases_raw    # load only one table
"""

import os
import sys
import csv
import pyodbc

HERE = os.path.dirname(__file__)
SAMPLE_DIR = os.path.join(HERE, "..", "data", "sample")

# One entry per raw table. Columns listed in numeric/integer/date are converted;
# an empty string in those columns becomes NULL. Everything else stays text.
TABLES = {
    "stock_raw": {
        "csv": "stock_raw.csv",
        "numeric": {"ek", "stock_value", "our_price_at", "unit_margin", "market_avg_price"},
        "integer": {"quantity", "market_total_offers"},
        "date":    {"last_sync", "market_scraped_at"},
    },
    "purchases_raw": {
        "csv": "purchases_raw.csv",
        "numeric": {"ek", "kb_price", "purchase_cost"},
        "integer": {"purchase_line_id", "quantity"},
        "date":    {"purchase_date"},
    },
}


def load_env(path):
    """Tiny .env reader (KEY=VALUE per line) so we don't commit secrets in code."""
    env = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def clean(col, value, spec):
    """Turn CSV text into a proper Python value (empty -> None for number/date)."""
    typed = spec["numeric"] | spec["integer"] | spec["date"]
    if value == "" and col in typed:
        return None
    if col in spec["numeric"]:
        return float(value)
    if col in spec["integer"]:
        return int(float(value))
    return value


def load_table(conn, table, spec):
    """Full reload of one table: delete all rows, then bulk insert the CSV."""
    with open(os.path.join(SAMPLE_DIR, spec["csv"]), encoding="utf-8") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames
        rows = [[clean(c, r[c], spec) for c in cols] for r in reader]

    placeholders = ", ".join("?" for _ in cols)
    collist = ", ".join(cols)
    insert_sql = f"INSERT INTO {table} ({collist}) VALUES ({placeholders})"

    cur = conn.cursor()
    cur.fast_executemany = True           # bulk insert (fast)
    cur.execute(f"DELETE FROM {table};")   # idempotent: clear before reload
    cur.executemany(insert_sql, rows)
    conn.commit()
    total = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchval()
    print(f"[OK] Loaded {len(rows)} rows. Table {table} now has {total} rows.")


def main():
    # Optional CLI argument picks one table; default is all of them.
    selected = sys.argv[1:] or list(TABLES)
    unknown = [t for t in selected if t not in TABLES]
    if unknown:
        sys.exit(f"Unknown table(s): {unknown}. Known: {list(TABLES)}")

    env = load_env(os.path.join(HERE, ".env"))
    conn_str = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER=tcp:{env['AZ_SERVER']},1433;"
        f"DATABASE={env['AZ_DATABASE']};"
        f"UID={env['AZ_USER']};PWD={env['AZ_PASSWORD']};"
        "Encrypt=yes;TrustServerCertificate=no;"
    )

    print(f"Connecting to {env['AZ_SERVER']} ... (serverless DB may take ~1 min to wake)")
    # timeout = login timeout in seconds; a paused serverless DB needs time to resume.
    with pyodbc.connect(conn_str, timeout=120) as conn:
        for table in selected:
            load_table(conn, table, TABLES[table])


if __name__ == "__main__":
    main()
