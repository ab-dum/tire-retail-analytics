"""
export_inventory.py: Extract step (E of ELT) for the tire-retail-analytics project.

Reads the production ERP SQLite database READ-ONLY and writes two anonymized CSVs:

  data/sample/stock_raw.csv      one row per stock item  (feeds fct_stock)
  data/sample/purchases_raw.csv  one row per intake line (feeds fct_purchases)

No employee/customer/company identifiers leave this script: staff names and seller
(company) names are replaced by a stable pseudonymous key, so the output is safe for
a public portfolio.

Sources : topm_stock (current inventory + EK + market position)
          delivery_items + deliveries (goods-intake / purchasing lines)

Usage   : python export_inventory.py
"""

import sqlite3
import json
import csv
import hashlib
import os

# --- paths -----------------------------------------------------------------
# The production DB stays where it is; we only READ from it.
DB_PATH   = r"C:\Users\TN_Nimda\Desktop\TopMBot\deliveries.db"
OUT_DIR   = os.path.join(os.path.dirname(__file__), "..", "data", "sample")
STOCK_OUT = os.path.join(OUT_DIR, "stock_raw.csv")
PURCH_OUT = os.path.join(OUT_DIR, "purchases_raw.csv")


def pseudonym(prefix: str, value) -> str:
    """Stable, non-reversible key for a real identifier (same input -> same key)."""
    value = "" if value is None else str(value)
    if not value:
        return ""
    h = hashlib.sha1(value.encode("utf-8")).hexdigest()[:8]
    return f"{prefix}_{h}"


def our_at_price(selling_prices_json):
    """Our Tyre24-AT price = index 1 of the 9-channel prices_list (JSON array)."""
    try:
        sp = json.loads(selling_prices_json) if selling_prices_json else None
        if sp and len(sp) > 1 and sp[1]:
            return round(float(sp[1]), 2)
    except Exception:
        pass
    return ""


def write_csv(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fields = list(rows[0].keys()) if rows else []
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    # Open the DB read-only so this script can NEVER modify production data.
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row

    # 1) STOCK snapshot -------------------------------------------------------
    stock_rows = []
    for r in conn.execute(
        "SELECT ean, brand, description, season, vehicle_class, width, aspect, diameter, "
        "quantity, ek_avg, ek_pricat, ek_topm, selling_prices, lagerort, "
        "market_avg_price, market_total_offers, market_reference, last_sync, market_scraped_at "
        "FROM topm_stock WHERE ean IS NOT NULL"
    ):
        ek = float(r["ek_avg"] or r["ek_pricat"] or r["ek_topm"] or 0)
        qty = int(r["quantity"] or 0)
        price = our_at_price(r["selling_prices"])
        margin = (round(price - ek, 2) if (price and ek) else "")
        stock_rows.append({
            "ean":            r["ean"],
            "brand":          (r["brand"] or "").upper(),
            "description":    r["description"] or "",
            "season":         r["season"] or "",
            "vehicle_class":  r["vehicle_class"] or "",
            "width":          r["width"] or "",
            "aspect":         r["aspect"] or "",
            "rim_diameter":   r["diameter"] or "",
            "quantity":       qty,
            "ek":             round(ek, 2) if ek else "",
            "stock_value":    round(qty * ek, 2) if ek else "",
            "our_price_at":   price,
            "unit_margin":    margin,
            "market_avg_price":    r["market_avg_price"] or "",
            "market_total_offers": r["market_total_offers"] or 0,
            # Name of the reference seller on the marketplace = a real company name,
            # so it is pseudonymized (same company -> same key, name not recoverable).
            "market_reference":    pseudonym("SELLER", r["market_reference"]),
            "lagerort":       r["lagerort"] or "",
            "last_sync":      (r["last_sync"] or "")[:10],
            "market_scraped_at": (r["market_scraped_at"] or "")[:10],
        })

    # 2) PURCHASES (goods intake) --------------------------------------------
    purch_rows = []
    for r in conn.execute(
        "SELECT di.id, di.delivery_id, d.created_at, d.lieferschein_nr, "
        "di.ean, di.brand, di.size, di.season, di.quantity, "
        "di.purchase_price, di.kb_price, di.location, di.entered_by "
        "FROM delivery_items di "
        "JOIN deliveries d ON d.id = di.delivery_id "
        "WHERE d.deleted_at IS NULL"
    ):
        qty = int(r["quantity"] or 0)
        ek = float(r["purchase_price"] or 0)
        # Derive the channel from the Lieferschein number ('ah…' = Tyre24/external
        # intake). The raw number is NOT written out (it can hint at a supplier).
        ls = (r["lieferschein_nr"] or "").strip().lower()
        source = "tyre24" if ls.startswith("ah") else "topm"
        purch_rows.append({
            "purchase_line_id": r["id"],
            "delivery_key":     pseudonym("DLV", r["delivery_id"]),   # anonymize internal doc id
            "purchase_date":    (r["created_at"] or "")[:10],
            "source":           source,
            "ean":              r["ean"] or "",
            "brand":            (r["brand"] or "").upper(),
            "size":             r["size"] or "",
            "season":           r["season"] or "",
            "quantity":         qty,
            "ek":               round(ek, 2) if ek else "",
            "kb_price":         r["kb_price"] or "",
            "purchase_cost":    round(qty * ek, 2) if ek else "",
            "location":         r["location"] or "",
            "staff_key":        pseudonym("STAFF", r["entered_by"]),   # anonymize employee
        })

    conn.close()

    write_csv(STOCK_OUT, stock_rows)
    write_csv(PURCH_OUT, purch_rows)

    # 3) Summaries so you can SEE what came out -------------------------------
    stock_val = sum(x["stock_value"] for x in stock_rows if isinstance(x["stock_value"], (int, float)))
    units = sum(x["quantity"] for x in stock_rows)
    brands = len({x["brand"] for x in stock_rows})
    pdates = sorted(x["purchase_date"] for x in purch_rows if x["purchase_date"])
    print(f"[OK] stock_raw.csv     : {len(stock_rows):>5} items  -> {os.path.abspath(STOCK_OUT)}")
    print(f"      brands           : {brands}")
    print(f"      units on stock   : {units:,}")
    print(f"      stock value      : {stock_val:,.2f} EUR")
    print(f"[OK] purchases_raw.csv : {len(purch_rows):>5} lines  -> {os.path.abspath(PURCH_OUT)}")
    print(f"      date range       : {pdates[0] if pdates else '-'} .. {pdates[-1] if pdates else '-'}")


if __name__ == "__main__":
    main()
