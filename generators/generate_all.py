"""Orchestrator: generate all 15 tables, write CSV + Parquet, validate PK/FK.

Usage:
    python -m generators.generate_all [--out OUT_DIR]

Outputs:
    <OUT_DIR>/csv/<table_name>.csv
    <OUT_DIR>/parquet/<table_name>.parquet
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from generators import (
    domain1_crm_lending,
    domain2_corp_finance_hr,
    domain3_insurance,
    domain4_esg_values,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _coerce_dtypes(df: pd.DataFrame, spec) -> pd.DataFrame:
    """Coerce columns to nullable pandas dtypes so CSV writes cleanly.

    - INT / BIGINT -> Int64 (nullable) so None stays empty and ints don't get '.0'
    - STRING -> string (nullable)
    """
    out = df.copy()
    for col in spec.columns:
        if col.name not in out.columns:
            continue
        t = col.sql_type.upper()
        if t in ("INT", "BIGINT", "INTEGER"):
            out[col.name] = pd.to_numeric(out[col.name], errors="coerce").astype("Int64")
        elif t == "STRING":
            out[col.name] = out[col.name].astype("string")
    return out


def write_all(tables: dict[str, pd.DataFrame], out_dir: Path, specs_by_name: dict) -> None:
    csv_dir = out_dir / "csv"
    parquet_dir = out_dir / "parquet"
    csv_dir.mkdir(parents=True, exist_ok=True)
    parquet_dir.mkdir(parents=True, exist_ok=True)

    for name, df in tables.items():
        spec = specs_by_name[name]
        df = _coerce_dtypes(df, spec)
        csv_path = csv_dir / f"{name}.csv"
        parquet_path = parquet_dir / f"{name}.parquet"
        df.to_csv(csv_path, index=False)
        df.to_parquet(parquet_path, index=False)
        print(f"  wrote {name}: {len(df):>6} rows -> {csv_path.name}, {parquet_path.name}")


def validate_pk_fk(tables: dict[str, pd.DataFrame]) -> bool:
    """Validate that all primary keys are unique and all FKs reference real rows."""
    print("\n--- PK/FK validation ---")
    ok = True
    all_specs = (
        domain1_crm_lending.SPECS
        + domain2_corp_finance_hr.SPECS
        + domain3_insurance.SPECS
        + domain4_esg_values.SPECS
    )
    specs_by_name = {s.name: s for s in all_specs}

    for spec in all_specs:
        df = tables[spec.name]

        if spec.primary_key:
            pk_cols = spec.primary_key
            dup_count = df.duplicated(subset=pk_cols).sum()
            if dup_count > 0:
                print(f"  [FAIL] {spec.name}.{pk_cols}: {dup_count} duplicate PK rows")
                ok = False
            else:
                print(f"  [OK]   {spec.name}.{pk_cols} unique ({len(df)} rows)")

        for cols, ref_table, ref_cols in spec.foreign_keys:
            if ref_table not in tables:
                print(f"  [WARN] {spec.name}: FK ref table {ref_table} not generated, skipping")
                continue
            child = df[cols].dropna()
            if child.empty:
                continue
            parent_set = set(tables[ref_table][ref_cols[0]].tolist())
            orphans = ~child[cols[0]].isin(parent_set)
            n_orphans = int(orphans.sum())
            if n_orphans:
                print(f"  [FAIL] {spec.name}.{cols[0]} -> {ref_table}.{ref_cols[0]}: {n_orphans} orphan rows")
                ok = False
            else:
                print(f"  [OK]   {spec.name}.{cols[0]} -> {ref_table}.{ref_cols[0]} ({len(child)} refs)")
    return ok


def generate_all_tables() -> dict[str, pd.DataFrame]:
    print("Generating Domain 1: CRM / Lending ...")
    d1 = domain1_crm_lending.generate_all()
    print("Generating Domain 2: Corp Ops / Finance / HR ...")
    d2 = domain2_corp_finance_hr.generate_all()
    print("Generating Domain 3: Insurance ...")
    d3 = domain3_insurance.generate_all(d1["member_profiles"])
    print("Generating Domain 4: ESG / Values ...")
    d4 = domain4_esg_values.generate_all(d1["member_profiles"], d1["personal_commercial_loans"])
    return {**d1, **d2, **d3, **d4}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "data",
        help="Output directory (will write to OUT/csv and OUT/parquet)",
    )
    args = parser.parse_args(argv)

    tables = generate_all_tables()
    print(f"\nWriting artifacts to {args.out}")
    all_specs = (
        domain1_crm_lending.SPECS
        + domain2_corp_finance_hr.SPECS
        + domain3_insurance.SPECS
        + domain4_esg_values.SPECS
    )
    specs_by_name = {s.name: s for s in all_specs}
    write_all(tables, args.out, specs_by_name)
    if not validate_pk_fk(tables):
        print("\n[ERROR] PK/FK validation failed")
        return 1
    print("\n[OK] All 15 tables generated and validated.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
