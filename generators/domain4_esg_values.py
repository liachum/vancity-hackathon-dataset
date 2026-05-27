"""Domain 4 — Values-Based Banking & ESG / Vancity-Aligned (3 tables).

Planted anomaly #4: Planet-Wise Transportation Loan campaign in 2026-Q1/Q2
delivers ~7x conversion lift on retrofit financing — visible as a spike in
planet_wise_lending_retrofits.origination_count in March/April 2026.
"""
from __future__ import annotations

import datetime as dt
import random

import numpy as np
import pandas as pd

from generators.common import (
    Column,
    REFERENCE_DATE,
    ROWS_PER_TABLE,
    SEED,
    TableSpec,
    random_date_in_window,
    reset_seed,
)


# --- Specs --------------------------------------------------------------------
SPEC_FINANCED_EMISSIONS = TableSpec(
    name="financed_emissions_ledger",
    comment="PCAF-aligned Scope 3 Category 15 financed emissions ledger covering commercial loans and real estate mortgages. One row per loan-period combination.",
    columns=[
        Column("emission_record_id", "BIGINT", "Surrogate primary key."),
        Column("loan_id", "BIGINT", "FK to personal_commercial_loans.loan_id."),
        Column("reporting_period", "STRING", "Reporting period, YYYY-QN."),
        Column("portfolio_segment", "STRING", "COMMERCIAL_LOAN or REAL_ESTATE_MORTGAGE."),
        Column("naics_code", "STRING", "NAICS industry classification."),
        Column("outstanding_amount_cad", "DECIMAL(18,2)", "Outstanding loan amount in CAD at period end."),
        Column("attribution_factor", "DECIMAL(7,4)", "PCAF attribution factor (outstanding / EVIC or property value)."),
        Column("tco2e_absolute", "DECIMAL(12,3)", "Absolute financed emissions in tCO2e."),
        Column("emission_intensity_tco2e_per_million_cad", "DECIMAL(10,3)", "Carbon intensity per million CAD lent."),
        Column("pcaf_data_quality_score", "INT", "PCAF data quality score, 1=highest quality, 5=proxy-only."),
        Column("methodology", "STRING", "Calculation methodology: PCAF_OPTION_1, PCAF_OPTION_2, PCAF_OPTION_3."),
    ],
    primary_key=["emission_record_id"],
    foreign_keys=[(["loan_id"], "personal_commercial_loans", ["loan_id"])],
)

SPEC_PLANET_WISE_RETROFITS = TableSpec(
    name="planet_wise_lending_retrofits",
    comment="Planet-Wise retrofit and clean-transportation financing. Includes home energy retrofits, EV/e-bike loans, co-op housing capital grants. GHG reduction >= 30% target.",
    columns=[
        Column("retrofit_id", "BIGINT", "Surrogate primary key."),
        Column("loan_id", "BIGINT", "FK to personal_commercial_loans.loan_id."),
        Column("member_id", "BIGINT", "FK to member_profiles.member_id."),
        Column("retrofit_type", "STRING", "HEAT_PUMP, INSULATION, WINDOWS, SOLAR, EV_PURCHASE, E_BIKE, COOP_AFFORDABLE_BUILD, COMMERCIAL_RETROFIT."),
        Column("origination_date", "DATE", "Date the retrofit loan was originated."),
        Column("financed_amount_cad", "DECIMAL(18,2)", "Amount financed for the retrofit in CAD."),
        Column("capital_grant_amount_cad", "DECIMAL(18,2)", "Vancity capital grant component in CAD (often 0)."),
        Column("projected_ghg_reduction_pct", "DECIMAL(5,2)", "Projected GHG reduction percentage (target >= 30)."),
        Column("projected_kwh_savings_annual", "INT", "Projected annual kWh savings (NULL if not applicable)."),
        Column("sqft_financed", "INT", "Square footage of building affected (NULL if not building-related)."),
        Column("campaign_code", "STRING", "Marketing campaign code (PLANET_WISE_EV_SPRING_26, HEAT_PUMP_REBATE_25, etc., NULL if organic)."),
    ],
    primary_key=["retrofit_id"],
    foreign_keys=[(["loan_id"], "personal_commercial_loans", ["loan_id"])],
)

SPEC_COMMUNITY_IMPACT = TableSpec(
    name="community_impact_reconciliation",
    comment="Community Impact Deposit and Shared Success program allocations. Funds flow to Indigenous-led businesses, affordable housing, co-ops, and member profit-share.",
    columns=[
        Column("allocation_id", "BIGINT", "Surrogate primary key."),
        Column("member_id", "BIGINT", "FK to member_profiles.member_id (NULL for org-level allocations)."),
        Column("allocation_date", "DATE", "Date the allocation was approved."),
        Column("program", "STRING", "COMMUNITY_IMPACT_DEPOSIT, SHARED_SUCCESS_PROFIT_SHARE, INDIGENOUS_PARTNERSHIP, AFFORDABLE_HOUSING_GRANT, COOP_CAPITAL_GRANT."),
        Column("recipient_category", "STRING", "INDIGENOUS_BUSINESS, AFFORDABLE_HOUSING_PROVIDER, COOP, MEMBER_PROFIT_SHARE, COMMUNITY_ORG."),
        Column("amount_cad", "DECIMAL(18,2)", "Amount allocated in CAD."),
        Column("reporting_period", "STRING", "Reporting period, YYYY-QN."),
        Column("region", "STRING", "BC region: GREATER_VANCOUVER, VANCOUVER_ISLAND, FRASER_VALLEY, NORTHERN_BC, INTERIOR_BC."),
        Column("project_description", "STRING", "Short description of the funded project."),
        Column("status", "STRING", "APPROVED, DISBURSED, RECONCILED."),
    ],
    primary_key=["allocation_id"],
    foreign_keys=[],
)

SPECS = [SPEC_FINANCED_EMISSIONS, SPEC_PLANET_WISE_RETROFITS, SPEC_COMMUNITY_IMPACT]


# --- Generators ---------------------------------------------------------------
NAICS_BY_SEGMENT = {
    "COMMERCIAL_LOAN": ["236220", "311111", "445110", "541330", "722511"],
    "REAL_ESTATE_MORTGAGE": ["531110", "531120", "531190"],
}


def generate_financed_emissions(loans: pd.DataFrame, n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    eligible = loans[loans["product_name"].isin(
        ["Affordable Housing Mortgage", "Indigenous Business Loan", "Co-op Capital Loan",
         "Planet-Wise Home Retrofit Loan", "Planet-Wise Transportation Loan"]
    )][["loan_id"]].to_dict("records")
    if not eligible:
        eligible = loans[["loan_id"]].to_dict("records")
    quarters = ["2025-Q3", "2025-Q4", "2026-Q1", "2026-Q2"]
    rows = []
    for i in range(n):
        l = random.choice(eligible)
        segment = random.choice(["COMMERCIAL_LOAN", "REAL_ESTATE_MORTGAGE"])
        outstanding = round(random.uniform(50_000, 1_800_000), 2)
        attribution = round(random.uniform(0.1, 0.95), 4)
        intensity = round(random.uniform(2.5, 320.0), 3)
        tco2e = round(outstanding / 1_000_000 * intensity * attribution, 3)
        rows.append(
            {
                "emission_record_id": 950000 + i,
                "loan_id": l["loan_id"],
                "reporting_period": random.choice(quarters),
                "portfolio_segment": segment,
                "naics_code": random.choice(NAICS_BY_SEGMENT[segment]),
                "outstanding_amount_cad": outstanding,
                "attribution_factor": attribution,
                "tco2e_absolute": tco2e,
                "emission_intensity_tco2e_per_million_cad": intensity,
                "pcaf_data_quality_score": random.choices([1, 2, 3, 4, 5], weights=[0.10, 0.25, 0.35, 0.20, 0.10])[0],
                "methodology": random.choice(["PCAF_OPTION_1", "PCAF_OPTION_2", "PCAF_OPTION_3"]),
            }
        )
    return pd.DataFrame(rows)


def generate_planet_wise_retrofits(loans: pd.DataFrame, n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    eligible = loans[loans["product_name"].isin(
        ["Planet-Wise Home Retrofit Loan", "Planet-Wise Transportation Loan", "Co-op Capital Loan"]
    )][["loan_id", "member_id"]].to_dict("records")
    if not eligible:
        eligible = loans[["loan_id", "member_id"]].to_dict("records")

    retrofit_types = ["HEAT_PUMP", "INSULATION", "WINDOWS", "SOLAR", "EV_PURCHASE", "E_BIKE",
                      "COOP_AFFORDABLE_BUILD", "COMMERCIAL_RETROFIT"]

    rows = []
    # Anomaly #4: ~7x conversion lift on PLANET_WISE_EV_SPRING_26 in Mar/Apr 2026
    campaign_quota = 70  # ~14% of rows
    for i in range(n):
        l = random.choice(eligible)
        in_campaign = i < campaign_quota
        if in_campaign:
            rtype = "EV_PURCHASE"
            orig = dt.date(2026, random.choice([3, 4]), random.randint(1, 28))
            campaign = "PLANET_WISE_EV_SPRING_26"
            financed = round(random.uniform(18_000, 65_000), 2)
            ghg = round(random.uniform(35, 95), 2)
            kwh = None
            sqft = None
            grant = round(random.uniform(0, 2_000), 2)
        else:
            rtype = random.choice(retrofit_types)
            orig = random_date_in_window()
            campaign = random.choices(
                ["HEAT_PUMP_REBATE_25", "INSULATION_FALL_25", None, None],
                weights=[0.15, 0.10, 0.50, 0.25],
            )[0]
            financed = round(random.uniform(3_500, 480_000), 2)
            ghg = round(random.uniform(30, 95), 2)
            kwh = random.choice([None, random.randint(1_200, 38_000)])
            sqft = random.choice([None, random.randint(450, 5_200)])
            grant = round(random.uniform(0, 6_000), 2)

        rows.append(
            {
                "retrofit_id": 970000 + i,
                "loan_id": l["loan_id"],
                "member_id": l["member_id"],
                "retrofit_type": rtype,
                "origination_date": orig,
                "financed_amount_cad": financed,
                "capital_grant_amount_cad": grant,
                "projected_ghg_reduction_pct": ghg,
                "projected_kwh_savings_annual": kwh,
                "sqft_financed": sqft,
                "campaign_code": campaign,
            }
        )
    return pd.DataFrame(rows)


def generate_community_impact(members: pd.DataFrame, n: int = ROWS_PER_TABLE) -> pd.DataFrame:
    reset_seed()
    member_ids = members["member_id"].tolist()
    quarters = ["2025-Q3", "2025-Q4", "2026-Q1", "2026-Q2"]
    programs = [
        "COMMUNITY_IMPACT_DEPOSIT",
        "SHARED_SUCCESS_PROFIT_SHARE",
        "INDIGENOUS_PARTNERSHIP",
        "AFFORDABLE_HOUSING_GRANT",
        "COOP_CAPITAL_GRANT",
    ]
    category_for_program = {
        "COMMUNITY_IMPACT_DEPOSIT": "COMMUNITY_ORG",
        "SHARED_SUCCESS_PROFIT_SHARE": "MEMBER_PROFIT_SHARE",
        "INDIGENOUS_PARTNERSHIP": "INDIGENOUS_BUSINESS",
        "AFFORDABLE_HOUSING_GRANT": "AFFORDABLE_HOUSING_PROVIDER",
        "COOP_CAPITAL_GRANT": "COOP",
    }
    regions = ["GREATER_VANCOUVER", "VANCOUVER_ISLAND", "FRASER_VALLEY", "NORTHERN_BC", "INTERIOR_BC"]
    descriptions = [
        "Solar install on co-op housing roof",
        "Indigenous-led food sovereignty project",
        "Heat-pump retrofit fund for renters",
        "Vancouver Island cooperative grocery startup",
        "Affordable rental construction grant",
        "Squamish Nation tech upskilling partnership",
        "Cormorant Island ferry-dependent business support",
        "Profit-share rebate to qualifying members",
        "Community Land Trust capital injection",
        "Member dividend allocation",
    ]
    rows = []
    for i in range(n):
        program = random.choice(programs)
        mid = random.choice(member_ids) if program == "SHARED_SUCCESS_PROFIT_SHARE" else (
            random.choice(member_ids) if random.random() < 0.45 else None
        )
        rows.append(
            {
                "allocation_id": 990000 + i,
                "member_id": mid,
                "allocation_date": random_date_in_window(),
                "program": program,
                "recipient_category": category_for_program[program],
                "amount_cad": round(random.uniform(150, 850_000), 2),
                "reporting_period": random.choice(quarters),
                "region": random.choice(regions),
                "project_description": random.choice(descriptions),
                "status": random.choices(["APPROVED", "DISBURSED", "RECONCILED"], weights=[0.20, 0.50, 0.30])[0],
            }
        )
    return pd.DataFrame(rows)


def generate_all(members: pd.DataFrame, loans: pd.DataFrame) -> dict[str, pd.DataFrame]:
    emissions = generate_financed_emissions(loans)
    retrofits = generate_planet_wise_retrofits(loans)
    community = generate_community_impact(members)
    return {
        "financed_emissions_ledger": emissions,
        "planet_wise_lending_retrofits": retrofits,
        "community_impact_reconciliation": community,
    }
