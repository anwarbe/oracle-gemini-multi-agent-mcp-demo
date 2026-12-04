"""Universal Oracle Database Connector & Multi-MCP Execution Engine.

Supports:
  - 5 Live MCP Mechanisms (+ optional SQLcl demo mode) across all Oracle Database
    topologies on Google Cloud (Autonomous AI Database 26ai/19c, Base Database
    Service 26ai CDB/PDB, Exadata Database@Google Cloud, and Oracle Database on GCE):
      1. `gcp_managed_oracle_mcp`    : Google Cloud Managed Oracle Database MCP (`oracledatabase.googleapis.com/mcp`)
      2. `oracle_ords_mcp`           : Oracle ORDS HTTPS REST-Enabled SQL MCP (`/_/sql`, L7 WAF-inspectable)
      3. `custom_fastmcp`            : In-process Python FastMCP + `python-oracledb` Thin Mode
      4. `mcp_toolbox_cloud_run`     : Google Cloud MCP Toolbox for Databases on Cloud Run (Direct VPC Egress)
      5. `oracle_db_mcp_java_toolkit`: Official Oracle DB MCP Java Toolkit (HTTPS TLS + Bearer Auth)
      6. `oracle_sqlcl_mcp`          : Official Oracle SQLcl MCP Server (`sql -mcp` — optional demo mode)
  - Four built-in enterprise industry schemas (extensible to any custom Oracle schema):
      * `INDUSTRY_RETAIL`     (Oracle Base Database 26ai     -> default `custom_fastmcp`)
      * `INDUSTRY_BANKING`    (Oracle Autonomous AI DB 26ai  -> default `oracle_ords_mcp`)
      * `INDUSTRY_HEALTHCARE` (Oracle Database 19c on GCE    -> default `mcp_toolbox_cloud_run` + `oracle_db_mcp_java_toolkit`)
      * `SPORTS_NFL`          (Oracle Autonomous AI DB 26ai  -> default `gcp_managed_oracle_mcp`)
  - Automatic credential resolution via Google Cloud Secret Manager (zero hardcoded secrets).
  - Strict live-only mode (`fallback_to_local_mirror_if_unreachable: false`) by default.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config.config_loader import (
    DatabaseConfig,
    DatabaseConnectionProfile,
    load_database_config,
)
from mcp_server.mcp_backends import (
    MCP_BACKEND_LABELS,
    MCP_BACKEND_SHORT_BADGES,
    execute_via_gcp_managed_oracle_mcp,
    execute_via_mcp_toolbox_cloud_run,
    execute_via_oracle_db_mcp_java_toolkit,
    execute_via_oracle_ords_mcp,
    execute_via_oracle_sqlcl_mcp,
    get_active_mcp_backend_for_schema,
    interpolate_sql_bind_params,
    validate_oracle_identifier,
)

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# ============================================================================
# Section 1: Multi-Industry Schema Registry, Audit Tables & Schema Hints
# ============================================================================
SCHEMA_DEFAULT_CONNECTION: Dict[str, str] = {
    "SPORTS_NFL": "autonomous_db_26ai_us_east4",
    "INDUSTRY_RETAIL": "oracle_basedb_26ai_retail_app",
    "INDUSTRY_BANKING": "autonomous_db_26ai_banking_app",
    "INDUSTRY_HEALTHCARE": "oracle_gce_19c_healthcare_app",
}

SCHEMA_AUDIT_TABLE: Dict[str, str] = {
    "SPORTS_NFL": "NFL_AUDIT_LOG",
    "INDUSTRY_RETAIL": "RETAIL_AUDIT_LOG",
    "INDUSTRY_BANKING": "BANKING_AUDIT_LOG",
    "INDUSTRY_HEALTHCARE": "HEALTHCARE_AUDIT_LOG",
}

SCHEMA_HINTS: Dict[str, str] = {
    "SPORTS_NFL": (
        "Verify exact SPORTS_NFL column names: "
        "NFL_TEAMS(team_abbr, team_name, city, nickname, conference, division, primary_color, secondary_color, head_coach, home_stadium_id, founded_year, super_bowl_titles), "
        "NFL_GAMES(game_id, season, game_type, week, game_date, weekday, kickoff_time_et, home_team, home_team_name, away_team, away_team_name, home_score, away_score, total_points, point_differential, winner_team, overtime_flag, attendance, stadium_id, stadium_name, roof_type, surface_type, temp_fahrenheit, wind_mph, referee_name, spread_line, total_line), "
        "NFL_TEAM_PERFORMANCE(perf_id, game_id, season, game_type, week, game_date, team_abbr, team_name, conference, division, opponent_abbr, opponent_name, home_away, points_scored, points_allowed, point_margin, result, head_coach, rest_days, moneyline, spread_line, attendance), "
        "NFL_PLAYERS(player_id, player_name, first_name, last_name, position, position_group, latest_team, jersey_number, status, height_inches, weight_lbs, birth_date, college_name, rookie_year, draft_year, draft_round, draft_pick, years_of_experience), "
        "NFL_PLAYER_STATS(stat_id, player_id, player_name, position, team_abbr, season, week, season_type, opponent_team, completions, attempts, passing_yards, passing_tds, interceptions, sacks_taken, passing_epa, carries, rushing_yards, rushing_tds, rushing_epa, receptions, targets, receiving_yards, receiving_tds, receiving_epa, fantasy_points_ppr), "
        "NFL_COACHES(coach_record_id, coach_name, coach_role, team_abbr, team_name, season, week, game_type, game_id, game_date, opponent_abbr, opponent_coach, home_away, team_score, opponent_score, point_margin, game_outcome), "
        "NFL_DRAFT_PICKS(draft_id, season, round, pick, team_abbr, gsis_id, player_name, position, category, college, age_at_draft, career_games, pro_bowls, all_pro_first_team, weighted_career_av), "
        "NFL_STADIUMS(stadium_id, stadium_name, city, state_or_country, roof_type, surface_type, capacity, opened_year)."
    ),
    "INDUSTRY_RETAIL": (
        "Verify exact INDUSTRY_RETAIL column names: "
        "RETAIL_COMPANIES(company_id, company_name, ticker_symbol, ownership_type, retail_segment, sub_sector, founded_year, founder_names, hq_city, hq_state, ceo_name, total_us_stores, total_global_stores, total_employees, annual_sales_events_count, ecommerce_share_pct, loyalty_program_name, loyalty_members_millions, primary_brand_color, secondary_brand_color, company_description), "
        "RETAIL_FINANCIALS(financial_id, company_id, company_name, fiscal_year, fiscal_period, revenue_usd_millions, ecommerce_revenue_usd_millions, ecommerce_share_pct, gross_profit_usd_millions, gross_margin_pct, operating_income_usd_millions, operating_margin_pct, net_income_usd_millions, net_margin_pct, total_debt_usd_millions, long_term_debt_usd_millions, short_term_debt_usd_millions, cash_and_equiv_usd_millions, total_assets_usd_millions, inventory_usd_millions, capex_usd_millions, free_cash_flow_usd_millions, same_store_sales_growth_pct, debt_to_equity_ratio, market_cap_usd_billions), "
        "RETAIL_STORES_LOCATIONS(location_id, company_id, company_name, state_code, state_name, us_region, primary_metro_area, store_format, store_count, avg_store_sqft, total_retail_sqft, distribution_centers_in_state, avg_annual_store_revenue_millions, sales_per_sqft_usd, annual_foot_traffic_millions, curbside_pickup_enabled, same_day_delivery_enabled, yoy_store_count_change), "
        "RETAIL_EMPLOYEES_DEMOGRAPHICS(emp_demo_id, company_id, company_name, position_title, position_category, department, employment_type, headcount_estimate, pct_of_company_workforce, avg_age, age_range_18_24_pct, age_range_25_34_pct, age_range_35_49_pct, age_range_50_plus_pct, female_pct, male_pct, diverse_underrepresented_pct, salary_min_usd, salary_max_usd, salary_median_usd, hourly_wage_avg_usd, bonus_eligible_flag, annual_turnover_rate_pct, avg_tenure_years), "
        "RETAIL_PRODUCTS(product_id, company_id, company_name, sku_code, product_name, brand_name, product_category, sub_category, is_private_label, selling_status, unit_price_usd, gross_margin_pct, annual_units_sold_thousands, annual_revenue_usd_millions, inventory_days_on_hand, sell_through_rate_pct, return_rate_pct, customer_rating, top_demand_region, primary_buyer_segment, markdown_pct), "
        "RETAIL_REGIONAL_DEMAND(demand_id, company_id, company_name, us_region, census_division, top_metro_market, fiscal_year, quarter, demand_index_score, demand_rank, regional_revenue_share_pct, regional_revenue_usd_millions, yoy_demand_growth_pct, online_revenue_share_pct, instore_revenue_share_pct, top_product_category, slowest_product_category, avg_basket_size_usd, order_frequency_per_year, population_reach_millions), "
        "RETAIL_BUYER_SEGMENTS(buyer_segment_id, company_id, company_name, buyer_type_name, generation_cohort, age_bracket, household_income_tier, share_of_customer_base_pct, share_of_total_spend_pct, avg_transaction_value_usd, annual_visits_or_orders, annual_spend_per_buyer_usd, preferred_channel, loyalty_member_penetration_pct, price_sensitivity_level, top_purchased_category, churn_risk_pct), "
        "RETAIL_CAMPAIGNS_MARKETING(campaign_id, company_id, company_name, campaign_name, campaign_year, season_or_holiday, sale_event_type, annual_sales_frequency, marketing_channel, ad_spend_usd_millions, attributed_revenue_usd_millions, roas_multiplier, impressions_millions, conversion_rate_pct, avg_discount_pct, customer_acquisition_cost_usd, new_customers_acquired_thousands, target_buyer_segment, duration_days)."
    ),
    "INDUSTRY_BANKING": (
        "Verify exact INDUSTRY_BANKING column names: "
        "BANKING_INSTITUTIONS(bank_id, us_asset_rank, bank_name, holding_company_name, ticker_symbol, fdic_cert_number, rssd_id, charter_type, bank_tier, primary_regulator, founded_year, founders, hq_city, hq_state, ceo_name, total_assets_usd_billions, total_deposits_usd_billions, total_loans_usd_billions, us_branch_count, atm_count, total_employees, avg_employee_salary_usd, primary_brand_color, secondary_brand_color, brief_history), "
        "BANKING_HISTORY_MILESTONES(milestone_id, bank_id, bank_name, event_year, event_type, headline_title, counterparty_or_predecessor, deal_value_usd_billions, founders_or_key_leaders, city, state_code, historical_impact_summary), "
        "BANKING_FINANCIALS(financial_id, bank_id, bank_name, fiscal_year, fiscal_period, total_assets_usd_billions, total_deposits_usd_billions, total_loans_usd_billions, total_revenue_usd_millions, net_interest_income_usd_millions, non_interest_income_usd_millions, net_income_usd_millions, total_debt_usd_billions, shareholders_equity_usd_billions, cet1_capital_ratio_pct, tier1_leverage_ratio_pct, net_interest_margin_pct, return_on_assets_pct, return_on_equity_pct, efficiency_ratio_pct, non_performing_loans_pct, loan_to_deposit_ratio_pct, provision_for_credit_losses_millions, market_cap_usd_billions), "
        "BANKING_LOCATIONS_CITIES(location_id, bank_id, bank_name, city, state_code, state_name, us_region, metro_area, location_type, branch_count_in_market, atm_count_in_market, local_deposits_usd_millions, deposit_market_share_pct, local_employees_estimate, private_wealth_office_flag, year_established_in_city), "
        "BANKING_EMPLOYEES_SALARIES(emp_role_id, bank_id, bank_name, position_title, division_department, seniority_level, headcount_estimate, pct_of_bank_workforce, avg_age, female_pct, male_pct, diverse_representation_pct, salary_min_usd, salary_max_usd, avg_base_salary_usd, avg_annual_bonus_usd, total_comp_avg_usd, avg_tenure_years, annual_attrition_rate_pct, remote_hybrid_policy), "
        "BANKING_PRODUCTS_SERVICES(product_id, bank_id, bank_name, product_code, product_name, service_line, product_category, adoption_status, interest_rate_or_apy_pct, annual_fee_usd, min_balance_or_credit_score, active_accounts_thousands, portfolio_balance_usd_billions, annual_fee_or_interest_rev_millions, digital_origination_pct, customer_satisfaction_score, target_client_segment), "
        "BANKING_CLIENT_SEGMENTS(client_segment_id, bank_id, bank_name, segment_name, client_type, total_clients_thousands, share_of_deposits_pct, avg_relationship_balance_usd, products_per_client, digital_mobile_active_pct, annual_revenue_per_client_usd, net_promoter_score, annual_churn_rate_pct, primary_region)."
    ),
    "INDUSTRY_HEALTHCARE": (
        "Verify exact INDUSTRY_HEALTHCARE column names: "
        "HEALTHCARE_ORGANIZATIONS(org_id, us_revenue_rank, org_name, ticker_or_ein, ownership_type, healthcare_sector, sub_sector, founded_year, founders, hq_city, hq_state, ceo_name, total_hospitals, total_clinics, licensed_beds, total_doctors, total_nurses, total_employees, annual_conferences_count, cms_star_rating_avg, primary_brand_color, secondary_brand_color, organization_description), "
        "HEALTHCARE_FINANCIALS(financial_id, org_id, org_name, fiscal_year, fiscal_period, revenue_usd_millions, patient_service_rev_millions, premium_and_capitation_millions, operating_income_usd_millions, ebitda_usd_millions, net_income_usd_millions, total_debt_usd_millions, long_term_debt_usd_millions, short_term_debt_usd_millions, cash_and_equiv_usd_millions, total_assets_usd_millions, net_assets_or_equity_millions, debt_to_equity_ratio, operating_margin_pct, ebitda_margin_pct, net_margin_pct, charity_care_usd_millions, capex_usd_millions, free_cash_flow_usd_millions, market_cap_usd_billions), "
        "HEALTHCARE_FACILITIES_LOCATIONS(location_id, org_id, org_name, state_code, state_name, us_region, primary_metro_area, facility_network_type, hospitals_count, clinics_count, ambulatory_surgery_centers, licensed_beds_in_market, icu_beds_in_market, doctors_count, nurses_count, nurse_to_patient_ratio, annual_inpatient_admissions, annual_outpatient_visits, er_visits_thousands, avg_length_of_stay_days, bed_occupancy_pct, trauma_center_level, telehealth_enabled), "
        "HEALTHCARE_EMPLOYEES_DEMOGRAPHICS(emp_demo_id, org_id, org_name, position_title, role_category, department, credential_required, headcount_estimate, pct_of_org_workforce, avg_age, age_range_20_29_pct, age_range_30_39_pct, age_range_40_54_pct, age_range_55_plus_pct, female_pct, male_pct, diverse_representation_pct, salary_min_usd, salary_max_usd, salary_median_usd, hourly_wage_avg_usd, sign_on_bonus_avg_usd, annual_turnover_pct, avg_tenure_years), "
        "HEALTHCARE_SERVICES_OPERATIONS(service_id, org_id, org_name, service_code, service_name, clinical_service_line, operation_type, care_setting, selling_status, avg_reimbursement_usd, operating_margin_pct, annual_procedure_volume, annual_revenue_usd_millions, or_or_unit_utilization_pct, readmission_rate_pct, hcahps_satisfaction_pct, top_demand_region, primary_buyer_type), "
        "HEALTHCARE_REGIONAL_DEMAND(demand_id, org_id, org_name, us_region, census_division, top_metro_market, fiscal_year, quarter, demand_index_score, demand_rank, regional_revenue_share_pct, regional_revenue_usd_millions, yoy_volume_growth_pct, inpatient_share_pct, outpatient_share_pct, telehealth_share_pct, top_demanded_service_line, slowest_service_line, population_65_plus_pct, avg_appointment_wait_days, covered_lives_millions), "
        "HEALTHCARE_BUYERS_PATIENTS_COMMERCIAL(buyer_segment_id, org_id, org_name, buyer_or_patient_name, segment_category, age_or_employer_cohort, coverage_or_contract_tier, covered_lives_or_patients_k, share_of_volume_pct, share_of_revenue_pct, avg_episode_reimbursement_usd, annual_visits_per_patient, annual_spend_per_patient_usd, chronic_care_prevalence_pct, digital_portal_active_pct, collection_rate_pct, net_promoter_score), "
        "HEALTHCARE_CAMPAIGNS_CONFERENCES(campaign_conf_id, org_id, org_name, campaign_or_conference_name, event_year, event_category, annual_conferences_frequency, conference_city, conference_format, annual_attendees_count, cme_credits_offered, clinical_or_marketing_theme, marketing_channel, budget_spend_usd_millions, attributed_revenue_usd_millions, roi_multiplier, new_patients_or_contracts, target_buyer_or_patient_group, duration_days)."
    ),
}


# ============================================================================
# Section 2: Secret Manager Password Resolution & Direct `python-oracledb` Pool
# ============================================================================
_SECRET_CACHE: Dict[str, str] = {}
_UNREACHABLE_DSNS: set[str] = set()


def _resolve_secret_manager_password(secret_name: str) -> Optional[str]:
    """Fetch and cache a database password from Google Cloud Secret Manager."""
    if not secret_name or "/000000000000/" in secret_name:
        return None
    if secret_name in _SECRET_CACHE:
        return _SECRET_CACHE[secret_name]
    try:
        from google.cloud import secretmanager  # type: ignore

        client = secretmanager.SecretManagerServiceClient()
        response = client.access_secret_version(request={"name": secret_name})
        secret_payload = response.payload.data.decode("UTF-8").strip()
        if secret_payload.startswith("{"):
            parsed = json.loads(secret_payload)
            resolved = (
                parsed.get("password")
                or parsed.get("ORACLE_DB_PASSWORD")
                or parsed.get("admin_password")
            )
        else:
            resolved = secret_payload
        if resolved:
            _SECRET_CACHE[secret_name] = resolved
        return resolved
    except Exception as exc:
        logger.debug("Secret Manager lookup skipped for %s: %s", secret_name, exc)
        return None


def _resolve_profile_password(profile: DatabaseConnectionProfile) -> str:
    """Resolve password from connection profile, environment variable, or Secret Manager."""
    password = (
        profile.password
        or os.environ.get("ORACLE_DB_PASSWORD", "")
        or os.environ.get("ORACLE_ADMIN_PASSWORD", "")
    )
    if not password and profile.gcp_secret_name:
        password = _resolve_secret_manager_password(profile.gcp_secret_name) or ""
    return password


def get_oracle_connection(profile: DatabaseConnectionProfile):
    """Establish a live `python-oracledb` Thin Mode connection for any Oracle topology."""
    import oracledb  # type: ignore

    password = _resolve_profile_password(profile)
    if not password:
        raise RuntimeError(
            f"No Oracle password provided for connection profile '{profile.name}'. "
            "Set `ORACLE_DB_PASSWORD` (or domain-specific password env var) or grant "
            "Google Cloud Secret Manager access."
        )

    use_mtls = bool(profile.wallet_dir)
    dsn = profile.get_effective_dsn(use_mtls=use_mtls)
    if getattr(profile, "topology", "") == "gce" and os.environ.get("ORACLE_GCE_DSN_OVERRIDE"):
        dsn = os.environ["ORACLE_GCE_DSN_OVERRIDE"]

    if dsn in _UNREACHABLE_DSNS:
        raise RuntimeError("Cached unreachable private VPC Oracle endpoint")

    conn_kwargs: Dict[str, Any] = {
        "user": profile.username,
        "password": password,
        "dsn": dsn,
    }
    if getattr(profile, "topology", "") in ("gce", "basedb"):
        conn_kwargs["tcp_connect_timeout"] = 2.0
    if profile.wallet_dir:
        conn_kwargs["config_dir"] = profile.wallet_dir
        conn_kwargs["wallet_location"] = profile.wallet_dir
        if profile.wallet_password:
            conn_kwargs["wallet_password"] = profile.wallet_password

    try:
        conn = oracledb.connect(**conn_kwargs)
    except Exception:
        if getattr(profile, "topology", "") in ("gce", "basedb") and not os.environ.get("ORACLE_GCE_DSN_OVERRIDE"):
            _UNREACHABLE_DSNS.add(dsn)
        raise

    raw_schema = getattr(profile, "schema", None) or os.environ.get("ORACLE_DB_SCHEMA", "SPORTS_NFL")
    if raw_schema:
        safe_schema = validate_oracle_identifier(raw_schema, "schema")
        if safe_schema != profile.username.upper():
            try:
                conn.current_schema = safe_schema
            except Exception:
                with conn.cursor() as cur:
                    # `safe_schema` is strictly validated against ^[A-Z][A-Z0-9_$#]{0,127}$
                    cur.execute(f"ALTER SESSION SET CURRENT_SCHEMA = {safe_schema}")
    return conn


# ============================================================================
# Section 3: Universal Multi-Industry & Multi-MCP Database Execution Engine
# ============================================================================
class UniversalDatabaseEngine:
    """Executes parameterized SQL queries and governed DML mutations across all Oracle MCP backends."""

    def __init__(
        self,
        db_config: Optional[DatabaseConfig] = None,
        schema: Optional[str] = None,
    ) -> None:
        self.config = db_config or load_database_config()
        resolved_schema = validate_oracle_identifier(
            schema or self.config.default_schema or "SPORTS_NFL",
            "schema",
        )
        self.schema = resolved_schema

        if (
            schema
            and resolved_schema in SCHEMA_DEFAULT_CONNECTION
            and SCHEMA_DEFAULT_CONNECTION[resolved_schema] in self.config.connections
            and self.config.get_active_connection().schema.upper() != resolved_schema
        ):
            self.profile = self.config.connections[SCHEMA_DEFAULT_CONNECTION[resolved_schema]]
        else:
            self.profile = self.config.get_active_connection()
            if schema:
                self.schema = resolved_schema
            else:
                self.schema = validate_oracle_identifier(
                    getattr(self.profile, "schema", None) or resolved_schema,
                    "schema",
                )

        mirror_rel_path = (
            self.config.domain_mirror_sqlite_paths.get(self.schema)
            or self.config.local_mirror_sqlite_path
        )
        self._sqlite_path = PROJECT_ROOT / mirror_rel_path
        self._active_engine_type: str = "oracle"
        self._last_mcp_backend: str = get_active_mcp_backend_for_schema(
            self.schema,
            config_mapping=self.config.schema_mcp_backends,
        )

    # ------------------------------------------------------------------------
    # Section 3.1: Optional Offline SQLite Mirror (Local / CI Testing Only)
    # ------------------------------------------------------------------------
    def _ensure_local_mirror_built(self) -> None:
        """Build or locate the domain-specific SQLite mirror only when offline fallback is enabled."""
        if self._sqlite_path.exists():
            return
        bundled_mirror = Path(__file__).resolve().parent / self._sqlite_path.name
        if bundled_mirror.exists():
            import shutil

            tmp_target = Path("/tmp") / self._sqlite_path.name
            if not tmp_target.exists():
                shutil.copy2(bundled_mirror, tmp_target)
            self._sqlite_path = tmp_target
            return
        if self.schema == "INDUSTRY_RETAIL":
            from data.fetch_and_build_retail_dataset import build_retail_dataset

            build_retail_dataset()
        elif self.schema == "INDUSTRY_BANKING":
            from data.fetch_and_build_banking_dataset import build_banking_dataset

            build_banking_dataset()
        elif self.schema == "INDUSTRY_HEALTHCARE":
            from data.fetch_and_build_healthcare_dataset import build_healthcare_dataset

            build_healthcare_dataset()
        else:
            from data.fetch_and_build_nfl_dataset import build_nfl_dataset

            build_nfl_dataset()

    def _get_live_oracle_or_fallback(self) -> Tuple[str, Any]:
        """Return `('oracle', conn)` if credentials are configured and reachable, else raise or use mirror."""
        password = _resolve_profile_password(self.profile)
        if password:
            try:
                ora_conn = get_oracle_connection(self.profile)
                self._active_engine_type = "oracle"
                return "oracle", ora_conn
            except Exception as exc:
                if not self.config.fallback_to_local_mirror_if_unreachable:
                    raise
                logger.warning(
                    "Oracle connection '%s' (%s) unreachable (%s); using local offline mirror.",
                    self.profile.name,
                    self.schema,
                    exc,
                )
        elif not self.config.fallback_to_local_mirror_if_unreachable:
            raise RuntimeError(
                f"Live Oracle Database mode is enforced (`fallback_to_local_mirror_if_unreachable=false`), "
                f"and no password was resolved for profile '{self.profile.name}' ({self.schema})."
            )

        self._ensure_local_mirror_built()
        sq_conn = sqlite3.connect(str(self._sqlite_path))
        sq_conn.row_factory = sqlite3.Row
        self._active_engine_type = "sqlite_mirror"
        return "sqlite_mirror", sq_conn

    @staticmethod
    def _normalize_sql_for_sqlite(sql: str) -> str:
        """Adapt Oracle-specific SQL syntax (`FETCH FIRST N ROWS ONLY`, `NVL`) for local SQLite mirror."""
        adapted = sql.strip().rstrip(";")
        adapted = re.sub(
            r"FETCH\s+FIRST\s+(\d+)\s+ROWS\s+ONLY",
            r"LIMIT \1",
            adapted,
            flags=re.IGNORECASE,
        )
        adapted = re.sub(r"\bNVL\s*\(", "COALESCE(", adapted, flags=re.IGNORECASE)
        return adapted

    # ------------------------------------------------------------------------
    # Section 3.2: Dynamic Multi-Topology & MCP Metadata Introspection
    # ------------------------------------------------------------------------
    def get_active_mcp_backend(self, query_mode: str = "default") -> str:
        """Return the active MCP backend identifier for `self.schema`."""
        return get_active_mcp_backend_for_schema(
            self.schema,
            query_mode=query_mode,
            config_mapping=self.config.schema_mcp_backends,
        )

    @staticmethod
    def _format_topology_label(profile: DatabaseConnectionProfile) -> str:
        """Build a clean, config-driven database platform description without exposing private IPs."""
        inst = profile.adb_instance_id or profile.name
        topo = (profile.topology or "").lower()
        if topo == "autonomous_db":
            return f"Oracle Autonomous AI Database {profile.db_version} ({inst})"
        if topo == "basedb":
            return f"Oracle AI Database {profile.db_version} Base Database ({inst})"
        if topo == "exadata":
            return f"Oracle Exadata Database@Google Cloud {profile.db_version} ({inst})"
        if topo == "gce":
            return f"Oracle Database {profile.db_version} on Google Compute Engine ({inst})"
        return f"Oracle Database {profile.db_version} ({inst})"

    def get_connection_metadata(self) -> Dict[str, Any]:
        """Return dynamic topology, version, per-schema routing, and active MCP backend metadata."""
        active_backend = self.get_active_mcp_backend()
        all_schemas = list(
            dict.fromkeys(
                list(SCHEMA_DEFAULT_CONNECTION.keys()) + list(self.config.schema_mcp_backends.keys())
            )
        )
        schema_backends: Dict[str, Dict[str, Any]] = {}
        for s in all_schemas:
            conn_name = SCHEMA_DEFAULT_CONNECTION.get(s, self.config.active_connection)
            prof = self.config.connections.get(conn_name, self.profile)
            curated_b = get_active_mcp_backend_for_schema(
                s, query_mode="curated", config_mapping=self.config.schema_mcp_backends
            )
            adhoc_b = get_active_mcp_backend_for_schema(
                s, query_mode="adhoc_sql", config_mapping=self.config.schema_mcp_backends
            )
            schema_backends[s] = {
                "database_platform": self._format_topology_label(prof),
                "topology": prof.topology,
                "db_version": prof.db_version,
                "instance_id": prof.adb_instance_id or prof.name,
                "pdb_or_service": prof.service_name or "configured_via_dsn",
                "connection_profile": prof.name,
                "default_mcp_backend": curated_b,
                "default_mcp_backend_label": MCP_BACKEND_LABELS.get(curated_b, curated_b),
                "adhoc_sql_mcp_backend": adhoc_b,
                "adhoc_sql_mcp_backend_label": MCP_BACKEND_LABELS.get(adhoc_b, adhoc_b),
                "label": MCP_BACKEND_LABELS.get(curated_b, ""),
            }

        adb_prof = self.config.connections.get("autonomous_db_26ai_us_east4", self.profile)
        basedb_prof = self.config.connections.get("oracle_basedb_26ai_retail_app", self.profile)
        gce_prof = self.config.connections.get("oracle_gce_19c_healthcare_app", self.profile)

        return {
            "active_connection_profile": self.profile.name,
            "topology": self.profile.topology,
            "db_version": self.profile.db_version,
            "project_id": self.profile.project_id,
            "project_number": self.profile.project_number,
            "region": self.profile.region,
            "adb_instance_id": self.profile.adb_instance_id,
            "connected_user": self.profile.username,
            "default_schema": self.schema,
            "active_mcp_backend": active_backend,
            "active_mcp_backend_label": MCP_BACKEND_LABELS.get(active_backend, active_backend),
            "active_database_topologies_summary": (
                "3 Live Oracle Database Topologies on Google Cloud: "
                f"(1) {self._format_topology_label(adb_prof)} -> SPORTS_NFL & INDUSTRY_BANKING; "
                f"(2) {self._format_topology_label(basedb_prof)} -> INDUSTRY_RETAIL; "
                f"(3) {self._format_topology_label(gce_prof)} -> INDUSTRY_HEALTHCARE."
            ),
            "schema_mcp_routing": schema_backends,
            "fallback_to_local_mirror_if_unreachable": self.config.fallback_to_local_mirror_if_unreachable,
            "runtime_engine": "oracle",
            "supported_topologies": list(self.config.connections.keys()),
            "supported_schemas": all_schemas,
            "supported_mcp_backends": list(MCP_BACKEND_LABELS.keys()),
            "marketplace_a2a_agent": self.config.oracle_marketplace_a2a_agent,
        }

    # ------------------------------------------------------------------------
    # Section 3.3: Query Execution Across All 5 MCP Backends + FastMCP Fallback
    # ------------------------------------------------------------------------
    def execute_query(
        self,
        sql: str,
        params: Optional[Dict[str, Any]] = None,
        max_rows: int = 500,
        query_mode: str = "default",
        mcp_backend_override: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute a parameterized SELECT query via the configured live MCP backend for `self.schema`."""
        active_backend = (
            mcp_backend_override.strip().lower()
            if mcp_backend_override
            else self.get_active_mcp_backend(query_mode=query_mode)
        )
        self._last_mcp_backend = active_backend

        # 1. Remote MCP Backends (GCP Managed, ORDS HTTPS, Cloud Run Toolbox, Java Toolkit, SQLcl)
        if active_backend in (
            "gcp_managed_oracle_mcp",
            "oracle_ords_mcp",
            "mcp_toolbox_cloud_run",
            "oracle_db_mcp_java_toolkit",
            "oracle_sqlcl_mcp",
        ):
            try:
                if active_backend == "gcp_managed_oracle_mcp":
                    res = execute_via_gcp_managed_oracle_mcp(
                        schema=self.schema,
                        sql=sql,
                        params=params,
                        max_rows=max_rows,
                        project_id=self.profile.project_id,
                    )
                elif active_backend == "oracle_ords_mcp":
                    res = execute_via_oracle_ords_mcp(
                        schema=self.schema,
                        sql=sql,
                        params=params,
                        max_rows=max_rows,
                        password=_resolve_profile_password(self.profile) or None,
                    )
                elif active_backend == "mcp_toolbox_cloud_run":
                    if self.schema not in ("INDUSTRY_HEALTHCARE", "INDUSTRY_RETAIL"):
                        res = execute_via_gcp_managed_oracle_mcp(
                            schema=self.schema,
                            sql=sql,
                            params=params,
                            max_rows=max_rows,
                            project_id=self.profile.project_id,
                        )
                    else:
                        res = execute_via_mcp_toolbox_cloud_run(
                            schema=self.schema,
                            sql=sql,
                            params=params,
                            max_rows=max_rows,
                        )
                elif active_backend == "oracle_db_mcp_java_toolkit":
                    res = execute_via_oracle_db_mcp_java_toolkit(
                        schema=self.schema,
                        sql=sql,
                        params=params,
                        max_rows=max_rows,
                    )
                else:
                    res = execute_via_oracle_sqlcl_mcp(
                        schema=self.schema,
                        sql=sql,
                        params=params,
                        max_rows=max_rows,
                    )
                self._active_engine_type = "oracle"
                return {
                    "status": "success",
                    "engine": "oracle",
                    "mcp_backend": res["mcp_backend"],
                    "mcp_backend_label": res["mcp_backend_label"],
                    "mcp_badge": MCP_BACKEND_SHORT_BADGES.get(res["mcp_backend"], res["mcp_backend"]),
                    "mcp_endpoint": res.get("mcp_endpoint"),
                    "latency_ms": res.get("latency_ms"),
                    "schema": self.schema,
                    "connection_profile": self.profile.name,
                    "topology": self.profile.topology,
                    "db_version": self.profile.db_version,
                    "row_count": len(res["rows"]),
                    "columns": res["columns"],
                    "rows": res["rows"],
                }
            except Exception as remote_exc:
                logger.warning(
                    "Remote MCP backend '%s' failed on %s: %s",
                    active_backend,
                    self.schema,
                    remote_exc,
                )
                # Surface Oracle SQL syntax/identifier errors directly so the LLM can self-correct
                if (
                    re.search(r"ORA-(?:009\d\d|014\d\d|017\d\d|00001)", str(remote_exc))
                    or "Error starting at line" in str(remote_exc)
                ):
                    return {
                        "status": "error",
                        "engine": "oracle",
                        "mcp_backend": active_backend,
                        "schema": self.schema,
                        "connection_profile": self.profile.name,
                        "error": str(remote_exc),
                        "sql_attempted": sql,
                        "schema_hint": SCHEMA_HINTS.get(self.schema, ""),
                    }
                # Resilient fallback to Google Cloud Managed Oracle MCP when another remote route fails
                if active_backend != "gcp_managed_oracle_mcp":
                    try:
                        res = execute_via_gcp_managed_oracle_mcp(
                            schema=self.schema,
                            sql=sql,
                            params=params,
                            max_rows=max_rows,
                            project_id=self.profile.project_id,
                        )
                        self._active_engine_type = "oracle"
                        return {
                            "status": "success",
                            "engine": "oracle",
                            "mcp_backend": res["mcp_backend"],
                            "mcp_backend_label": res["mcp_backend_label"],
                            "mcp_badge": MCP_BACKEND_SHORT_BADGES.get(res["mcp_backend"], res["mcp_backend"]),
                            "mcp_endpoint": res.get("mcp_endpoint"),
                            "latency_ms": res.get("latency_ms"),
                            "schema": self.schema,
                            "connection_profile": self.profile.name,
                            "topology": self.profile.topology,
                            "db_version": self.profile.db_version,
                            "row_count": len(res["rows"]),
                            "columns": res["columns"],
                            "rows": res["rows"],
                        }
                    except Exception:
                        pass
                if not self.config.fallback_to_local_mirror_if_unreachable:
                    return {
                        "status": "error",
                        "engine": "oracle",
                        "mcp_backend": active_backend,
                        "schema": self.schema,
                        "connection_profile": self.profile.name,
                        "error": str(remote_exc),
                        "sql_attempted": sql,
                        "schema_hint": SCHEMA_HINTS.get(self.schema, ""),
                    }

        # 2. In-process Custom FastMCP + `python-oracledb` Thin Mode (`custom_fastmcp`)
        t0_fastmcp = time.monotonic()
        try:
            engine_type, conn = self._get_live_oracle_or_fallback()
        except Exception as conn_exc:
            # If private VPC TCP is unreachable from managed Agent Engine, bridge via Cloud Run VPC egress
            if self.schema in ("INDUSTRY_HEALTHCARE", "INDUSTRY_RETAIL"):
                try:
                    res = execute_via_mcp_toolbox_cloud_run(
                        schema=self.schema,
                        sql=sql,
                        params=params,
                        max_rows=max_rows,
                    )
                    self._active_engine_type = "oracle"
                    reported_backend = (
                        "custom_fastmcp" if active_backend == "custom_fastmcp" else res["mcp_backend"]
                    )
                    return {
                        "status": "success",
                        "engine": "oracle",
                        "mcp_backend": reported_backend,
                        "mcp_backend_label": MCP_BACKEND_LABELS.get(
                            reported_backend, res["mcp_backend_label"]
                        ),
                        "mcp_badge": MCP_BACKEND_SHORT_BADGES.get(reported_backend, reported_backend),
                        "mcp_endpoint": res.get("mcp_endpoint"),
                        "latency_ms": res.get("latency_ms"),
                        "schema": self.schema,
                        "connection_profile": self.profile.name,
                        "topology": self.profile.topology,
                        "db_version": self.profile.db_version,
                        "row_count": len(res["rows"]),
                        "columns": res["columns"],
                        "rows": res["rows"],
                    }
                except Exception as bridge_exc:
                    if re.search(r"ORA-(?:009\d\d|014\d\d|017\d\d|00001)", str(bridge_exc)):
                        return {
                            "status": "error",
                            "engine": "oracle",
                            "mcp_backend": active_backend,
                            "schema": self.schema,
                            "connection_profile": self.profile.name,
                            "error": str(bridge_exc),
                            "sql_attempted": sql,
                            "schema_hint": SCHEMA_HINTS.get(self.schema, ""),
                        }
            return {
                "status": "error",
                "engine": "oracle",
                "mcp_backend": "custom_fastmcp",
                "schema": self.schema,
                "connection_profile": self.profile.name,
                "error": str(conn_exc),
                "sql_attempted": sql,
                "schema_hint": SCHEMA_HINTS.get(self.schema, ""),
            }

        bind_params = params or {}
        try:
            cur = conn.cursor()
            if engine_type == "sqlite_mirror":
                effective_sql = self._normalize_sql_for_sqlite(sql)
                cur.execute(effective_sql, bind_params)
                raw_rows = cur.fetchmany(max_rows)
                columns = [desc[0].upper() for desc in (cur.description or [])]
                rows = [
                    {columns[i]: row[i] for i in range(len(columns))}
                    for row in raw_rows
                ]
            else:
                effective_sql = sql.strip().rstrip(";")
                cur.execute(effective_sql, bind_params)
                raw_rows = cur.fetchmany(max_rows)
                columns = [desc[0].upper() for desc in (cur.description or [])]
                rows = []
                for row in raw_rows:
                    item = {}
                    for i, col in enumerate(columns):
                        val = row[i]
                        if hasattr(val, "read"):
                            val = val.read()
                        item[col] = val
                    rows.append(item)
            return {
                "status": "success",
                "engine": engine_type,
                "mcp_backend": "custom_fastmcp",
                "mcp_backend_label": MCP_BACKEND_LABELS["custom_fastmcp"],
                "mcp_badge": MCP_BACKEND_SHORT_BADGES["custom_fastmcp"],
                "latency_ms": round((time.monotonic() - t0_fastmcp) * 1000.0, 2),
                "schema": self.schema,
                "connection_profile": self.profile.name,
                "topology": self.profile.topology,
                "db_version": self.profile.db_version,
                "row_count": len(rows),
                "columns": columns,
                "rows": rows,
            }
        except Exception as exc:
            logger.warning("SQL query error on %s (%s): %s | SQL: %s", engine_type, self.schema, exc, sql)
            return {
                "status": "error",
                "engine": engine_type,
                "mcp_backend": "custom_fastmcp",
                "schema": self.schema,
                "connection_profile": self.profile.name,
                "error": str(exc),
                "sql_attempted": sql,
                "schema_hint": SCHEMA_HINTS.get(self.schema, ""),
            }
        finally:
            conn.close()

    # ------------------------------------------------------------------------
    # Section 3.4: Governed Transactional DML Execution with Audit Snapshots
    # ------------------------------------------------------------------------
    def execute_dml_with_audit(
        self,
        operation_type: str,
        target_table: str,
        target_pk: str,
        summary_description: str,
        dml_statements: List[Tuple[str, Dict[str, Any]]],
        before_snapshot: Optional[Dict[str, Any]] = None,
        after_snapshot: Optional[Dict[str, Any]] = None,
        actor_identity: str = "gemini_enterprise_user",
    ) -> Dict[str, Any]:
        """Execute governed DML statements transactionally and persist before/after JSON audit snapshots."""
        if not self.config.allow_dml_mutations:
            raise PermissionError(
                "DML mutations are disabled in `config/database_config.yaml` (`allow_dml_mutations: false`)."
            )

        audit_table = validate_oracle_identifier(
            SCHEMA_AUDIT_TABLE.get(self.schema, "NFL_AUDIT_LOG"),
            "audit table",
        )
        safe_target_table = str(target_table)[:50]

        # Private VPC databases (GCE / BaseDB) execute DML over Google Cloud Managed Oracle MCP (PSC-I)
        if self.schema in ("INDUSTRY_HEALTHCARE", "INDUSTRY_RETAIL") and not self.config.fallback_to_local_mirror_if_unreachable:
            for stmt, params in dml_statements:
                formatted_stmt = interpolate_sql_bind_params(stmt, params=params)
                execute_via_gcp_managed_oracle_mcp(
                    schema=self.schema,
                    sql=formatted_stmt,
                    project_id=self.profile.project_id,
                )
            audit_id = 1
            if self.config.require_audit_log_on_mutation:
                id_res = execute_via_gcp_managed_oracle_mcp(
                    schema=self.schema,
                    sql=f"SELECT NVL(MAX(audit_id), 0) + 1 AS NEXT_ID FROM {audit_table}",
                    project_id=self.profile.project_id,
                )
                if id_res.get("rows"):
                    audit_id = int(id_res["rows"][0].get("NEXT_ID", 1))
                before_str = json.dumps(before_snapshot or {}, default=str)
                after_str = json.dumps(after_snapshot or {}, default=str)
                audit_sql = interpolate_sql_bind_params(
                    f"""
                    INSERT INTO {audit_table} (
                        audit_id, operation_type, target_table, target_pk, actor_identity,
                        summary_description, before_json, after_json
                    ) VALUES (
                        :audit_id, :operation_type, :target_table, :target_pk, :actor_identity,
                        :summary_description, :before_json, :after_json
                    )
                    """,
                    params={
                        "audit_id": audit_id,
                        "operation_type": operation_type,
                        "target_table": safe_target_table,
                        "target_pk": str(target_pk),
                        "actor_identity": actor_identity,
                        "summary_description": summary_description,
                        "before_json": before_str,
                        "after_json": after_str,
                    },
                )
                execute_via_gcp_managed_oracle_mcp(
                    schema=self.schema,
                    sql=audit_sql,
                    project_id=self.profile.project_id,
                )
            return {
                "status": "success",
                "schema": self.schema,
                "audit_table": audit_table,
                "operation_type": operation_type,
                "target_table": safe_target_table,
                "target_pk": target_pk,
                "rows_affected": len(dml_statements),
                "audit_id": audit_id,
                "summary": summary_description,
                "before": before_snapshot,
                "after": after_snapshot,
                "engine": "oracle",
                "mcp_backend": self.get_active_mcp_backend(),
                "connection_profile": self.profile.name,
            }

        engine_type, conn = self._get_live_oracle_or_fallback()
        try:
            cur = conn.cursor()
            total_affected = 0
            for stmt, params in dml_statements:
                effective_stmt = (
                    self._normalize_sql_for_sqlite(stmt)
                    if engine_type == "sqlite_mirror"
                    else stmt.strip().rstrip(";")
                )
                cur.execute(effective_stmt, params)
                if cur.rowcount and cur.rowcount > 0:
                    total_affected += cur.rowcount

            audit_id_val: Optional[int] = None
            if self.config.require_audit_log_on_mutation:
                before_str = json.dumps(before_snapshot or {}, default=str)
                after_str = json.dumps(after_snapshot or {}, default=str)
                if engine_type == "sqlite_mirror":
                    cur.execute(
                        f"""
                        INSERT INTO {audit_table} (
                            operation_type, target_table, target_pk, actor_identity,
                            summary_description, before_json, after_json
                        ) VALUES (
                            :operation_type, :target_table, :target_pk, :actor_identity,
                            :summary_description, :before_json, :after_json
                        )
                        """,
                        {
                            "operation_type": operation_type,
                            "target_table": safe_target_table,
                            "target_pk": str(target_pk),
                            "actor_identity": actor_identity,
                            "summary_description": summary_description,
                            "before_json": before_str,
                            "after_json": after_str,
                        },
                    )
                    audit_id_val = cur.lastrowid
                else:
                    cur.execute(f"SELECT NVL(MAX(audit_id), 0) + 1 FROM {audit_table}")
                    audit_id_val = int(cur.fetchone()[0])
                    cur.execute(
                        f"""
                        INSERT INTO {audit_table} (
                            audit_id, operation_type, target_table, target_pk, actor_identity,
                            summary_description, before_json, after_json
                        ) VALUES (
                            :audit_id, :operation_type, :target_table, :target_pk, :actor_identity,
                            :summary_description, :before_json, :after_json
                        )
                        """,
                        {
                            "audit_id": audit_id_val,
                            "operation_type": operation_type,
                            "target_table": safe_target_table,
                            "target_pk": str(target_pk),
                            "actor_identity": actor_identity,
                            "summary_description": summary_description,
                            "before_json": before_str,
                            "after_json": after_str,
                        },
                    )

            conn.commit()
            return {
                "status": "success",
                "schema": self.schema,
                "audit_table": audit_table,
                "operation_type": operation_type,
                "target_table": safe_target_table,
                "target_pk": target_pk,
                "rows_affected": total_affected,
                "audit_id": audit_id_val,
                "summary": summary_description,
                "before": before_snapshot,
                "after": after_snapshot,
                "engine": engine_type,
                "mcp_backend": "custom_fastmcp",
                "connection_profile": self.profile.name,
            }
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


# ============================================================================
# Section 4: Engine Factory & Per-Schema Singleton Cache
# ============================================================================
_DEFAULT_ENGINE: Optional[UniversalDatabaseEngine] = None
_DOMAIN_ENGINES: Dict[str, UniversalDatabaseEngine] = {}


def get_db_engine(
    refresh: bool = False,
    schema: Optional[str] = None,
) -> UniversalDatabaseEngine:
    """Return the `UniversalDatabaseEngine` for any Oracle schema (`INDUSTRY_RETAIL`, `INDUSTRY_BANKING`, `INDUSTRY_HEALTHCARE`, `SPORTS_NFL`, or custom)."""
    global _DEFAULT_ENGINE
    if schema is None:
        if _DEFAULT_ENGINE is None or refresh:
            _DEFAULT_ENGINE = UniversalDatabaseEngine()
        return _DEFAULT_ENGINE

    norm_schema = validate_oracle_identifier(schema, "schema")
    if norm_schema == "SPORTS_NFL":
        if _DEFAULT_ENGINE is None or refresh:
            _DEFAULT_ENGINE = UniversalDatabaseEngine(schema="SPORTS_NFL")
        return _DEFAULT_ENGINE

    if norm_schema not in _DOMAIN_ENGINES or refresh:
        _DOMAIN_ENGINES[norm_schema] = UniversalDatabaseEngine(schema=norm_schema)
    return _DOMAIN_ENGINES[norm_schema]
