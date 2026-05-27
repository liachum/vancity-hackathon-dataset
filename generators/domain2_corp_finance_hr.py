"""Domain 2 — Corporate Operations, Finance & HR (4 tables).

Planted anomalies:
  #2 Core-system outage week of 2025-09-14 — general_ledger posting volume
     drops ~80% Sept 14-20 vs surrounding weeks (entries suppressed).
  #5 Deposit-account balance growth in 2025-Q4 / 2026-Q1 as the Bank of Canada
     cut rates. Surfaces via general_ledger account 2100 (Member Deposits)
     credit-side activity (~2.5x lift vs pre-cut baseline).
"""
from __future__ import annotations

import datetime as dt
import random

import numpy as np
import pandas as pd
from faker import Faker

from generators.common import (
    Column,
    REFERENCE_DATE,
    ROWS_PER_TABLE,
    SEED,
    TableSpec,
    WINDOW_START,
    random_date_in_window,
    reset_seed,
)

fake = Faker("en_CA")
fake.seed_instance(SEED)


# --- Chart of accounts (public-generic Canadian credit union COA) -------------
CHART_OF_ACCOUNTS = [
    ("1000", "Cash on Hand", "ASSET"),
    ("1100", "Investment Securities", "ASSET"),
    ("1200", "Member Loans Receivable", "ASSET"),
    ("1300", "Member Mortgages Receivable", "ASSET"),
    ("1400", "Premises & Equipment", "ASSET"),
    ("2100", "Member Deposits", "LIABILITY"),
    ("2200", "Term Deposits", "LIABILITY"),
    ("2300", "Borrowings from Central 1", "LIABILITY"),
    ("3000", "Member Equity Shares", "EQUITY"),
    ("3100", "Retained Earnings", "EQUITY"),
    ("4000", "Interest Income", "REVENUE"),
    ("4100", "Fee Income", "REVENUE"),
    ("4200", "Insurance Commission Revenue", "REVENUE"),
    ("5000", "Interest Expense", "EXPENSE"),
    ("5100", "Salaries & Benefits", "EXPENSE"),
    ("5200", "Occupancy & Branch Operations", "EXPENSE"),
    ("5300", "Technology & Operations", "EXPENSE"),
    ("5400", "Community Impact Contributions", "EXPENSE"),
]
DEPARTMENTS = [
    "Retail Banking",
    "Commercial Banking",
    "Wealth Management",
    "Insurance Solutions",
    "Member Experience",
    "Risk & Compliance",
    "Technology",
    "People & Culture",
    "Community Impact",
    "Finance & Treasury",
]


# --- Specs --------------------------------------------------------------------
SPEC_GENERAL_LEDGER = TableSpec(
    name="general_ledger",
    comment="Journal entries posted to the general ledger. Debits and credits are balanced within each journal_entry_id. Anomaly: deposit growth (acct 2100) accelerates in 2025-Q4/2026-Q1.",
    columns=[
        Column("journal_entry_id", "BIGINT", "Surrogate primary key for the journal entry leg."),
        Column("journal_batch_id", "STRING", "Batch identifier grouping balanced debit/credit legs."),
        Column("posting_date", "DATE", "Date the entry was posted to the ledger."),
        Column("fiscal_period", "STRING", "Fiscal period in YYYY-MM format."),
        Column("account_number", "STRING", "Chart of accounts account number."),
        Column("account_name", "STRING", "Account display name."),
        Column("account_type", "STRING", "ASSET, LIABILITY, EQUITY, REVENUE, EXPENSE."),
        Column("debit_amount_cad", "DECIMAL(18,2)", "Debit amount in CAD. Zero if this leg is a credit."),
        Column("credit_amount_cad", "DECIMAL(18,2)", "Credit amount in CAD. Zero if this leg is a debit."),
        Column("description", "STRING", "Free-text description of the entry."),
        Column("department", "STRING", "Posting department."),
    ],
    primary_key=["journal_entry_id"],
    foreign_keys=[],
)

SPEC_AP_AR = TableSpec(
    name="accounts_payable_receivable",
    comment="Mixed AP (vendor invoices owed) and AR (member billings owed to Vancity) records. Use direction column to filter.",
    columns=[
        Column("invoice_id", "BIGINT", "Surrogate primary key."),
        Column("direction", "STRING", "AP (we owe vendor) or AR (counterparty owes us)."),
        Column("counterparty_name", "STRING", "Vendor or commercial-member counterparty name."),
        Column("counterparty_type", "STRING", "VENDOR, COMMERCIAL_MEMBER, REGULATOR."),
        Column("invoice_date", "DATE", "Date the invoice was issued."),
        Column("due_date", "DATE", "Date payment is due (Net 30/60/90)."),
        Column("amount_cad", "DECIMAL(18,2)", "Invoice amount in CAD."),
        Column("payment_terms", "STRING", "NET_30, NET_60, NET_90, DUE_ON_RECEIPT."),
        Column("status", "STRING", "OPEN, PAID, OVERDUE, DISPUTED, WRITTEN_OFF."),
        Column("aging_bucket", "STRING", "CURRENT, 1-30, 31-60, 61-90, 90+."),
        Column("department", "STRING", "Owning department."),
    ],
    primary_key=["invoice_id"],
    foreign_keys=[],
)

SPEC_EMPLOYEE_SURVEYS = TableSpec(
    name="employee_engagement_surveys",
    comment="Anonymized quarterly engagement-survey responses. employee_id is a stable surrogate that joins to performance_management; no real employee PII.",
    columns=[
        Column("survey_response_id", "BIGINT", "Surrogate primary key for this individual response."),
        Column("employee_id", "BIGINT", "Anonymized employee surrogate. Joinable to performance_management.employee_id (not a UC FK because employee_id is non-unique in performance_management)."),
        Column("department", "STRING", "Department the employee belongs to."),
        Column("survey_quarter", "STRING", "Quarter the survey was administered, YYYY-QN."),
        Column("response_date", "DATE", "Date the response was submitted."),
        Column("engagement_score", "INT", "1-5 Likert overall engagement."),
        Column("manager_score", "INT", "1-5 Likert: confidence in direct manager."),
        Column("mission_alignment_score", "INT", "1-5 Likert: alignment to Make Good Money mission."),
        Column("enps", "INT", "Employee NPS, range -100 to 100."),
        Column("tenure_years", "DECIMAL(4,1)", "Years employed at Vancity."),
        Column("remote_flag", "BOOLEAN", "True if employee primarily works remote/hybrid."),
    ],
    primary_key=["survey_response_id"],
    foreign_keys=[],
)

SPEC_PERFORMANCE_MANAGEMENT = TableSpec(
    name="performance_management",
    comment="Quarterly performance reviews. Each row is one review for one employee in one quarter. manager_employee_id self-references this table.",
    columns=[
        Column("review_id", "BIGINT", "Surrogate primary key for the review record."),
        Column("employee_id", "BIGINT", "Anonymized employee surrogate."),
        Column("manager_employee_id", "BIGINT", "Self-reference: employee_id of the manager."),
        Column("department", "STRING", "Department."),
        Column("review_period", "STRING", "Period reviewed, YYYY-QN."),
        Column("review_date", "DATE", "Date the review was conducted."),
        Column("goals_completion_pct", "DECIMAL(5,2)", "Percent of quarterly goals completed."),
        Column("manager_rating", "STRING", "EXCEEDS, MEETS, PARTIAL, BELOW."),
        Column("self_rating", "STRING", "EXCEEDS, MEETS, PARTIAL, BELOW."),
        Column("promotion_recommendation", "BOOLEAN", "Manager-flagged for promotion this cycle."),
        Column("comp_band", "STRING", "Compensation band: P1-P6 individual contributor or M1-M5 management."),
    ],
    primary_key=["review_id"],
    foreign_keys=[],
)

SPECS = [
    SPEC_GENERAL_LEDGER,
    SPEC_AP_AR,
    SPEC_PERFORMANCE_MANAGEMENT,  # employee_engagement_surveys FK references this, so list first
    SPEC_EMPLOYEE_SURVEYS,
]


# --- Generators ---------------------------------------------------------------
OUTAGE_START = dt.date(2025, 9, 14)
OUTAGE_END = dt.date(2025, 9, 20)


def _draw_posting_date(rng_state: random.Random | None = None) -> dt.date:
    """Draw a posting date with anomaly #2: suppress dates in the outage week."""
    r = rng_state or random
    while True:
        d = random_date_in_window(r)
        # Outage week — keep only ~20% of draws (i.e. drop 80%)
        if OUTAGE_START <= d <= OUTAGE_END and r.random() > 0.20:
            continue
        return d


def generate_general_ledger(n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    rows = []
    # Produce ~n/2 balanced batches (2 legs each) for clean DR/CR balance.
    n_batches = n // 2
    for b in range(n_batches):
        # Anomaly #5: 2100 Member Deposits credited 2x in 2025-Q4/2026-Q1
        if random.random() < 0.40:
            posting = _draw_posting_date()
            credit_acct = ("2100", "Member Deposits", "LIABILITY")
            debit_acct = ("1000", "Cash on Hand", "ASSET")
            amount = round(random.uniform(15_000, 320_000), 2)
            # Boost amount if in BoC-cut window
            if dt.date(2025, 10, 1) <= posting <= dt.date(2026, 3, 31):
                amount = round(amount * random.uniform(1.5, 2.4), 2)
        else:
            posting = _draw_posting_date()
            # Pick any two distinct accounts; randomize debit/credit assignment
            a1, a2 = random.sample(CHART_OF_ACCOUNTS, 2)
            debit_acct, credit_acct = a1, a2
            amount = round(random.uniform(250, 95_000), 2)

        period = posting.strftime("%Y-%m")
        batch_id = f"JB-{b+1:06d}"
        dept = random.choice(DEPARTMENTS)

        for leg, (acct, side) in enumerate(
            [(debit_acct, "DR"), (credit_acct, "CR")]
        ):
            rows.append(
                {
                    "journal_entry_id": 800000 + b * 2 + leg,
                    "journal_batch_id": batch_id,
                    "posting_date": posting,
                    "fiscal_period": period,
                    "account_number": acct[0],
                    "account_name": acct[1],
                    "account_type": acct[2],
                    "debit_amount_cad": amount if side == "DR" else 0.00,
                    "credit_amount_cad": amount if side == "CR" else 0.00,
                    "description": f"{side} entry — {acct[1]}",
                    "department": dept,
                }
            )
    return pd.DataFrame(rows)


def generate_accounts_payable_receivable(n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    rows = []
    for i in range(n):
        direction = random.choices(["AP", "AR"], weights=[0.55, 0.45])[0]
        terms = random.choice(["NET_30", "NET_60", "NET_90", "DUE_ON_RECEIPT"])
        offset = {"NET_30": 30, "NET_60": 60, "NET_90": 90, "DUE_ON_RECEIPT": 0}[terms]
        inv_date = random_date_in_window()
        due = inv_date + dt.timedelta(days=offset)
        amount = round(random.uniform(120, 240_000), 2)
        ctype = random.choice(["VENDOR", "COMMERCIAL_MEMBER", "REGULATOR"]) if direction == "AP" else "COMMERCIAL_MEMBER"
        status = random.choices(
            ["OPEN", "PAID", "OVERDUE", "DISPUTED", "WRITTEN_OFF"],
            weights=[0.30, 0.55, 0.10, 0.03, 0.02],
        )[0]
        days_late = max(0, (REFERENCE_DATE - due).days)
        if status == "PAID":
            aging = "CURRENT"
        elif days_late == 0:
            aging = "CURRENT"
        elif days_late <= 30:
            aging = "1-30"
        elif days_late <= 60:
            aging = "31-60"
        elif days_late <= 90:
            aging = "61-90"
        else:
            aging = "90+"
        rows.append(
            {
                "invoice_id": 600000 + i,
                "direction": direction,
                "counterparty_name": fake.company(),
                "counterparty_type": ctype,
                "invoice_date": inv_date,
                "due_date": due,
                "amount_cad": amount,
                "payment_terms": terms,
                "status": status,
                "aging_bucket": aging,
                "department": random.choice(DEPARTMENTS),
            }
        )
    return pd.DataFrame(rows)


def generate_performance_management(n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    # Build a stable pool of ~150 employees with managers
    n_employees = 150
    employees = list(range(20000, 20000 + n_employees))
    departments_per_emp = {eid: random.choice(DEPARTMENTS) for eid in employees}
    # First 15 are managers; everyone else reports to a manager in the same dept (or random)
    managers = employees[:15]
    manager_for = {}
    for eid in employees:
        if eid in managers:
            manager_for[eid] = random.choice([m for m in managers if m != eid])
        else:
            same_dept_mgrs = [m for m in managers if departments_per_emp[m] == departments_per_emp[eid]]
            manager_for[eid] = random.choice(same_dept_mgrs) if same_dept_mgrs else random.choice(managers)

    rows = []
    quarters = ["2025-Q3", "2025-Q4", "2026-Q1", "2026-Q2"]
    for i in range(n):
        eid = random.choice(employees)
        q = random.choice(quarters)
        rating = random.choices(
            ["EXCEEDS", "MEETS", "PARTIAL", "BELOW"], weights=[0.15, 0.65, 0.15, 0.05]
        )[0]
        self_rating = random.choices(
            ["EXCEEDS", "MEETS", "PARTIAL", "BELOW"], weights=[0.25, 0.55, 0.15, 0.05]
        )[0]
        rows.append(
            {
                "review_id": 400000 + i,
                "employee_id": eid,
                "manager_employee_id": manager_for[eid],
                "department": departments_per_emp[eid],
                "review_period": q,
                "review_date": random_date_in_window(),
                "goals_completion_pct": round(np.clip(np.random.normal(85, 18), 5, 120), 2),
                "manager_rating": rating,
                "self_rating": self_rating,
                "promotion_recommendation": rating == "EXCEEDS" and random.random() < 0.4,
                "comp_band": random.choice(
                    ["P1", "P2", "P3", "P4", "P5", "P6", "M1", "M2", "M3", "M4", "M5"]
                ),
            }
        )
    return pd.DataFrame(rows), employees, departments_per_emp


def generate_employee_engagement_surveys(employees: list[int], dept_for: dict[int, str], n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    rows = []
    quarters = ["2025-Q3", "2025-Q4", "2026-Q1", "2026-Q2"]
    for i in range(n):
        eid = random.choice(employees)
        rows.append(
            {
                "survey_response_id": 200000 + i,
                "employee_id": eid,
                "department": dept_for[eid],
                "survey_quarter": random.choice(quarters),
                "response_date": random_date_in_window(),
                "engagement_score": random.choices([1, 2, 3, 4, 5], weights=[0.05, 0.10, 0.20, 0.40, 0.25])[0],
                "manager_score": random.choices([1, 2, 3, 4, 5], weights=[0.05, 0.10, 0.20, 0.40, 0.25])[0],
                "mission_alignment_score": random.choices([1, 2, 3, 4, 5], weights=[0.02, 0.05, 0.15, 0.43, 0.35])[0],
                "enps": int(np.clip(np.random.normal(35, 22), -100, 100)),
                "tenure_years": round(random.uniform(0.2, 22.0), 1),
                "remote_flag": random.random() < 0.55,
            }
        )
    return pd.DataFrame(rows)


def generate_all() -> dict[str, pd.DataFrame]:
    gl = generate_general_ledger()
    ap_ar = generate_accounts_payable_receivable()
    perf, employees, dept_for = generate_performance_management()
    # Only generate survey responses for employees who appear in perf reviews
    # so the join survey -> perf is always satisfied for at least one row.
    reviewed_employees = sorted(set(perf["employee_id"].tolist()))
    surveys = generate_employee_engagement_surveys(reviewed_employees, dept_for)
    return {
        "general_ledger": gl,
        "accounts_payable_receivable": ap_ar,
        "performance_management": perf,
        "employee_engagement_surveys": surveys,
    }
