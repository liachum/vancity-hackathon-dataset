"""Render sql/setup.sql from the TableSpec objects in the four domain modules.

Run via: .venv/bin/python -m generators.render_sql
"""
from __future__ import annotations

from pathlib import Path

from generators import (
    domain1_crm_lending,
    domain2_corp_finance_hr,
    domain3_insurance,
    domain4_esg_values,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT = REPO_ROOT / "sql" / "setup.sql"

PREAMBLE = """-- ----------------------------------------------------------------------------
-- Vancity Hackathon Dataset — setup.sql
--
-- 15 tables across 4 domains:
--   1. CRM / Member 360 & Lending      (5 tables)
--   2. Corporate Ops / Finance / HR    (4 tables)
--   3. Insurance Underwriting & Claims (3 tables)
--   4. Values-Based Banking / ESG      (3 tables)
--
-- Substitute ${X} below with your own catalog.schema before running, e.g.:
--   SET X = my_catalog.my_schema;
-- or just find-and-replace ${X} with your target.
--
-- Then either:
--   (a) Upload the .csv files in data/csv/ to a Unity Catalog volume and run
--       the COPY INTO statements at the bottom of this file, OR
--   (b) Upload the .parquet files in data/parquet/ which preserve types better
--       and use the parquet COPY INTO statements.
-- ----------------------------------------------------------------------------

-- Create the target schema if it does not already exist.
-- CREATE SCHEMA IF NOT EXISTS ${X};
"""

COPY_TEMPLATE = """COPY INTO ${{X}}.{table}
FROM '/Volumes/${{X_VOLUME}}/csv/{table}.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');
"""

PARQUET_COPY_TEMPLATE = """COPY INTO ${{X}}.{table}
FROM '/Volumes/${{X_VOLUME}}/parquet/{table}.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');
"""


def render() -> str:
    all_specs = (
        domain1_crm_lending.SPECS
        + domain2_corp_finance_hr.SPECS
        + domain3_insurance.SPECS
        + domain4_esg_values.SPECS
    )
    domain_headers = [
        (domain1_crm_lending.SPECS, "DOMAIN 1 — CRM / MEMBER 360 & LENDING"),
        (domain2_corp_finance_hr.SPECS, "DOMAIN 2 — CORPORATE OPS / FINANCE / HR"),
        (domain3_insurance.SPECS, "DOMAIN 3 — INSURANCE UNDERWRITING & CLAIMS"),
        (domain4_esg_values.SPECS, "DOMAIN 4 — VALUES-BASED BANKING / ESG"),
    ]

    parts = [PREAMBLE]
    parts.append("\n-- ============================================================================")
    parts.append("-- 1. CREATE TABLES")
    parts.append("-- ============================================================================\n")
    for specs, header in domain_headers:
        parts.append(f"-- {'-'*72}\n-- {header}\n-- {'-'*72}\n")
        for spec in specs:
            parts.append(spec.create_ddl())
            parts.append("")

    parts.append("\n-- ============================================================================")
    parts.append("-- 2. PRIMARY KEY + FOREIGN KEY CONSTRAINTS (Unity Catalog informational)")
    parts.append("-- ============================================================================\n")
    for spec in all_specs:
        pk = spec.pk_alter()
        if pk:
            parts.append(pk)
    parts.append("")
    for spec in all_specs:
        for fk in spec.fk_alters():
            parts.append(fk)

    parts.append("\n-- ============================================================================")
    parts.append("-- 3. COPY INTO — load CSVs from a Unity Catalog volume")
    parts.append("--    Substitute ${X_VOLUME} with the catalog.schema.volume path where you")
    parts.append("--    uploaded the data/csv files (e.g. my_catalog.my_schema.hackathon_files).")
    parts.append("-- ============================================================================\n")
    for spec in all_specs:
        parts.append(COPY_TEMPLATE.format(table=spec.name).rstrip())
        parts.append("")

    parts.append("\n-- ============================================================================")
    parts.append("-- 4. (Alternative) COPY INTO — Parquet variants preserve typed columns")
    parts.append("-- ============================================================================\n")
    for spec in all_specs:
        parts.append(PARQUET_COPY_TEMPLATE.format(table=spec.name).rstrip())
        parts.append("")

    return "\n".join(parts) + "\n"


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render())
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
