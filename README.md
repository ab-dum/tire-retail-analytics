# Tire Retail Analytics Platform

End-to-end analytics pipeline on real (anonymized) inventory data from a tire wholesale business: **Python ingest → Azure SQL → dbt star schema → Power BI**.

> **Status: work in progress.** Phase 1 (stock model + dashboard) is done. Purchases fact, incremental models, SCD2, orchestration and CI/CD are next (see [Roadmap](#roadmap)).

![dbt lineage](docs/img/13-dbt-lineage.png)

## Why this project

The data comes from TopMBot, a production ERP/inventory system I built and run for a tire wholesaler. I exported a sanitized snapshot (no customer, employee or employer names; personal keys pseudonymized with SHA-1) and rebuilt the analytics side the way a data team would: layered models, tests, documentation and a BI layer on top.

## Architecture

```
TopMBot (SQLite)
   │  extract/export_inventory.py    read-only export, anonymization
   ▼
CSV (data/sample/)
   │  load/load_to_azure.py          pyodbc bulk insert, idempotent full reload
   ▼
Azure SQL Database (serverless)
   │  dbt
   │    stock_raw ─► stg_stock ─► dim_product
   │                          └─► fct_stock
   ▼
Power BI (Import mode)
```

| Layer | Tool | What happens |
|---|---|---|
| Extract | Python | Read-only export from the source DB, sensitive fields pseudonymized |
| Load | Python, pyodbc, ODBC Driver 18 | Config-driven loader, delete + bulk insert so re-runs never duplicate data |
| Staging | dbt (views) | Types cast, columns renamed to English, German labels translated, spelling variants merged |
| Marts | dbt (tables) | Star schema: `dim_product` (what the product is) + `fct_stock` (what we measure) |
| Tests | dbt | `unique`, `not_null`, `accepted_values`, `relationships`: 13/13 passing |
| BI | Power BI | Many-to-one, single-direction relationship; DAX measures for stock value, profit, margin |

## Key design decisions

- **Azure SQL instead of a local database.** The dataset (~4.8k products) would run fine on DuckDB, and the dbt models would barely change. I chose Azure deliberately to practice a real cloud setup: firewall rules, secrets handling, serverless cost behaviour (auto-pause) and a Power BI connection the way a company would have it.
- **Staging layer between raw and marts.** Cleaning happens once, in one place, and is covered by tests. The raw table stays untouched, so every model can be rebuilt and every number traced back.
- **Fact on the many side, single-direction filters.** Power BI auto-detected a 1:1 relationship because the current snapshot has one row per product. I set it to many-to-one with single-direction filtering, which stays correct once historical snapshots and purchase facts are added.
- **Secrets outside the repo.** Connection details live in `load/.env` (git-ignored, template in `load/.env.example`) and in `~/.dbt/profiles.yml` outside the project folder.

## Data quality issues found and fixed

| Issue in raw data | Fix in `stg_stock` |
|---|---|
| Season labels in German (`Sommer`, `Ganzjahresreifen`) and a junk value `L` | Mapped to `Summer` / `Winter` / `All-Season`, unknown values to NULL |
| `Offroad` (714 rows) and `Off-Road` (186 rows) as separate categories | Merged into `SUV/4x4` |
| Numbers stored as text | Cast with `try_cast` |

## Dashboard

![Power BI overview](docs/img/16-powerbi-overview.png)

Reconciliation: the dashboard total (€1,371,739) matches the source system export exactly.

**Insights from the current snapshot**
- One brand (KUMHO) holds about 40% of total stock value: a concentration risk worth watching.
- `Truck` and `Other` categories run at roughly 5% margin versus 11.9% overall.

## How to run

```bash
# 1. Load raw data (needs load/.env, see load/.env.example)
python load/load_to_azure.py

# 2. Build and test all dbt models (needs ~/.dbt/profiles.yml with profile "tire_analytics")
cd dbt
dbt build

# 3. Docs and lineage graph
dbt docs generate
dbt docs serve
```

## Lessons learned

- A serverless Azure SQL database pauses when idle; the first connection fails with error 40613 while it resumes. Fix: longer login timeout (120 s) and a retry.
- Power BI's auto-detected relationship settings are a starting point, not a decision.
- Anonymization has to be checked column by column, not just for the obvious fields. Before publishing I scanned every column for real names: staff were already pseudonymized, but the marketplace reference column still contained real company names. I pseudonymized it at the extract step, so a future export cannot leak it again.

## Roadmap

- [x] Azure SQL + idempotent loader
- [x] dbt staging + star schema + tests + docs
- [x] Power BI inventory dashboard
- [ ] `fct_purchases` + `dim_date` (purchase history)
- [ ] Incremental models and SCD Type 2 on `dim_product`
- [ ] Source freshness checks and data contracts
- [ ] Airflow orchestration (retries, scheduling, alerting)
- [ ] CI/CD: GitHub Actions running `dbt build` on every pull request
- [ ] Terraform for the Azure resources
- [ ] PySpark/Databricks module on a larger product catalog
- [ ] GenAI module: ask questions about the data in natural language

## Screenshots

All build steps are documented in [`docs/img/`](docs/img/).
