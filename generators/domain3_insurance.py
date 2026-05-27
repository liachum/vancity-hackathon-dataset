"""Domain 3 — Insurance Underwriting & Claims (3 tables).

Planted anomaly #3: elder crypto-scam fraud cluster surfaces as a Q4 2025 spike
in insurance_claims of type 'CYBER_FRAUD' / 'CRYPTO_SCAM' for members 65+.
"""
from __future__ import annotations

import datetime as dt
import random

import numpy as np
import pandas as pd

from generators.common import (
    Column,
    INSURANCE_LOB,
    REFERENCE_DATE,
    ROWS_PER_TABLE,
    SEED,
    TableSpec,
    random_date_in_window,
    reset_seed,
)


# --- Specs --------------------------------------------------------------------
SPEC_POLICY_ADMINISTRATION = TableSpec(
    name="policy_administration",
    comment="Insurance policy lifecycle records. One row per active or expired policy.",
    columns=[
        Column("policy_id", "BIGINT", "Surrogate primary key."),
        Column("member_id", "BIGINT", "FK to member_profiles.member_id."),
        Column("line_of_business", "STRING", "Auto, Home, Tenant, Travel, Life, Critical Illness."),
        Column("product_code", "STRING", "Internal product code (e.g., AUTO_BASIC, HOME_COMP)."),
        Column("effective_date", "DATE", "Policy effective date (coverage start)."),
        Column("expiration_date", "DATE", "Policy expiration date (coverage end)."),
        Column("coverage_limit_cad", "DECIMAL(18,2)", "Maximum coverage in CAD."),
        Column("deductible_cad", "DECIMAL(18,2)", "Deductible amount in CAD."),
        Column("annual_premium_cad", "DECIMAL(18,2)", "Annual premium in CAD."),
        Column("status", "STRING", "ACTIVE, EXPIRED, LAPSED, CANCELLED."),
        Column("broker_channel", "STRING", "BRANCH, ONLINE, BROKER_PARTNER."),
    ],
    primary_key=["policy_id"],
    foreign_keys=[(["member_id"], "member_profiles", ["member_id"])],
)

SPEC_PREMIUM_BILLING_RENEWALS = TableSpec(
    name="premium_billing_renewals",
    comment="Premium billing and renewal pipeline. One row per billing event for a policy (monthly/quarterly/annual).",
    columns=[
        Column("billing_id", "BIGINT", "Surrogate primary key."),
        Column("policy_id", "BIGINT", "FK to policy_administration.policy_id."),
        Column("billing_date", "DATE", "Date the invoice was generated."),
        Column("due_date", "DATE", "Date the payment is due."),
        Column("billed_amount_cad", "DECIMAL(18,2)", "Amount billed in CAD."),
        Column("paid_amount_cad", "DECIMAL(18,2)", "Amount paid in CAD (0 if unpaid)."),
        Column("payment_frequency", "STRING", "MONTHLY, QUARTERLY, SEMI_ANNUAL, ANNUAL."),
        Column("payment_method", "STRING", "PAD, CREDIT_CARD, CHEQUE, CASH_AT_BRANCH."),
        Column("renewal_status", "STRING", "PENDING_RENEWAL, RENEWED, NON_RENEWED, IN_GRACE."),
        Column("late_payment_flag", "BOOLEAN", "True if payment received after due_date."),
    ],
    primary_key=["billing_id"],
    foreign_keys=[(["policy_id"], "policy_administration", ["policy_id"])],
)

SPEC_INSURANCE_CLAIMS = TableSpec(
    name="insurance_claims",
    comment="Insurance claim records. incident_date <= claim_lodged_date <= payout_date. Anomaly: cyber-fraud / crypto-scam cluster among 65+ members in Q4 2025.",
    columns=[
        Column("claim_id", "BIGINT", "Surrogate primary key."),
        Column("policy_id", "BIGINT", "FK to policy_administration.policy_id."),
        Column("member_id", "BIGINT", "FK to member_profiles.member_id."),
        Column("incident_date", "DATE", "Date the insured incident occurred."),
        Column("claim_lodged_date", "DATE", "Date the claim was lodged. >= incident_date."),
        Column("payout_date", "DATE", "Date the payout was made, NULL if not yet paid."),
        Column("claim_type", "STRING", "Specific claim subtype (e.g., COLLISION, THEFT, CYBER_FRAUD, CRYPTO_SCAM)."),
        Column("claim_amount_cad", "DECIMAL(18,2)", "Claimed amount in CAD."),
        Column("payout_amount_cad", "DECIMAL(18,2)", "Actual payout in CAD, NULL if denied/pending."),
        Column("payout_status", "STRING", "PENDING, APPROVED, PARTIAL, DENIED."),
        Column("adjuster_id", "STRING", "Anonymized adjuster code."),
    ],
    primary_key=["claim_id"],
    foreign_keys=[
        (["policy_id"], "policy_administration", ["policy_id"]),
        (["member_id"], "member_profiles", ["member_id"]),
    ],
)

SPECS = [SPEC_POLICY_ADMINISTRATION, SPEC_PREMIUM_BILLING_RENEWALS, SPEC_INSURANCE_CLAIMS]


# --- Generators ---------------------------------------------------------------
def generate_policy_administration(members: pd.DataFrame, n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    member_ids = members["member_id"].tolist()
    rows = []
    for i in range(n):
        mid = random.choice(member_ids)
        lob = random.choice(INSURANCE_LOB)
        effective = random_date_in_window()
        term_days = random.choice([180, 365, 365, 365, 730])
        expiration = effective + dt.timedelta(days=term_days)
        coverage = round(random.uniform(15_000, 1_500_000), 2)
        deductible = round(random.uniform(250, 5_000), 2)
        premium = round(coverage * random.uniform(0.002, 0.012), 2)
        status = random.choices(
            ["ACTIVE", "EXPIRED", "LAPSED", "CANCELLED"], weights=[0.65, 0.20, 0.10, 0.05]
        )[0]
        rows.append(
            {
                "policy_id": 110000 + i,
                "member_id": mid,
                "line_of_business": lob,
                "product_code": f"{lob.upper().replace(' ', '_')}_{random.choice(['BASIC', 'COMP', 'PLUS'])}",
                "effective_date": effective,
                "expiration_date": expiration,
                "coverage_limit_cad": coverage,
                "deductible_cad": deductible,
                "annual_premium_cad": premium,
                "status": status,
                "broker_channel": random.choices(
                    ["BRANCH", "ONLINE", "BROKER_PARTNER"], weights=[0.45, 0.35, 0.20]
                )[0],
            }
        )
    return pd.DataFrame(rows)


def generate_premium_billing_renewals(policies: pd.DataFrame, n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    policy_records = policies[["policy_id", "annual_premium_cad"]].to_dict("records")
    rows = []
    for i in range(n):
        p = random.choice(policy_records)
        freq = random.choice(["MONTHLY", "QUARTERLY", "SEMI_ANNUAL", "ANNUAL"])
        divisor = {"MONTHLY": 12, "QUARTERLY": 4, "SEMI_ANNUAL": 2, "ANNUAL": 1}[freq]
        billed = round(p["annual_premium_cad"] / divisor, 2)
        billing_date = random_date_in_window()
        due = billing_date + dt.timedelta(days=21)
        late = random.random() < 0.12
        paid = 0.00 if random.random() < 0.05 else billed
        rows.append(
            {
                "billing_id": 130000 + i,
                "policy_id": p["policy_id"],
                "billing_date": billing_date,
                "due_date": due,
                "billed_amount_cad": billed,
                "paid_amount_cad": paid,
                "payment_frequency": freq,
                "payment_method": random.choice(["PAD", "CREDIT_CARD", "CHEQUE", "CASH_AT_BRANCH"]),
                "renewal_status": random.choices(
                    ["PENDING_RENEWAL", "RENEWED", "NON_RENEWED", "IN_GRACE"],
                    weights=[0.20, 0.65, 0.10, 0.05],
                )[0],
                "late_payment_flag": late,
            }
        )
    return pd.DataFrame(rows)


def generate_insurance_claims(members: pd.DataFrame, policies: pd.DataFrame, n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    # Compute age band per member to plant the senior crypto-scam cluster
    member_ages: dict[int, int] = {}
    for _, row in members.iterrows():
        if isinstance(row["date_of_birth"], (dt.date, dt.datetime)):
            dob = row["date_of_birth"]
            if isinstance(dob, dt.datetime):
                dob = dob.date()
        else:
            dob = pd.to_datetime(row["date_of_birth"]).date()
        member_ages[int(row["member_id"])] = (REFERENCE_DATE - dob).days // 365

    seniors = [mid for mid, age in member_ages.items() if age >= 65]
    policy_records = policies[["policy_id", "member_id", "line_of_business"]].to_dict("records")
    senior_policies = [p for p in policy_records if p["member_id"] in seniors]

    standard_claim_types = {
        "Auto": ["COLLISION", "THEFT", "VANDALISM", "WINDSHIELD"],
        "Home": ["FIRE", "WATER_DAMAGE", "THEFT", "WIND"],
        "Tenant": ["THEFT", "WATER_DAMAGE", "FIRE"],
        "Travel": ["MEDICAL", "TRIP_CANCEL", "LOST_BAGGAGE"],
        "Life": ["DEATH_BENEFIT"],
        "Critical Illness": ["CANCER", "STROKE", "HEART_ATTACK"],
    }

    rows = []
    # Anomaly: ~60 senior crypto-scam claims clustered Oct-Dec 2025
    crypto_quota = 60 if senior_policies else 0
    for i in range(n):
        plant_crypto = i < crypto_quota
        if plant_crypto:
            p = random.choice(senior_policies)
            claim_type = random.choice(["CRYPTO_SCAM", "CYBER_FRAUD"])
            incident = dt.date(2025, random.choice([10, 11, 12]), random.randint(1, 28))
            amount = round(random.uniform(8_000, 95_000), 2)
        else:
            p = random.choice(policy_records)
            claim_type = random.choice(standard_claim_types.get(p["line_of_business"], ["OTHER"]))
            incident = random_date_in_window()
            amount = round(random.uniform(250, 65_000), 2)

        lodged = incident + dt.timedelta(days=random.randint(0, 14))
        payout_status = random.choices(
            ["PENDING", "APPROVED", "PARTIAL", "DENIED"], weights=[0.15, 0.55, 0.15, 0.15]
        )[0]
        if payout_status in ("APPROVED", "PARTIAL"):
            payout_date = lodged + dt.timedelta(days=random.randint(7, 90))
            payout = round(amount * (1.0 if payout_status == "APPROVED" else random.uniform(0.35, 0.85)), 2)
        else:
            payout_date = None
            payout = None

        rows.append(
            {
                "claim_id": 150000 + i,
                "policy_id": p["policy_id"],
                "member_id": p["member_id"],
                "incident_date": incident,
                "claim_lodged_date": lodged,
                "payout_date": payout_date,
                "claim_type": claim_type,
                "claim_amount_cad": amount,
                "payout_amount_cad": payout,
                "payout_status": payout_status,
                "adjuster_id": f"ADJ-{random.randint(1, 18):03d}",
            }
        )
    return pd.DataFrame(rows)


def generate_all(members: pd.DataFrame) -> dict[str, pd.DataFrame]:
    policies = generate_policy_administration(members)
    billings = generate_premium_billing_renewals(policies)
    claims = generate_insurance_claims(members, policies)
    return {
        "policy_administration": policies,
        "premium_billing_renewals": billings,
        "insurance_claims": claims,
    }
