# Vancity Hackathon Dataset

A public, synthetic, Vancity-flavored multi-domain dataset for hackathons,
training, and demos. 15 tables across 4 business domains — CRM/Lending,
Corporate Ops/Finance/HR, Insurance, and Values-Based Banking / ESG.

- **500 rows** per table (~7,500 rows total) — small enough to query
  instantly, large enough that aggregations are meaningful.
- **Strict PK/FK integrity** — children always reference real parent IDs.
- **All dates** within the rolling 12-month window ending **2026-05-26**.
- **Six planted anomalies** waiting for participants to discover via SQL /
  Genie / their tool of choice. See [Anomaly hints](#anomaly-hints) below.
- **Zero real PII.** Names are Faker-generated; all account/member IDs are
  surrogate integers.
- **MIT licensed.**

---

## 👋 Hackathon participants — start here

Welcome! Here's a 3-step path to get up and running:

**1. Pick how you want to consume the data.** You have four options:

| If you want to... | Go to | Time |
|---|---|---|
| Just download CSVs and play | [`data/csv/`](data/csv/) — click any file, **Download raw**, drop into Excel / pandas / DuckDB | 30 sec |
| Load all 15 tables into your own Databricks workspace in one click | [`notebooks/00_quickstart.py`](notebooks/00_quickstart.py) — import into your workspace, set the `target_catalog` widget, **Run All** | ~2 min |
| Run pure SQL in any warehouse | [`sql/setup.sql`](sql/setup.sql) — find/replace `${X}` with your `catalog.schema`, run | ~5 min |
| Regenerate everything from scratch | [`generators/`](generators/) — `pip install -r requirements.txt && python -m generators.generate_all` | ~10 sec |

**2. Skim the [4 domains](#the-4-domains) below** so you know what's where.

**3. Hunt for the six anomalies.** The dataset has six planted "stories"
that you can uncover with SQL, Genie, or any BI tool. The hints in
[Anomaly hints](#anomaly-hints) point you at the right shape of question
without spoiling the answer. Treat them as warm-ups — then go build
something interesting with the data.

> **Already have Databricks Genie?** Point a Genie space at the 15 tables
> and try: *"What is happening at the Mount Pleasant branch in 2025?"*
> or *"Did any insurance claim category spike in Q4 2025?"*

---

## Just grab the data (the Kaggle-style path)

You do **not** need to clone the repo or run any Python. The data is
pre-generated and committed to this repo as CSV (and Parquet).

| File | Rows | Domain |
|---|---|---|
| [`data/csv/member_profiles.csv`](data/csv/member_profiles.csv) | 500 | CRM |
| [`data/csv/personal_commercial_loans.csv`](data/csv/personal_commercial_loans.csv) | 500 | CRM |
| [`data/csv/credit_adjudication_logs.csv`](data/csv/credit_adjudication_logs.csv) | 500 | CRM |
| [`data/csv/collections_delinquency.csv`](data/csv/collections_delinquency.csv) | 500 | CRM |
| [`data/csv/mortgage_servicing.csv`](data/csv/mortgage_servicing.csv) | 500 | CRM |
| [`data/csv/general_ledger.csv`](data/csv/general_ledger.csv) | 500 | Corp Ops / Finance |
| [`data/csv/accounts_payable_receivable.csv`](data/csv/accounts_payable_receivable.csv) | 500 | Corp Ops / Finance |
| [`data/csv/performance_management.csv`](data/csv/performance_management.csv) | 500 | HR |
| [`data/csv/employee_engagement_surveys.csv`](data/csv/employee_engagement_surveys.csv) | 500 | HR |
| [`data/csv/policy_administration.csv`](data/csv/policy_administration.csv) | 500 | Insurance |
| [`data/csv/premium_billing_renewals.csv`](data/csv/premium_billing_renewals.csv) | 500 | Insurance |
| [`data/csv/insurance_claims.csv`](data/csv/insurance_claims.csv) | 500 | Insurance |
| [`data/csv/financed_emissions_ledger.csv`](data/csv/financed_emissions_ledger.csv) | 500 | ESG |
| [`data/csv/planet_wise_lending_retrofits.csv`](data/csv/planet_wise_lending_retrofits.csv) | 500 | ESG |
| [`data/csv/community_impact_reconciliation.csv`](data/csv/community_impact_reconciliation.csv) | 500 | ESG |

Same 15 files in Parquet under `data/parquet/` — preserves Databricks types
(DECIMAL, DATE, TIMESTAMP) more faithfully than CSV.

Click into the file → **Download raw** → query in any tool that reads CSV
or Parquet (DuckDB, pandas, Polars, Excel, Databricks, Snowflake, BigQuery,
Postgres, ...).

---

## The 4 domains

### Domain 1 — CRM / Member 360 & Lending (5 tables)

Member registry, loans, credit adjudication, collections, and mortgage
servicing. Includes Vancity values-based products (Affordable Housing
Mortgage, Planet-Wise Transportation Loan, Fair & Fast Loan, Indigenous
Business Loan, Co-op Capital Loan, *enviro* Visa).

### Domain 2 — Corporate Ops / Finance / HR (4 tables)

Balanced general ledger, AP/AR with aging buckets, anonymized employee
engagement surveys, and quarterly performance management reviews.

### Domain 3 — Insurance Underwriting & Claims (3 tables)

Multi-line policies (Auto, Home, Tenant, Travel, Life, Critical Illness),
premium billing with renewals, and claims with `incident_date <=
claim_lodged_date <= payout_date`.

### Domain 4 — Values-Based Banking & ESG (3 tables)

PCAF-aligned financed emissions, Planet-Wise retrofit / clean-transport
financing, and Community Impact Deposit / Shared Success program
allocations.

---

## Loading into Databricks

### Option A — One-click quickstart notebook

Import [`notebooks/00_quickstart.py`](notebooks/00_quickstart.py) into your
workspace. Set the `target_catalog` and `target_schema` widgets, then Run
All. It downloads the CSVs and creates 15 Delta tables in ~1-2 minutes.

### Option B — SQL only

1. Upload `data/csv/*.csv` (or `data/parquet/*.parquet`) to a Unity Catalog
   volume.
2. Open [`sql/setup.sql`](sql/setup.sql).
3. Find-and-replace `${X}` with your `catalog.schema`.
4. Find-and-replace `${X_VOLUME}` with your `catalog.schema.volume` path.
5. Run the file.

### Option C — From Python / DuckDB / pandas

```python
import pandas as pd
m = pd.read_csv("data/csv/member_profiles.csv", parse_dates=["date_of_birth","member_since","churn_date"])
```

```sql
-- DuckDB
INSTALL httpfs; LOAD httpfs;
CREATE TABLE member_profiles AS
SELECT * FROM read_csv_auto('https://raw.githubusercontent.com/liachum/vancity-hackathon-dataset/main/data/csv/member_profiles.csv');
```

---

## Anomaly hints

The dataset contains **six planted anomalies**. They are designed to be
discoverable through aggregation and time-series exploration without prior
knowledge. We won't spoil them — but here are six leading questions to get
you started:

1. *Are any branches losing members faster than the others? Look at where
   churn happens — and when.*
2. *Pick a week-over-week count of journal entries. Does any week look
   broken?*
3. *Among insurance claims, are seniors filing the same kinds of claims
   they used to? Look at Q4 2025.*
4. *Which marketing campaigns actually converted? One did **far** better
   than the rest.*
5. *Plot total Member Deposits credited per month. Why does the shape
   change in late 2025?*
6. *Loan origination over the last 12 months has a clear peak. What
   macro event could explain it?*

---

## Regenerating from source

The data is deterministic (seed = 2026). To regenerate:

```bash
git clone https://github.com/liachum/vancity-hackathon-dataset.git
cd vancity-hackathon-dataset
pip install -r requirements.txt
python -m generators.generate_all
python -m generators.render_sql
```

This rewrites `data/csv/*.csv`, `data/parquet/*.parquet`, and `sql/setup.sql`.

---

## What's NOT in this repo

- No real PII. All names are Faker `en_CA`; all IDs are integers.
- No real Vancity transaction or member data.
- No internal stakeholder names, project codes, or proprietary intel.

Everything Vancity-specific (segments, branches, products, mission
narrative) is derivable from [vancity.com](https://www.vancity.com/) and
the publicly-filed 2024 annual report.

---

## License

MIT — see [LICENSE](LICENSE).

This is an unofficial, community dataset. It is not affiliated with,
endorsed by, or representative of Vancouver City Savings Credit Union.
