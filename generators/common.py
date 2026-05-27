"""Shared registries and helpers used by all four domain generators.

All dates roll from REFERENCE_DATE (2026-05-26). All randomness is seeded.
Public-derivable design: BC segments, BC branches, Vancity product names are
all from vancity.com / 2024 annual report. No real PII, no internal intel.
"""
from __future__ import annotations

import datetime as dt
import random
from dataclasses import dataclass

import numpy as np

SEED = 2026
ROWS_PER_TABLE = 500
REFERENCE_DATE = dt.date(2026, 5, 26)
WINDOW_START = REFERENCE_DATE - dt.timedelta(days=365)


def reset_seed() -> None:
    random.seed(SEED)
    np.random.seed(SEED)


# --- BC member segments (public-derivable from vancity.com brand messaging) ----
SEGMENTS = [
    ("Mission-Aligned Activists", 0.18),
    ("BC Tech Professional", 0.16),
    ("New Immigrant", 0.14),
    ("Affordable Housing Co-op", 0.14),
    ("Vancouver Island Retiree", 0.13),
    ("Gen Z Digital Native", 0.13),
    ("Squamish/Whistler Outdoor", 0.07),
    ("Indigenous Banking", 0.05),
]
SEGMENT_NAMES = [s[0] for s in SEGMENTS]
SEGMENT_WEIGHTS = [s[1] for s in SEGMENTS]


# --- 17 BC branches with public postal codes ---------------------------------
# B07 (Mt Pleasant V5T) is closed on 2025-06-15 to plant the closure anomaly.
@dataclass(frozen=True)
class Branch:
    branch_id: str
    name: str
    city: str
    postal_code: str
    closed_on: dt.date | None = None


BRANCHES: list[Branch] = [
    Branch("B01", "Vancouver Main", "Vancouver", "V6B"),
    Branch("B02", "Kitsilano", "Vancouver", "V6K"),
    Branch("B03", "Commercial Drive", "Vancouver", "V5L"),
    Branch("B04", "Kerrisdale", "Vancouver", "V6M"),
    Branch("B05", "Marpole", "Vancouver", "V6P"),
    Branch("B06", "Hastings-Sunrise", "Vancouver", "V5K"),
    Branch("B07", "Mount Pleasant", "Vancouver", "V5T", dt.date(2025, 6, 15)),
    Branch("B08", "Burnaby Heights", "Burnaby", "V5B"),
    Branch("B09", "Metrotown", "Burnaby", "V5H"),
    Branch("B10", "Richmond Centre", "Richmond", "V6Y"),
    Branch("B11", "Surrey Central", "Surrey", "V3T"),
    Branch("B12", "North Vancouver", "North Vancouver", "V7M"),
    Branch("B13", "West Vancouver", "West Vancouver", "V7T"),
    Branch("B14", "Victoria Downtown", "Victoria", "V8W"),
    Branch("B15", "Nanaimo", "Nanaimo", "V9R"),
    Branch("B16", "Squamish", "Squamish", "V8B"),
    Branch("B17", "Cormorant Island", "Alert Bay", "V0N"),
]
BRANCH_IDS = [b.branch_id for b in BRANCHES]
CLOSED_BRANCH = next(b for b in BRANCHES if b.closed_on is not None)


# --- Products -----------------------------------------------------------------
DEPOSIT_PRODUCTS = [
    "Everyday Chequing",
    "Jumpstart Savings",
    "Wealth Mindset TFSA",
    "Community Impact Deposit",
    "Shared Success Term Deposit",
]
LOAN_PRODUCTS = [
    "Affordable Housing Mortgage",
    "Planet-Wise Transportation Loan",
    "Planet-Wise Home Retrofit Loan",
    "Fair & Fast Loan",
    "Personal Line of Credit",
    "Indigenous Business Loan",
    "Co-op Capital Loan",
    "enviro Visa",
]
INSURANCE_LOB = [
    "Auto",
    "Home",
    "Tenant",
    "Travel",
    "Life",
    "Critical Illness",
]


# --- Date helpers -------------------------------------------------------------
def random_date_in_window(rng: random.Random | None = None) -> dt.date:
    r = rng or random
    delta = r.randint(0, 365)
    return WINDOW_START + dt.timedelta(days=delta)


def random_datetime_in_window(rng: random.Random | None = None) -> dt.datetime:
    r = rng or random
    delta_s = r.randint(0, 365 * 86400)
    return dt.datetime.combine(WINDOW_START, dt.time(0, 0)) + dt.timedelta(seconds=delta_s)


def weighted_choice(values, weights, rng: random.Random | None = None):
    r = rng or random
    return r.choices(values, weights=weights, k=1)[0]


# --- Schema/COMMENT helper ----------------------------------------------------
@dataclass
class Column:
    name: str
    sql_type: str
    comment: str

    def to_ddl(self) -> str:
        return f"  {self.name} {self.sql_type} COMMENT '{self.comment.replace(chr(39), chr(39)*2)}'"


@dataclass
class TableSpec:
    name: str
    comment: str
    columns: list[Column]
    primary_key: list[str]
    foreign_keys: list[tuple[list[str], str, list[str]]]  # (cols, ref_table, ref_cols)

    @property
    def column_names(self) -> list[str]:
        return [c.name for c in self.columns]

    def create_ddl(self, schema_placeholder: str = "${X}") -> str:
        cols = ",\n".join(c.to_ddl() for c in self.columns)
        ddl = f"CREATE OR REPLACE TABLE {schema_placeholder}.{self.name} (\n{cols}\n) USING DELTA COMMENT '{self.comment}';"
        return ddl

    def pk_alter(self, schema_placeholder: str = "${X}") -> str:
        if not self.primary_key:
            return ""
        cols = ", ".join(self.primary_key)
        return (
            f"ALTER TABLE {schema_placeholder}.{self.name} "
            f"ADD CONSTRAINT pk_{self.name} PRIMARY KEY ({cols});"
        )

    def fk_alters(self, schema_placeholder: str = "${X}") -> list[str]:
        out = []
        for i, (cols, ref_table, ref_cols) in enumerate(self.foreign_keys, start=1):
            out.append(
                f"ALTER TABLE {schema_placeholder}.{self.name} "
                f"ADD CONSTRAINT fk_{self.name}_{i} "
                f"FOREIGN KEY ({', '.join(cols)}) "
                f"REFERENCES {schema_placeholder}.{ref_table} ({', '.join(ref_cols)});"
            )
        return out
