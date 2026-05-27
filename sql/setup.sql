-- ----------------------------------------------------------------------------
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


-- ============================================================================
-- 1. CREATE TABLES
-- ============================================================================

-- ------------------------------------------------------------------------
-- DOMAIN 1 — CRM / MEMBER 360 & LENDING
-- ------------------------------------------------------------------------

CREATE OR REPLACE TABLE ${X}.member_profiles (
  member_id BIGINT COMMENT 'Surrogate primary key for the member.',
  first_name STRING COMMENT 'Synthetic first name (Faker en_CA).',
  last_name STRING COMMENT 'Synthetic last name (Faker en_CA).',
  date_of_birth DATE COMMENT 'Date of birth used to derive age band.',
  age_band STRING COMMENT 'Bucketed age band: <25, 25-34, 35-49, 50-64, 65+.',
  segment STRING COMMENT 'BC member segment (8 values). Drives product propensity.',
  home_branch_id STRING COMMENT 'Foreign-key-like reference to branches.branch_id (denormalized).',
  home_postal_code STRING COMMENT 'Three-character BC FSA (postal code prefix).',
  city STRING COMMENT 'Branch service city.',
  province STRING COMMENT 'Always ''BC'' for Vancity-flavored dataset.',
  member_since DATE COMMENT 'Date the member joined Vancity (within rolling 12-month window).',
  active_flag BOOLEAN COMMENT 'True if member is currently active. Note: branch closure cluster in V5T June 2025.',
  churn_date DATE COMMENT 'Date member became inactive, NULL if active. Planted anomaly: V5T cluster in 2025-06.',
  email_opt_in BOOLEAN COMMENT 'Marketing email consent.',
  risk_tier STRING COMMENT 'Internal risk tier: LOW, MEDIUM, HIGH.'
) USING DELTA COMMENT 'Core member registry. One row per member with demographics, segmentation, and risk indicators. Public-derivable BC segments only; no real PII.';

CREATE OR REPLACE TABLE ${X}.personal_commercial_loans (
  loan_id BIGINT COMMENT 'Surrogate primary key for the loan.',
  member_id BIGINT COMMENT 'FK to member_profiles.member_id.',
  loan_type STRING COMMENT 'Personal or Commercial.',
  product_name STRING COMMENT 'Marketed product name (see Vancity product family).',
  origination_date DATE COMMENT 'Date the loan was originated. Concentration in 2025-Q3 (rate-cut driven).',
  principal_amount_cad DECIMAL(18,2) COMMENT 'Original principal in CAD.',
  outstanding_balance_cad DECIMAL(18,2) COMMENT 'Current outstanding balance in CAD.',
  interest_rate_pct DECIMAL(5,3) COMMENT 'Annual interest rate as a percentage.',
  term_months INT COMMENT 'Loan term length in months.',
  status STRING COMMENT 'ACTIVE, PAID_OFF, DEFAULTED, RESTRUCTURED.',
  branch_id STRING COMMENT 'Originating branch_id.'
) USING DELTA COMMENT 'Loan originations across Personal and Commercial portfolios. Includes Vancity values-based products (Planet-Wise, Fair & Fast, Indigenous Business, Co-op Capital).';

CREATE OR REPLACE TABLE ${X}.credit_adjudication_logs (
  adjudication_id BIGINT COMMENT 'Surrogate primary key.',
  member_id BIGINT COMMENT 'FK to member_profiles.member_id.',
  loan_id BIGINT COMMENT 'FK to personal_commercial_loans.loan_id.',
  decision_ts TIMESTAMP COMMENT 'Timestamp the adjudication decision was rendered.',
  credit_score INT COMMENT 'Beacon/Equifax-style credit score 300-900.',
  debt_to_income_ratio DECIMAL(5,2) COMMENT 'DTI as a ratio (0.42 = 42%).',
  loan_to_value_ratio DECIMAL(5,2) COMMENT 'LTV for secured products, NULL for unsecured.',
  decision STRING COMMENT 'APPROVE, DECLINE, REFER, COUNTEROFFER.',
  decision_reason_code STRING COMMENT 'Standardized rationale code (e.g., DTI_TOO_HIGH).',
  adjudicator STRING COMMENT 'AUTO_RULES, UNDERWRITER_L1, UNDERWRITER_L2.'
) USING DELTA COMMENT 'Credit adjudication decisions. One row per loan application decision with score, DTI, and decision rationale.';

CREATE OR REPLACE TABLE ${X}.collections_delinquency (
  collection_id BIGINT COMMENT 'Surrogate primary key.',
  loan_id BIGINT COMMENT 'FK to personal_commercial_loans.loan_id.',
  member_id BIGINT COMMENT 'FK to member_profiles.member_id.',
  first_delinquent_date DATE COMMENT 'Date the loan first became delinquent.',
  days_past_due INT COMMENT 'Current DPD bucket value.',
  delinquent_amount_cad DECIMAL(18,2) COMMENT 'Total amount past due in CAD.',
  penalty_fees_cad DECIMAL(18,2) COMMENT 'Late fees + NSF fees accumulated.',
  workout_status STRING COMMENT 'ACTIVE, IN_HARDSHIP_PLAN, SETTLED, WRITTEN_OFF.',
  last_contact_date DATE COMMENT 'Date of last collections outreach.',
  hardship_program_flag BOOLEAN COMMENT 'True if enrolled in Vancity hardship/forbearance.'
) USING DELTA COMMENT 'Delinquency and collections records for loans that have entered arrears.';

CREATE OR REPLACE TABLE ${X}.mortgage_servicing (
  mortgage_id BIGINT COMMENT 'Surrogate primary key.',
  loan_id BIGINT COMMENT 'FK to personal_commercial_loans.loan_id (loan_type=''Personal'' or ''Commercial'' for mortgage products).',
  member_id BIGINT COMMENT 'FK to member_profiles.member_id.',
  property_postal_code STRING COMMENT 'Three-character BC FSA of the property.',
  property_type STRING COMMENT 'DETACHED, TOWNHOUSE, CONDO, COOP, MULTI_UNIT.',
  appraised_value_cad DECIMAL(18,2) COMMENT 'Most recent appraised value.',
  escrow_balance_cad DECIMAL(18,2) COMMENT 'Current escrow balance (taxes + insurance).',
  principal_paid_ytd_cad DECIMAL(18,2) COMMENT 'Principal repaid in the current year.',
  interest_paid_ytd_cad DECIMAL(18,2) COMMENT 'Interest paid in the current year.',
  next_payment_date DATE COMMENT 'Date the next mortgage payment is due.',
  insurance_provider STRING COMMENT 'CMHC, GENWORTH, CANADA_GUARANTY, NONE (LTV<=80).'
) USING DELTA COMMENT 'Mortgage servicing records for Affordable Housing and Co-op mortgages. Tracks property valuations, escrow, and amortization split.';

-- ------------------------------------------------------------------------
-- DOMAIN 2 — CORPORATE OPS / FINANCE / HR
-- ------------------------------------------------------------------------

CREATE OR REPLACE TABLE ${X}.general_ledger (
  journal_entry_id BIGINT COMMENT 'Surrogate primary key for the journal entry leg.',
  journal_batch_id STRING COMMENT 'Batch identifier grouping balanced debit/credit legs.',
  posting_date DATE COMMENT 'Date the entry was posted to the ledger.',
  fiscal_period STRING COMMENT 'Fiscal period in YYYY-MM format.',
  account_number STRING COMMENT 'Chart of accounts account number.',
  account_name STRING COMMENT 'Account display name.',
  account_type STRING COMMENT 'ASSET, LIABILITY, EQUITY, REVENUE, EXPENSE.',
  debit_amount_cad DECIMAL(18,2) COMMENT 'Debit amount in CAD. Zero if this leg is a credit.',
  credit_amount_cad DECIMAL(18,2) COMMENT 'Credit amount in CAD. Zero if this leg is a debit.',
  description STRING COMMENT 'Free-text description of the entry.',
  department STRING COMMENT 'Posting department.'
) USING DELTA COMMENT 'Journal entries posted to the general ledger. Debits and credits are balanced within each journal_entry_id. Anomaly: deposit growth (acct 2100) accelerates in 2025-Q4/2026-Q1.';

CREATE OR REPLACE TABLE ${X}.accounts_payable_receivable (
  invoice_id BIGINT COMMENT 'Surrogate primary key.',
  direction STRING COMMENT 'AP (we owe vendor) or AR (counterparty owes us).',
  counterparty_name STRING COMMENT 'Vendor or commercial-member counterparty name.',
  counterparty_type STRING COMMENT 'VENDOR, COMMERCIAL_MEMBER, REGULATOR.',
  invoice_date DATE COMMENT 'Date the invoice was issued.',
  due_date DATE COMMENT 'Date payment is due (Net 30/60/90).',
  amount_cad DECIMAL(18,2) COMMENT 'Invoice amount in CAD.',
  payment_terms STRING COMMENT 'NET_30, NET_60, NET_90, DUE_ON_RECEIPT.',
  status STRING COMMENT 'OPEN, PAID, OVERDUE, DISPUTED, WRITTEN_OFF.',
  aging_bucket STRING COMMENT 'CURRENT, 1-30, 31-60, 61-90, 90+.',
  department STRING COMMENT 'Owning department.'
) USING DELTA COMMENT 'Mixed AP (vendor invoices owed) and AR (member billings owed to Vancity) records. Use direction column to filter.';

CREATE OR REPLACE TABLE ${X}.performance_management (
  review_id BIGINT COMMENT 'Surrogate primary key for the review record.',
  employee_id BIGINT COMMENT 'Anonymized employee surrogate.',
  manager_employee_id BIGINT COMMENT 'Self-reference: employee_id of the manager.',
  department STRING COMMENT 'Department.',
  review_period STRING COMMENT 'Period reviewed, YYYY-QN.',
  review_date DATE COMMENT 'Date the review was conducted.',
  goals_completion_pct DECIMAL(5,2) COMMENT 'Percent of quarterly goals completed.',
  manager_rating STRING COMMENT 'EXCEEDS, MEETS, PARTIAL, BELOW.',
  self_rating STRING COMMENT 'EXCEEDS, MEETS, PARTIAL, BELOW.',
  promotion_recommendation BOOLEAN COMMENT 'Manager-flagged for promotion this cycle.',
  comp_band STRING COMMENT 'Compensation band: P1-P6 individual contributor or M1-M5 management.'
) USING DELTA COMMENT 'Quarterly performance reviews. Each row is one review for one employee in one quarter. manager_employee_id self-references this table.';

CREATE OR REPLACE TABLE ${X}.employee_engagement_surveys (
  survey_response_id BIGINT COMMENT 'Surrogate primary key for this individual response.',
  employee_id BIGINT COMMENT 'Anonymized employee surrogate. Joinable to performance_management.employee_id (not a UC FK because employee_id is non-unique in performance_management).',
  department STRING COMMENT 'Department the employee belongs to.',
  survey_quarter STRING COMMENT 'Quarter the survey was administered, YYYY-QN.',
  response_date DATE COMMENT 'Date the response was submitted.',
  engagement_score INT COMMENT '1-5 Likert overall engagement.',
  manager_score INT COMMENT '1-5 Likert: confidence in direct manager.',
  mission_alignment_score INT COMMENT '1-5 Likert: alignment to Make Good Money mission.',
  enps INT COMMENT 'Employee NPS, range -100 to 100.',
  tenure_years DECIMAL(4,1) COMMENT 'Years employed at Vancity.',
  remote_flag BOOLEAN COMMENT 'True if employee primarily works remote/hybrid.'
) USING DELTA COMMENT 'Anonymized quarterly engagement-survey responses. employee_id is a stable surrogate that joins to performance_management; no real employee PII.';

-- ------------------------------------------------------------------------
-- DOMAIN 3 — INSURANCE UNDERWRITING & CLAIMS
-- ------------------------------------------------------------------------

CREATE OR REPLACE TABLE ${X}.policy_administration (
  policy_id BIGINT COMMENT 'Surrogate primary key.',
  member_id BIGINT COMMENT 'FK to member_profiles.member_id.',
  line_of_business STRING COMMENT 'Auto, Home, Tenant, Travel, Life, Critical Illness.',
  product_code STRING COMMENT 'Internal product code (e.g., AUTO_BASIC, HOME_COMP).',
  effective_date DATE COMMENT 'Policy effective date (coverage start).',
  expiration_date DATE COMMENT 'Policy expiration date (coverage end).',
  coverage_limit_cad DECIMAL(18,2) COMMENT 'Maximum coverage in CAD.',
  deductible_cad DECIMAL(18,2) COMMENT 'Deductible amount in CAD.',
  annual_premium_cad DECIMAL(18,2) COMMENT 'Annual premium in CAD.',
  status STRING COMMENT 'ACTIVE, EXPIRED, LAPSED, CANCELLED.',
  broker_channel STRING COMMENT 'BRANCH, ONLINE, BROKER_PARTNER.'
) USING DELTA COMMENT 'Insurance policy lifecycle records. One row per active or expired policy.';

CREATE OR REPLACE TABLE ${X}.premium_billing_renewals (
  billing_id BIGINT COMMENT 'Surrogate primary key.',
  policy_id BIGINT COMMENT 'FK to policy_administration.policy_id.',
  billing_date DATE COMMENT 'Date the invoice was generated.',
  due_date DATE COMMENT 'Date the payment is due.',
  billed_amount_cad DECIMAL(18,2) COMMENT 'Amount billed in CAD.',
  paid_amount_cad DECIMAL(18,2) COMMENT 'Amount paid in CAD (0 if unpaid).',
  payment_frequency STRING COMMENT 'MONTHLY, QUARTERLY, SEMI_ANNUAL, ANNUAL.',
  payment_method STRING COMMENT 'PAD, CREDIT_CARD, CHEQUE, CASH_AT_BRANCH.',
  renewal_status STRING COMMENT 'PENDING_RENEWAL, RENEWED, NON_RENEWED, IN_GRACE.',
  late_payment_flag BOOLEAN COMMENT 'True if payment received after due_date.'
) USING DELTA COMMENT 'Premium billing and renewal pipeline. One row per billing event for a policy (monthly/quarterly/annual).';

CREATE OR REPLACE TABLE ${X}.insurance_claims (
  claim_id BIGINT COMMENT 'Surrogate primary key.',
  policy_id BIGINT COMMENT 'FK to policy_administration.policy_id.',
  member_id BIGINT COMMENT 'FK to member_profiles.member_id.',
  incident_date DATE COMMENT 'Date the insured incident occurred.',
  claim_lodged_date DATE COMMENT 'Date the claim was lodged. >= incident_date.',
  payout_date DATE COMMENT 'Date the payout was made, NULL if not yet paid.',
  claim_type STRING COMMENT 'Specific claim subtype (e.g., COLLISION, THEFT, CYBER_FRAUD, CRYPTO_SCAM).',
  claim_amount_cad DECIMAL(18,2) COMMENT 'Claimed amount in CAD.',
  payout_amount_cad DECIMAL(18,2) COMMENT 'Actual payout in CAD, NULL if denied/pending.',
  payout_status STRING COMMENT 'PENDING, APPROVED, PARTIAL, DENIED.',
  adjuster_id STRING COMMENT 'Anonymized adjuster code.'
) USING DELTA COMMENT 'Insurance claim records. incident_date <= claim_lodged_date <= payout_date. Anomaly: cyber-fraud / crypto-scam cluster among 65+ members in Q4 2025.';

-- ------------------------------------------------------------------------
-- DOMAIN 4 — VALUES-BASED BANKING / ESG
-- ------------------------------------------------------------------------

CREATE OR REPLACE TABLE ${X}.financed_emissions_ledger (
  emission_record_id BIGINT COMMENT 'Surrogate primary key.',
  loan_id BIGINT COMMENT 'FK to personal_commercial_loans.loan_id.',
  reporting_period STRING COMMENT 'Reporting period, YYYY-QN.',
  portfolio_segment STRING COMMENT 'COMMERCIAL_LOAN or REAL_ESTATE_MORTGAGE.',
  naics_code STRING COMMENT 'NAICS industry classification.',
  outstanding_amount_cad DECIMAL(18,2) COMMENT 'Outstanding loan amount in CAD at period end.',
  attribution_factor DECIMAL(7,4) COMMENT 'PCAF attribution factor (outstanding / EVIC or property value).',
  tco2e_absolute DECIMAL(12,3) COMMENT 'Absolute financed emissions in tCO2e.',
  emission_intensity_tco2e_per_million_cad DECIMAL(10,3) COMMENT 'Carbon intensity per million CAD lent.',
  pcaf_data_quality_score INT COMMENT 'PCAF data quality score, 1=highest quality, 5=proxy-only.',
  methodology STRING COMMENT 'Calculation methodology: PCAF_OPTION_1, PCAF_OPTION_2, PCAF_OPTION_3.'
) USING DELTA COMMENT 'PCAF-aligned Scope 3 Category 15 financed emissions ledger covering commercial loans and real estate mortgages. One row per loan-period combination.';

CREATE OR REPLACE TABLE ${X}.planet_wise_lending_retrofits (
  retrofit_id BIGINT COMMENT 'Surrogate primary key.',
  loan_id BIGINT COMMENT 'FK to personal_commercial_loans.loan_id.',
  member_id BIGINT COMMENT 'FK to member_profiles.member_id.',
  retrofit_type STRING COMMENT 'HEAT_PUMP, INSULATION, WINDOWS, SOLAR, EV_PURCHASE, E_BIKE, COOP_AFFORDABLE_BUILD, COMMERCIAL_RETROFIT.',
  origination_date DATE COMMENT 'Date the retrofit loan was originated.',
  financed_amount_cad DECIMAL(18,2) COMMENT 'Amount financed for the retrofit in CAD.',
  capital_grant_amount_cad DECIMAL(18,2) COMMENT 'Vancity capital grant component in CAD (often 0).',
  projected_ghg_reduction_pct DECIMAL(5,2) COMMENT 'Projected GHG reduction percentage (target >= 30).',
  projected_kwh_savings_annual INT COMMENT 'Projected annual kWh savings (NULL if not applicable).',
  sqft_financed INT COMMENT 'Square footage of building affected (NULL if not building-related).',
  campaign_code STRING COMMENT 'Marketing campaign code (PLANET_WISE_EV_SPRING_26, HEAT_PUMP_REBATE_25, etc., NULL if organic).'
) USING DELTA COMMENT 'Planet-Wise retrofit and clean-transportation financing. Includes home energy retrofits, EV/e-bike loans, co-op housing capital grants. GHG reduction >= 30% target.';

CREATE OR REPLACE TABLE ${X}.community_impact_reconciliation (
  allocation_id BIGINT COMMENT 'Surrogate primary key.',
  member_id BIGINT COMMENT 'FK to member_profiles.member_id (NULL for org-level allocations).',
  allocation_date DATE COMMENT 'Date the allocation was approved.',
  program STRING COMMENT 'COMMUNITY_IMPACT_DEPOSIT, SHARED_SUCCESS_PROFIT_SHARE, INDIGENOUS_PARTNERSHIP, AFFORDABLE_HOUSING_GRANT, COOP_CAPITAL_GRANT.',
  recipient_category STRING COMMENT 'INDIGENOUS_BUSINESS, AFFORDABLE_HOUSING_PROVIDER, COOP, MEMBER_PROFIT_SHARE, COMMUNITY_ORG.',
  amount_cad DECIMAL(18,2) COMMENT 'Amount allocated in CAD.',
  reporting_period STRING COMMENT 'Reporting period, YYYY-QN.',
  region STRING COMMENT 'BC region: GREATER_VANCOUVER, VANCOUVER_ISLAND, FRASER_VALLEY, NORTHERN_BC, INTERIOR_BC.',
  project_description STRING COMMENT 'Short description of the funded project.',
  status STRING COMMENT 'APPROVED, DISBURSED, RECONCILED.'
) USING DELTA COMMENT 'Community Impact Deposit and Shared Success program allocations. Funds flow to Indigenous-led businesses, affordable housing, co-ops, and member profit-share.';


-- ============================================================================
-- 2. PRIMARY KEY + FOREIGN KEY CONSTRAINTS (Unity Catalog informational)
-- ============================================================================

ALTER TABLE ${X}.member_profiles ADD CONSTRAINT pk_member_profiles PRIMARY KEY (member_id);
ALTER TABLE ${X}.personal_commercial_loans ADD CONSTRAINT pk_personal_commercial_loans PRIMARY KEY (loan_id);
ALTER TABLE ${X}.credit_adjudication_logs ADD CONSTRAINT pk_credit_adjudication_logs PRIMARY KEY (adjudication_id);
ALTER TABLE ${X}.collections_delinquency ADD CONSTRAINT pk_collections_delinquency PRIMARY KEY (collection_id);
ALTER TABLE ${X}.mortgage_servicing ADD CONSTRAINT pk_mortgage_servicing PRIMARY KEY (mortgage_id);
ALTER TABLE ${X}.general_ledger ADD CONSTRAINT pk_general_ledger PRIMARY KEY (journal_entry_id);
ALTER TABLE ${X}.accounts_payable_receivable ADD CONSTRAINT pk_accounts_payable_receivable PRIMARY KEY (invoice_id);
ALTER TABLE ${X}.performance_management ADD CONSTRAINT pk_performance_management PRIMARY KEY (review_id);
ALTER TABLE ${X}.employee_engagement_surveys ADD CONSTRAINT pk_employee_engagement_surveys PRIMARY KEY (survey_response_id);
ALTER TABLE ${X}.policy_administration ADD CONSTRAINT pk_policy_administration PRIMARY KEY (policy_id);
ALTER TABLE ${X}.premium_billing_renewals ADD CONSTRAINT pk_premium_billing_renewals PRIMARY KEY (billing_id);
ALTER TABLE ${X}.insurance_claims ADD CONSTRAINT pk_insurance_claims PRIMARY KEY (claim_id);
ALTER TABLE ${X}.financed_emissions_ledger ADD CONSTRAINT pk_financed_emissions_ledger PRIMARY KEY (emission_record_id);
ALTER TABLE ${X}.planet_wise_lending_retrofits ADD CONSTRAINT pk_planet_wise_lending_retrofits PRIMARY KEY (retrofit_id);
ALTER TABLE ${X}.community_impact_reconciliation ADD CONSTRAINT pk_community_impact_reconciliation PRIMARY KEY (allocation_id);

ALTER TABLE ${X}.personal_commercial_loans ADD CONSTRAINT fk_personal_commercial_loans_1 FOREIGN KEY (member_id) REFERENCES ${X}.member_profiles (member_id);
ALTER TABLE ${X}.credit_adjudication_logs ADD CONSTRAINT fk_credit_adjudication_logs_1 FOREIGN KEY (member_id) REFERENCES ${X}.member_profiles (member_id);
ALTER TABLE ${X}.credit_adjudication_logs ADD CONSTRAINT fk_credit_adjudication_logs_2 FOREIGN KEY (loan_id) REFERENCES ${X}.personal_commercial_loans (loan_id);
ALTER TABLE ${X}.collections_delinquency ADD CONSTRAINT fk_collections_delinquency_1 FOREIGN KEY (loan_id) REFERENCES ${X}.personal_commercial_loans (loan_id);
ALTER TABLE ${X}.collections_delinquency ADD CONSTRAINT fk_collections_delinquency_2 FOREIGN KEY (member_id) REFERENCES ${X}.member_profiles (member_id);
ALTER TABLE ${X}.mortgage_servicing ADD CONSTRAINT fk_mortgage_servicing_1 FOREIGN KEY (loan_id) REFERENCES ${X}.personal_commercial_loans (loan_id);
ALTER TABLE ${X}.mortgage_servicing ADD CONSTRAINT fk_mortgage_servicing_2 FOREIGN KEY (member_id) REFERENCES ${X}.member_profiles (member_id);
ALTER TABLE ${X}.policy_administration ADD CONSTRAINT fk_policy_administration_1 FOREIGN KEY (member_id) REFERENCES ${X}.member_profiles (member_id);
ALTER TABLE ${X}.premium_billing_renewals ADD CONSTRAINT fk_premium_billing_renewals_1 FOREIGN KEY (policy_id) REFERENCES ${X}.policy_administration (policy_id);
ALTER TABLE ${X}.insurance_claims ADD CONSTRAINT fk_insurance_claims_1 FOREIGN KEY (policy_id) REFERENCES ${X}.policy_administration (policy_id);
ALTER TABLE ${X}.insurance_claims ADD CONSTRAINT fk_insurance_claims_2 FOREIGN KEY (member_id) REFERENCES ${X}.member_profiles (member_id);
ALTER TABLE ${X}.financed_emissions_ledger ADD CONSTRAINT fk_financed_emissions_ledger_1 FOREIGN KEY (loan_id) REFERENCES ${X}.personal_commercial_loans (loan_id);
ALTER TABLE ${X}.planet_wise_lending_retrofits ADD CONSTRAINT fk_planet_wise_lending_retrofits_1 FOREIGN KEY (loan_id) REFERENCES ${X}.personal_commercial_loans (loan_id);

-- ============================================================================
-- 3. COPY INTO — load CSVs from a Unity Catalog volume
--    Substitute ${X_VOLUME} with the catalog.schema.volume path where you
--    uploaded the data/csv files (e.g. my_catalog.my_schema.hackathon_files).
-- ============================================================================

COPY INTO ${X}.member_profiles
FROM '/Volumes/${X_VOLUME}/csv/member_profiles.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.personal_commercial_loans
FROM '/Volumes/${X_VOLUME}/csv/personal_commercial_loans.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.credit_adjudication_logs
FROM '/Volumes/${X_VOLUME}/csv/credit_adjudication_logs.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.collections_delinquency
FROM '/Volumes/${X_VOLUME}/csv/collections_delinquency.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.mortgage_servicing
FROM '/Volumes/${X_VOLUME}/csv/mortgage_servicing.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.general_ledger
FROM '/Volumes/${X_VOLUME}/csv/general_ledger.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.accounts_payable_receivable
FROM '/Volumes/${X_VOLUME}/csv/accounts_payable_receivable.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.performance_management
FROM '/Volumes/${X_VOLUME}/csv/performance_management.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.employee_engagement_surveys
FROM '/Volumes/${X_VOLUME}/csv/employee_engagement_surveys.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.policy_administration
FROM '/Volumes/${X_VOLUME}/csv/policy_administration.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.premium_billing_renewals
FROM '/Volumes/${X_VOLUME}/csv/premium_billing_renewals.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.insurance_claims
FROM '/Volumes/${X_VOLUME}/csv/insurance_claims.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.financed_emissions_ledger
FROM '/Volumes/${X_VOLUME}/csv/financed_emissions_ledger.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.planet_wise_lending_retrofits
FROM '/Volumes/${X_VOLUME}/csv/planet_wise_lending_retrofits.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.community_impact_reconciliation
FROM '/Volumes/${X_VOLUME}/csv/community_impact_reconciliation.csv'
FILEFORMAT = CSV
FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
COPY_OPTIONS ('mergeSchema' = 'false');


-- ============================================================================
-- 4. (Alternative) COPY INTO — Parquet variants preserve typed columns
-- ============================================================================

COPY INTO ${X}.member_profiles
FROM '/Volumes/${X_VOLUME}/parquet/member_profiles.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.personal_commercial_loans
FROM '/Volumes/${X_VOLUME}/parquet/personal_commercial_loans.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.credit_adjudication_logs
FROM '/Volumes/${X_VOLUME}/parquet/credit_adjudication_logs.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.collections_delinquency
FROM '/Volumes/${X_VOLUME}/parquet/collections_delinquency.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.mortgage_servicing
FROM '/Volumes/${X_VOLUME}/parquet/mortgage_servicing.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.general_ledger
FROM '/Volumes/${X_VOLUME}/parquet/general_ledger.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.accounts_payable_receivable
FROM '/Volumes/${X_VOLUME}/parquet/accounts_payable_receivable.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.performance_management
FROM '/Volumes/${X_VOLUME}/parquet/performance_management.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.employee_engagement_surveys
FROM '/Volumes/${X_VOLUME}/parquet/employee_engagement_surveys.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.policy_administration
FROM '/Volumes/${X_VOLUME}/parquet/policy_administration.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.premium_billing_renewals
FROM '/Volumes/${X_VOLUME}/parquet/premium_billing_renewals.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.insurance_claims
FROM '/Volumes/${X_VOLUME}/parquet/insurance_claims.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.financed_emissions_ledger
FROM '/Volumes/${X_VOLUME}/parquet/financed_emissions_ledger.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.planet_wise_lending_retrofits
FROM '/Volumes/${X_VOLUME}/parquet/planet_wise_lending_retrofits.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

COPY INTO ${X}.community_impact_reconciliation
FROM '/Volumes/${X_VOLUME}/parquet/community_impact_reconciliation.parquet'
FILEFORMAT = PARQUET
COPY_OPTIONS ('mergeSchema' = 'false');

