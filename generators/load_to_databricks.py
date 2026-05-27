"""Load all 15 tables into a Databricks workspace target schema via the SQL API.

This is the admin loader used to populate the reference workspace copy of the
dataset. Most hackathon participants will use `notebooks/00_quickstart.py`
instead — this script is for the dataset maintainer.

Steps:
  1. Upload data/csv/ to a Unity Catalog volume first (out of band).
  2. CREATE OR REPLACE TABLE for each spec (DDL with all COMMENTs).
  3. COPY INTO from the volume with explicit CAST per column type.
  4. Add PK / FK informational constraints.
  5. Apply GRANTs to the target group.

Run:
  python -m generators.load_to_databricks \\
    --catalog <your_catalog> \\
    --schema <your_schema> \\
    --volume <catalog.schema.volume_name>   # where CSVs are uploaded \\
    --warehouse <your_sql_warehouse_id> \\
    --profile <your_databricks_cli_profile>
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time

from generators import (
    domain1_crm_lending,
    domain2_corp_finance_hr,
    domain3_insurance,
    domain4_esg_values,
)


def run_sql(profile: str, warehouse: str, statement: str, wait_timeout: str = "50s") -> dict:
    payload = json.dumps({
        "warehouse_id": warehouse,
        "statement": statement,
        "wait_timeout": wait_timeout,
        "on_wait_timeout": "CONTINUE",
    })
    p = subprocess.run(
        ["databricks", "--profile", profile, "api", "post", "/api/2.0/sql/statements", "--json", payload],
        capture_output=True, text=True, check=True,
    )
    res = json.loads(p.stdout)
    sid = res["statement_id"]
    state = res["status"]["state"]
    # Poll if not terminal
    while state in ("PENDING", "RUNNING"):
        time.sleep(2)
        p = subprocess.run(
            ["databricks", "--profile", profile, "api", "get", f"/api/2.0/sql/statements/{sid}"],
            capture_output=True, text=True, check=True,
        )
        res = json.loads(p.stdout)
        state = res["status"]["state"]
    if state != "SUCCEEDED":
        raise RuntimeError(f"SQL failed: state={state}, {json.dumps(res.get('status', {}), indent=2)}\nSQL was:\n{statement[:500]}")
    return res


def all_specs():
    return (
        domain1_crm_lending.SPECS
        + domain2_corp_finance_hr.SPECS
        + domain3_insurance.SPECS
        + domain4_esg_values.SPECS
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", required=True)
    ap.add_argument("--schema", required=True)
    ap.add_argument("--volume", required=True, help="catalog.schema.volume_name of the uploaded parquet folder")
    ap.add_argument("--warehouse", required=True)
    ap.add_argument("--profile", required=True)
    ap.add_argument("--source-format", choices=["parquet", "csv"], default="parquet")
    args = ap.parse_args()

    target_schema = f"{args.catalog}.{args.schema}"
    volume_path_prefix = "/Volumes/" + args.volume.replace(".", "/")

    specs = all_specs()
    print(f"=== 1. CREATE OR REPLACE {len(specs)} tables in {target_schema} ===")
    for spec in specs:
        ddl = spec.create_ddl(target_schema)
        run_sql(args.profile, args.warehouse, ddl)
        print(f"  [OK] {spec.name}")

    print(f"\n=== 2. COPY INTO with explicit CAST from CSV ===")
    for spec in specs:
        path = f"{volume_path_prefix}/csv/{spec.name}.csv"
        # Build SELECT with CAST(col AS declared_type) so DECIMAL precision sticks
        select_list = ",\n  ".join(
            f"CAST({c.name} AS {c.sql_type}) AS {c.name}" for c in spec.columns
        )
        copy = (
            f"COPY INTO {target_schema}.{spec.name} FROM (\n"
            f"  SELECT\n  {select_list}\n  FROM '{path}'\n"
            f") FILEFORMAT = CSV\n"
            f"FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false', 'nullValue' = '')\n"
            f"COPY_OPTIONS ('mergeSchema' = 'false', 'force' = 'true')"
        )
        run_sql(args.profile, args.warehouse, copy)
        print(f"  [OK] {spec.name}")

    print("\n=== 3. Row-count validation ===")
    for spec in specs:
        res = run_sql(args.profile, args.warehouse, f"SELECT COUNT(*) AS n FROM {target_schema}.{spec.name}")
        n = res.get("result", {}).get("data_array", [["?"]])[0][0]
        print(f"  {spec.name:35s} {n}")

    print("\n=== 4. PK + FK constraint declarations ===")
    for spec in specs:
        pk = spec.pk_alter(target_schema)
        if pk:
            # PKs require columns to be NOT NULL — emit ALTER TABLE first
            for col in spec.primary_key:
                run_sql(args.profile, args.warehouse,
                        f"ALTER TABLE {target_schema}.{spec.name} ALTER COLUMN {col} SET NOT NULL")
            run_sql(args.profile, args.warehouse, pk)
            print(f"  [PK]  {spec.name}({', '.join(spec.primary_key)})")
    for spec in specs:
        for fk in spec.fk_alters(target_schema):
            try:
                run_sql(args.profile, args.warehouse, fk)
                print(f"  [FK]  {spec.name}: {fk.split('FOREIGN KEY ')[1].split(' REFERENCES')[0]}")
            except RuntimeError as e:
                print(f"  [SKIP FK] {spec.name}: {e}")

    print("\n=== 5. Grants ===")
    grants = [
        f"GRANT USE CATALOG ON CATALOG {args.catalog} TO `account users`",
        f"GRANT USE SCHEMA ON SCHEMA {target_schema} TO `account users`",
        f"GRANT SELECT ON SCHEMA {target_schema} TO `account users`",
        f"GRANT READ VOLUME ON VOLUME {args.volume} TO `account users`",
    ]
    for g in grants:
        try:
            run_sql(args.profile, args.warehouse, g)
            print(f"  [OK] {g}")
        except RuntimeError as e:
            print(f"  [WARN] {g} -> {e}")

    print("\nDone.")


if __name__ == "__main__":
    sys.exit(main())
