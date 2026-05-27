"""Domain 1 — CRM / Member 360 & Lending Operations (5 tables).

Planted anomalies:
  #1 Mount Pleasant (V5T) branch closure — surfaced as a churn cluster in
     member_profiles (B07 members churning at 8x baseline in June 2025).
  #6 Loan origination peak in 2025-Q3 visible in personal_commercial_loans.
"""
from __future__ import annotations

import datetime as dt
import random

import numpy as np
import pandas as pd
from faker import Faker

from generators.common import (
    BRANCHES,
    BRANCH_IDS,
    CLOSED_BRANCH,
    Column,
    LOAN_PRODUCTS,
    REFERENCE_DATE,
    ROWS_PER_TABLE,
    SEED,
    SEGMENT_NAMES,
    SEGMENT_WEIGHTS,
    TableSpec,
    WINDOW_START,
    random_date_in_window,
    reset_seed,
)

fake = Faker("en_CA")
fake.seed_instance(SEED)


# --- Specs --------------------------------------------------------------------
SPEC_MEMBER_PROFILES = TableSpec(
    name="member_profiles",
    comment="Core member registry. One row per member with demographics, segmentation, and risk indicators. Public-derivable BC segments only; no real PII.",
    columns=[
        Column("member_id", "BIGINT", "Surrogate primary key for the member."),
        Column("first_name", "STRING", "Synthetic first name (Faker en_CA)."),
        Column("last_name", "STRING", "Synthetic last name (Faker en_CA)."),
        Column("date_of_birth", "DATE", "Date of birth used to derive age band."),
        Column("age_band", "STRING", "Bucketed age band: <25, 25-34, 35-49, 50-64, 65+."),
        Column("segment", "STRING", "BC member segment (8 values). Drives product propensity."),
        Column("home_branch_id", "STRING", "Foreign-key-like reference to branches.branch_id (denormalized)."),
        Column("home_postal_code", "STRING", "Three-character BC FSA (postal code prefix)."),
        Column("city", "STRING", "Branch service city."),
        Column("province", "STRING", "Always 'BC' for Vancity-flavored dataset."),
        Column("member_since", "DATE", "Date the member joined Vancity (within rolling 12-month window)."),
        Column("active_flag", "BOOLEAN", "True if member is currently active. Note: branch closure cluster in V5T June 2025."),
        Column("churn_date", "DATE", "Date member became inactive, NULL if active. Planted anomaly: V5T cluster in 2025-06."),
        Column("email_opt_in", "BOOLEAN", "Marketing email consent."),
        Column("risk_tier", "STRING", "Internal risk tier: LOW, MEDIUM, HIGH."),
    ],
    primary_key=["member_id"],
    foreign_keys=[],
)

SPEC_PERSONAL_COMMERCIAL_LOANS = TableSpec(
    name="personal_commercial_loans",
    comment="Loan originations across Personal and Commercial portfolios. Includes Vancity values-based products (Planet-Wise, Fair & Fast, Indigenous Business, Co-op Capital).",
    columns=[
        Column("loan_id", "BIGINT", "Surrogate primary key for the loan."),
        Column("member_id", "BIGINT", "FK to member_profiles.member_id."),
        Column("loan_type", "STRING", "Personal or Commercial."),
        Column("product_name", "STRING", "Marketed product name (see Vancity product family)."),
        Column("origination_date", "DATE", "Date the loan was originated. Concentration in 2025-Q3 (rate-cut driven)."),
        Column("principal_amount_cad", "DECIMAL(18,2)", "Original principal in CAD."),
        Column("outstanding_balance_cad", "DECIMAL(18,2)", "Current outstanding balance in CAD."),
        Column("interest_rate_pct", "DECIMAL(5,3)", "Annual interest rate as a percentage."),
        Column("term_months", "INT", "Loan term length in months."),
        Column("status", "STRING", "ACTIVE, PAID_OFF, DEFAULTED, RESTRUCTURED."),
        Column("branch_id", "STRING", "Originating branch_id."),
    ],
    primary_key=["loan_id"],
    foreign_keys=[(["member_id"], "member_profiles", ["member_id"])],
)

SPEC_CREDIT_ADJUDICATION_LOGS = TableSpec(
    name="credit_adjudication_logs",
    comment="Credit adjudication decisions. One row per loan application decision with score, DTI, and decision rationale.",
    columns=[
        Column("adjudication_id", "BIGINT", "Surrogate primary key."),
        Column("member_id", "BIGINT", "FK to member_profiles.member_id."),
        Column("loan_id", "BIGINT", "FK to personal_commercial_loans.loan_id."),
        Column("decision_ts", "TIMESTAMP", "Timestamp the adjudication decision was rendered."),
        Column("credit_score", "INT", "Beacon/Equifax-style credit score 300-900."),
        Column("debt_to_income_ratio", "DECIMAL(5,2)", "DTI as a ratio (0.42 = 42%)."),
        Column("loan_to_value_ratio", "DECIMAL(5,2)", "LTV for secured products, NULL for unsecured."),
        Column("decision", "STRING", "APPROVE, DECLINE, REFER, COUNTEROFFER."),
        Column("decision_reason_code", "STRING", "Standardized rationale code (e.g., DTI_TOO_HIGH)."),
        Column("adjudicator", "STRING", "AUTO_RULES, UNDERWRITER_L1, UNDERWRITER_L2."),
    ],
    primary_key=["adjudication_id"],
    foreign_keys=[
        (["member_id"], "member_profiles", ["member_id"]),
        (["loan_id"], "personal_commercial_loans", ["loan_id"]),
    ],
)

SPEC_COLLECTIONS_DELINQUENCY = TableSpec(
    name="collections_delinquency",
    comment="Delinquency and collections records for loans that have entered arrears.",
    columns=[
        Column("collection_id", "BIGINT", "Surrogate primary key."),
        Column("loan_id", "BIGINT", "FK to personal_commercial_loans.loan_id."),
        Column("member_id", "BIGINT", "FK to member_profiles.member_id."),
        Column("first_delinquent_date", "DATE", "Date the loan first became delinquent."),
        Column("days_past_due", "INT", "Current DPD bucket value."),
        Column("delinquent_amount_cad", "DECIMAL(18,2)", "Total amount past due in CAD."),
        Column("penalty_fees_cad", "DECIMAL(18,2)", "Late fees + NSF fees accumulated."),
        Column("workout_status", "STRING", "ACTIVE, IN_HARDSHIP_PLAN, SETTLED, WRITTEN_OFF."),
        Column("last_contact_date", "DATE", "Date of last collections outreach."),
        Column("hardship_program_flag", "BOOLEAN", "True if enrolled in Vancity hardship/forbearance."),
    ],
    primary_key=["collection_id"],
    foreign_keys=[
        (["loan_id"], "personal_commercial_loans", ["loan_id"]),
        (["member_id"], "member_profiles", ["member_id"]),
    ],
)

SPEC_MORTGAGE_SERVICING = TableSpec(
    name="mortgage_servicing",
    comment="Mortgage servicing records for Affordable Housing and Co-op mortgages. Tracks property valuations, escrow, and amortization split.",
    columns=[
        Column("mortgage_id", "BIGINT", "Surrogate primary key."),
        Column("loan_id", "BIGINT", "FK to personal_commercial_loans.loan_id (loan_type='Personal' or 'Commercial' for mortgage products)."),
        Column("member_id", "BIGINT", "FK to member_profiles.member_id."),
        Column("property_postal_code", "STRING", "Three-character BC FSA of the property."),
        Column("property_type", "STRING", "DETACHED, TOWNHOUSE, CONDO, COOP, MULTI_UNIT."),
        Column("appraised_value_cad", "DECIMAL(18,2)", "Most recent appraised value."),
        Column("escrow_balance_cad", "DECIMAL(18,2)", "Current escrow balance (taxes + insurance)."),
        Column("principal_paid_ytd_cad", "DECIMAL(18,2)", "Principal repaid in the current year."),
        Column("interest_paid_ytd_cad", "DECIMAL(18,2)", "Interest paid in the current year."),
        Column("next_payment_date", "DATE", "Date the next mortgage payment is due."),
        Column("insurance_provider", "STRING", "CMHC, GENWORTH, CANADA_GUARANTY, NONE (LTV<=80)."),
    ],
    primary_key=["mortgage_id"],
    foreign_keys=[
        (["loan_id"], "personal_commercial_loans", ["loan_id"]),
        (["member_id"], "member_profiles", ["member_id"]),
    ],
)

SPECS = [
    SPEC_MEMBER_PROFILES,
    SPEC_PERSONAL_COMMERCIAL_LOANS,
    SPEC_CREDIT_ADJUDICATION_LOGS,
    SPEC_COLLECTIONS_DELINQUENCY,
    SPEC_MORTGAGE_SERVICING,
]


# --- Generators ---------------------------------------------------------------
def _age_band(dob: dt.date) -> str:
    age = (REFERENCE_DATE - dob).days // 365
    if age < 25:
        return "<25"
    if age < 35:
        return "25-34"
    if age < 50:
        return "35-49"
    if age < 65:
        return "50-64"
    return "65+"


def generate_member_profiles(n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    rows = []
    branches_open = [b for b in BRANCHES if b.closed_on is None]

    # Anomaly #1: oversample V5T (B07) members so the closure cluster is detectable.
    # Roughly 8% of members live near the closed branch (vs 1/17 = ~6% uniform).
    branch_pool = branches_open + [CLOSED_BRANCH] * 4

    for i in range(n):
        branch = random.choice(branch_pool)
        segment = random.choices(SEGMENT_NAMES, weights=SEGMENT_WEIGHTS, k=1)[0]
        dob = fake.date_between(start_date="-85y", end_date="-19y")
        member_since = random_date_in_window()

        # Plant churn cluster: B07 members spike June 2025 (post-closure)
        active = True
        churn_date = None
        if branch.branch_id == CLOSED_BRANCH.branch_id:
            if random.random() < 0.30:
                # Closure-driven churn cluster
                closure = CLOSED_BRANCH.closed_on
                churn_date = closure + dt.timedelta(days=random.randint(0, 60))
                active = False
        else:
            if random.random() < 0.04:  # baseline churn ~4%
                active = False
                churn_date = random_date_in_window()

        rows.append(
            {
                "member_id": 100000 + i,
                "first_name": fake.first_name(),
                "last_name": fake.last_name(),
                "date_of_birth": dob,
                "age_band": _age_band(dob),
                "segment": segment,
                "home_branch_id": branch.branch_id,
                "home_postal_code": branch.postal_code,
                "city": branch.city,
                "province": "BC",
                "member_since": member_since,
                "active_flag": active,
                "churn_date": churn_date,
                "email_opt_in": random.random() < 0.65,
                "risk_tier": random.choices(["LOW", "MEDIUM", "HIGH"], weights=[0.6, 0.3, 0.1])[0],
            }
        )
    return pd.DataFrame(rows)


def generate_personal_commercial_loans(members: pd.DataFrame, n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    member_ids = members["member_id"].tolist()
    branch_ids = members["home_branch_id"].tolist()
    member_branch = dict(zip(member_ids, branch_ids))

    rows = []
    for i in range(n):
        mid = random.choice(member_ids)
        product = random.choice(LOAN_PRODUCTS)
        loan_type = "Commercial" if product in ("Indigenous Business Loan", "Co-op Capital Loan") else "Personal"

        # Anomaly #6: origination peak in 2025-Q3 (July-Sept 2025) at 2x baseline
        if random.random() < 0.30:
            orig = dt.date(2025, random.choice([7, 8, 9]), random.randint(1, 28))
        else:
            orig = random_date_in_window()

        principal = round(random.uniform(2_500, 950_000), 2)
        outstanding = round(principal * random.uniform(0.40, 1.0), 2)
        rate = round(random.uniform(3.95, 12.5), 3)
        term = random.choice([12, 24, 36, 60, 120, 240, 300])
        status = random.choices(
            ["ACTIVE", "PAID_OFF", "DEFAULTED", "RESTRUCTURED"],
            weights=[0.78, 0.15, 0.04, 0.03],
        )[0]

        rows.append(
            {
                "loan_id": 700000 + i,
                "member_id": mid,
                "loan_type": loan_type,
                "product_name": product,
                "origination_date": orig,
                "principal_amount_cad": principal,
                "outstanding_balance_cad": outstanding,
                "interest_rate_pct": rate,
                "term_months": term,
                "status": status,
                "branch_id": member_branch[mid],
            }
        )
    return pd.DataFrame(rows)


def generate_credit_adjudication_logs(members: pd.DataFrame, loans: pd.DataFrame, n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    loan_records = loans[["loan_id", "member_id", "origination_date"]].to_dict("records")
    rows = []
    for i in range(n):
        loan = random.choice(loan_records)
        # Adjudication ~0-21 days before origination
        decision_ts = dt.datetime.combine(loan["origination_date"], dt.time(0, 0)) - dt.timedelta(
            days=random.randint(0, 21), hours=random.randint(0, 23)
        )
        score = int(np.clip(np.random.normal(720, 70), 300, 900))
        dti = round(np.clip(np.random.normal(0.35, 0.12), 0.05, 0.95), 2)
        ltv = round(np.clip(np.random.normal(0.72, 0.15), 0.20, 0.99), 2) if random.random() < 0.6 else None
        decision = random.choices(
            ["APPROVE", "DECLINE", "REFER", "COUNTEROFFER"],
            weights=[0.78, 0.10, 0.07, 0.05],
        )[0]
        reason = {
            "APPROVE": "MEETS_POLICY",
            "DECLINE": random.choice(["DTI_TOO_HIGH", "LOW_CREDIT_SCORE", "INSUFFICIENT_INCOME"]),
            "REFER": "MANUAL_REVIEW_REQUIRED",
            "COUNTEROFFER": "LTV_ADJUSTMENT",
        }[decision]
        rows.append(
            {
                "adjudication_id": 300000 + i,
                "member_id": loan["member_id"],
                "loan_id": loan["loan_id"],
                "decision_ts": decision_ts,
                "credit_score": score,
                "debt_to_income_ratio": dti,
                "loan_to_value_ratio": ltv,
                "decision": decision,
                "decision_reason_code": reason,
                "adjudicator": random.choice(["AUTO_RULES", "UNDERWRITER_L1", "UNDERWRITER_L2"]),
            }
        )
    return pd.DataFrame(rows)


def generate_collections_delinquency(members: pd.DataFrame, loans: pd.DataFrame, n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    # Only loans that could realistically be in collections
    eligible = loans[loans["status"].isin(["ACTIVE", "DEFAULTED", "RESTRUCTURED"])][
        ["loan_id", "member_id"]
    ].to_dict("records")
    rows = []
    for i in range(n):
        l = random.choice(eligible)
        first_del = random_date_in_window()
        dpd = random.choice([30, 60, 90, 120, 150, 180, 210, 240])
        delinquent_amt = round(random.uniform(150, 18_000), 2)
        penalty = round(delinquent_amt * random.uniform(0.01, 0.08), 2)
        status = random.choices(
            ["ACTIVE", "IN_HARDSHIP_PLAN", "SETTLED", "WRITTEN_OFF"],
            weights=[0.55, 0.25, 0.15, 0.05],
        )[0]
        rows.append(
            {
                "collection_id": 500000 + i,
                "loan_id": l["loan_id"],
                "member_id": l["member_id"],
                "first_delinquent_date": first_del,
                "days_past_due": dpd,
                "delinquent_amount_cad": delinquent_amt,
                "penalty_fees_cad": penalty,
                "workout_status": status,
                "last_contact_date": first_del + dt.timedelta(days=random.randint(1, 90)),
                "hardship_program_flag": status == "IN_HARDSHIP_PLAN",
            }
        )
    return pd.DataFrame(rows)


def generate_mortgage_servicing(members: pd.DataFrame, loans: pd.DataFrame, n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    mortgage_products = ("Affordable Housing Mortgage", "Co-op Capital Loan", "Planet-Wise Home Retrofit Loan")
    eligible = loans[loans["product_name"].isin(mortgage_products)][["loan_id", "member_id"]].to_dict("records")
    if not eligible:
        eligible = loans[["loan_id", "member_id"]].to_dict("records")
    branch_postal = {b.branch_id: b.postal_code for b in BRANCHES}

    rows = []
    for i in range(n):
        l = random.choice(eligible)
        mid = l["member_id"]
        mem_branch = members.loc[members["member_id"] == mid, "home_branch_id"].iloc[0]
        appraised = round(random.uniform(420_000, 2_900_000), 2)
        escrow = round(random.uniform(800, 14_500), 2)
        prop_type = random.choice(["DETACHED", "TOWNHOUSE", "CONDO", "COOP", "MULTI_UNIT"])
        rows.append(
            {
                "mortgage_id": 900000 + i,
                "loan_id": l["loan_id"],
                "member_id": mid,
                "property_postal_code": branch_postal.get(mem_branch, "V6B"),
                "property_type": prop_type,
                "appraised_value_cad": appraised,
                "escrow_balance_cad": escrow,
                "principal_paid_ytd_cad": round(random.uniform(2_500, 38_000), 2),
                "interest_paid_ytd_cad": round(random.uniform(3_500, 52_000), 2),
                "next_payment_date": REFERENCE_DATE + dt.timedelta(days=random.randint(1, 30)),
                "insurance_provider": random.choice(["CMHC", "GENWORTH", "CANADA_GUARANTY", "NONE"]),
            }
        )
    return pd.DataFrame(rows)


def generate_all() -> dict[str, pd.DataFrame]:
    members = generate_member_profiles()
    loans = generate_personal_commercial_loans(members)
    adj = generate_credit_adjudication_logs(members, loans)
    coll = generate_collections_delinquency(members, loans)
    mort = generate_mortgage_servicing(members, loans)
    return {
        "member_profiles": members,
        "personal_commercial_loans": loans,
        "credit_adjudication_logs": adj,
        "collections_delinquency": coll,
        "mortgage_servicing": mort,
    }
