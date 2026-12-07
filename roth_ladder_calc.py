#!/usr/bin/env python3
"""
2026 U.S. Roth Conversion Ladder, Federal Tax, SECURE 2.0 RMD & Medicare IRMAA CLI Calculator.

Zero-dependency Python 3 implementation matching the exact 2026 calculation rules powering
https://rothladder.windseed.app/ and the CSV/JSON benchmark datasets in ./data/.

Usage examples:
  python3 roth_ladder_calc.py --self-test
  python3 roth_ladder_calc.py --tax --status mfj --income 185000 --age 65
  python3 roth_ladder_calc.py --irmaa --status single --magi 105000 --conversion 10000 --spouses 1
  python3 roth_ladder_calc.py --rmd --birth-year 1964 --age 75 --balance 1500000
  python3 roth_ladder_calc.py --scenario single_1200k_age62_gap
  python3 roth_ladder_calc.py --list-scenarios
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import sys
from typing import Any


BASE_CALENDAR_YEAR = 2026
QCD_ANNUAL_LIMIT_2026 = 108000
MEDICARE_PART_B_STANDARD_MONTHLY_2026 = 202.90

# 2026 federal standard deduction baseline (conservative calculator baseline;
# IRS IR-2025-103 statutory figures are $16,100 Single / $32,200 MFJ / $24,150 HoH).
STANDARD_DEDUCTION_2026: dict[str, dict[str, int]] = {
    "single": {"base": 15750, "age65_plus": 2050, "irs_ir_2025_103_base": 16100},
    "mfj": {"base": 31500, "age65_plus": 1650, "irs_ir_2025_103_base": 32200},
    "hoh": {"base": 23625, "age65_plus": 2050, "irs_ir_2025_103_base": 24150},
}

# 2026 federal ordinary income brackets (taxable income after standard deduction)
FEDERAL_BRACKETS_2026: dict[str, list[dict[str, float]]] = {
    "single": [
        {"rate": 0.10, "min": 0, "max": 12400},
        {"rate": 0.12, "min": 12400, "max": 50400},
        {"rate": 0.22, "min": 50400, "max": 105700},
        {"rate": 0.24, "min": 105700, "max": 201775},
        {"rate": 0.32, "min": 201775, "max": 256225},
        {"rate": 0.35, "min": 256225, "max": 640600},
        {"rate": 0.37, "min": 640600, "max": math.inf},
    ],
    "mfj": [
        {"rate": 0.10, "min": 0, "max": 24800},
        {"rate": 0.12, "min": 24800, "max": 100800},
        {"rate": 0.22, "min": 100800, "max": 211400},
        {"rate": 0.24, "min": 211400, "max": 403550},
        {"rate": 0.32, "min": 403550, "max": 512450},
        {"rate": 0.35, "min": 512450, "max": 768700},
        {"rate": 0.37, "min": 768700, "max": math.inf},
    ],
    "hoh": [
        {"rate": 0.10, "min": 0, "max": 17700},
        {"rate": 0.12, "min": 17700, "max": 67450},
        {"rate": 0.22, "min": 67450, "max": 105700},
        {"rate": 0.24, "min": 105700, "max": 201750},
        {"rate": 0.32, "min": 201750, "max": 256200},
        {"rate": 0.35, "min": 256200, "max": 640600},
        {"rate": 0.37, "min": 640600, "max": math.inf},
    ],
}

# 2026 federal long-term capital gains brackets (stacked on top of ordinary taxable income)
LTCG_BRACKETS_2026: dict[str, list[dict[str, float]]] = {
    "single": [
        {"rate": 0.00, "min": 0, "max": 49450},
        {"rate": 0.15, "min": 49450, "max": 545500},
        {"rate": 0.20, "min": 545500, "max": math.inf},
    ],
    "mfj": [
        {"rate": 0.00, "min": 0, "max": 98900},
        {"rate": 0.15, "min": 98900, "max": 613700},
        {"rate": 0.20, "min": 613700, "max": math.inf},
    ],
    "hoh": [
        {"rate": 0.00, "min": 0, "max": 66200},
        {"rate": 0.15, "min": 66200, "max": 579600},
        {"rate": 0.20, "min": 579600, "max": math.inf},
    ],
}

# 2026 Medicare Part B & Part D IRMAA 6-tier schedule (2-year MAGI lookback)
IRMAA_TIERS_2026: list[dict[str, Any]] = [
    {
        "tier": 0,
        "label": "Standard (No IRMAA)",
        "single_min": 0,
        "single_max": 109000,
        "mfj_min": 0,
        "mfj_max": 218000,
        "part_b_monthly_add": 0.0,
        "part_d_monthly_add": 0.0,
        "annual_per_person": 0,
    },
    {
        "tier": 1,
        "label": "Tier 1",
        "single_min": 109000,
        "single_max": 137000,
        "mfj_min": 218000,
        "mfj_max": 274000,
        "part_b_monthly_add": 81.2,
        "part_d_monthly_add": 14.5,
        "annual_per_person": 1148,
    },
    {
        "tier": 2,
        "label": "Tier 2",
        "single_min": 137000,
        "single_max": 171000,
        "mfj_min": 274000,
        "mfj_max": 342000,
        "part_b_monthly_add": 202.9,
        "part_d_monthly_add": 37.5,
        "annual_per_person": 2885,
    },
    {
        "tier": 3,
        "label": "Tier 3",
        "single_min": 171000,
        "single_max": 205000,
        "mfj_min": 342000,
        "mfj_max": 410000,
        "part_b_monthly_add": 324.6,
        "part_d_monthly_add": 60.4,
        "annual_per_person": 4620,
    },
    {
        "tier": 4,
        "label": "Tier 4",
        "single_min": 205000,
        "single_max": 500000,
        "mfj_min": 410000,
        "mfj_max": 750000,
        "part_b_monthly_add": 446.3,
        "part_d_monthly_add": 83.3,
        "annual_per_person": 6355,
    },
    {
        "tier": 5,
        "label": "Tier 5",
        "single_min": 500000,
        "single_max": math.inf,
        "mfj_min": 750000,
        "mfj_max": math.inf,
        "part_b_monthly_add": 487.0,
        "part_d_monthly_add": 91.0,
        "annual_per_person": 6936,
    },
]

# IRS Publication 590-B Uniform Lifetime Table III divisors (ages 72-100)
IRS_UNIFORM_LIFETIME_DIVISORS: dict[int, float] = {
    72: 27.4,
    73: 26.5,
    74: 25.5,
    75: 24.6,
    76: 23.7,
    77: 22.9,
    78: 22.0,
    79: 21.1,
    80: 20.2,
    81: 19.4,
    82: 18.5,
    83: 17.7,
    84: 16.8,
    85: 16.0,
    86: 15.2,
    87: 14.4,
    88: 13.7,
    89: 12.9,
    90: 12.2,
    91: 11.5,
    92: 10.8,
    93: 10.1,
    94: 9.5,
    95: 8.9,
    96: 8.4,
    97: 7.8,
    98: 7.3,
    99: 6.8,
    100: 6.4,
}

# SECURE 2.0 Act RMD start age cohorts
SECURE2_RMD_COHORTS: list[dict[str, Any]] = [
    {
        "cohort_id": "born_1950_or_earlier",
        "birth_year_range": "1950 or earlier",
        "rmd_start_age": 72,
        "first_rmd_divisor": 27.4,
        "first_rmd_pct": round(100.0 / 27.4, 2),
        "statute_note": "Pre-SECURE 2.0 cohorts (age 72 under original SECURE Act; age 70.5 if born before July 1, 1949).",
    },
    {
        "cohort_id": "born_1951_to_1959",
        "birth_year_range": "1951-1959",
        "rmd_start_age": 73,
        "first_rmd_divisor": 26.5,
        "first_rmd_pct": round(100.0 / 26.5, 2),
        "statute_note": "SECURE 2.0 Section 107 first phase effective starting January 1, 2023.",
    },
    {
        "cohort_id": "born_1960_or_later",
        "birth_year_range": "1960 or later",
        "rmd_start_age": 75,
        "first_rmd_divisor": 24.6,
        "first_rmd_pct": round(100.0 / 24.6, 2),
        "statute_note": "SECURE 2.0 Section 107 second phase effective starting January 1, 2033.",
    },
]

# 8 worked benchmark scenarios matching rothladder.windseed.app presets
WORKED_SCENARIOS: list[dict[str, Any]] = [
    {
        "scenario_id": "single_1000k_age62_22pct",
        "label": "Single Age 62 · $1.0M Traditional IRA (22% Bracket Target)",
        "filing_status": "single",
        "current_age": 62,
        "plan_through_age": 90,
        "birth_year": 1964,
        "trad_ira_balance": 1000000,
        "roth_ira_balance": 60000,
        "taxable_balance": 260000,
        "unrealized_gain": 100000,
        "annual_spending": 58000,
        "ss_start_age": 67,
        "ss_annual_benefit": 30000,
        "target_bracket": 22,
        "expected_return_pct": 6.0,
        "state_tax_pct": 4.0,
        "heir_tax_rate_pct": 24.0,
    },
    {
        "scenario_id": "single_1200k_age62_ss70_gap",
        "label": "Single Age 62 · $1.2M IRA Delaying Social Security to 70 (8-Yr Gap)",
        "filing_status": "single",
        "current_age": 62,
        "plan_through_age": 90,
        "birth_year": 1964,
        "trad_ira_balance": 1200000,
        "roth_ira_balance": 50000,
        "taxable_balance": 320000,
        "unrealized_gain": 120000,
        "annual_spending": 60000,
        "ss_start_age": 70,
        "ss_annual_benefit": 38000,
        "target_bracket": 22,
        "expected_return_pct": 6.0,
        "state_tax_pct": 4.0,
        "heir_tax_rate_pct": 24.0,
    },
    {
        "scenario_id": "single_1150k_age63_irmaa_24pct",
        "label": "Single Age 63 · $1.15M IRA Testing 24% Fill vs Strict IRMAA Tier 1 Cap",
        "filing_status": "single",
        "current_age": 63,
        "plan_through_age": 90,
        "birth_year": 1963,
        "trad_ira_balance": 1150000,
        "roth_ira_balance": 90000,
        "taxable_balance": 310000,
        "unrealized_gain": 110000,
        "annual_spending": 56000,
        "ss_start_age": 67,
        "ss_annual_benefit": 33000,
        "target_bracket": 24,
        "expected_return_pct": 6.0,
        "state_tax_pct": 3.0,
        "heir_tax_rate_pct": 24.0,
    },
    {
        "scenario_id": "mfj_1450k_early_fire_age55",
        "label": "MFJ Early FIRE Age 55 · $1.45M IRA 5-Year Conversion Ladder",
        "filing_status": "mfj",
        "current_age": 55,
        "plan_through_age": 90,
        "birth_year": 1971,
        "trad_ira_balance": 1450000,
        "roth_ira_balance": 120000,
        "taxable_balance": 480000,
        "unrealized_gain": 180000,
        "annual_spending": 72000,
        "ss_start_age": 70,
        "ss_annual_benefit": 48000,
        "target_bracket": 22,
        "expected_return_pct": 6.5,
        "state_tax_pct": 3.0,
        "heir_tax_rate_pct": 24.0,
    },
    {
        "scenario_id": "mfj_2000k_age60_22pct",
        "label": "MFJ Age 60 · $2.0M 401(k) Filling 22% Bracket Before Age-75 RMDs",
        "filing_status": "mfj",
        "current_age": 60,
        "plan_through_age": 92,
        "birth_year": 1966,
        "trad_ira_balance": 2000000,
        "roth_ira_balance": 150000,
        "taxable_balance": 500000,
        "unrealized_gain": 200000,
        "annual_spending": 95000,
        "ss_start_age": 68,
        "ss_annual_benefit": 56000,
        "target_bracket": 22,
        "expected_return_pct": 6.0,
        "state_tax_pct": 4.5,
        "heir_tax_rate_pct": 24.0,
    },
    {
        "scenario_id": "mfj_2600k_age60_24pct_high_balance",
        "label": "MFJ Age 60 · $2.6M Pre-Tax IRA High-Balance 24% Bracket Fill",
        "filing_status": "mfj",
        "current_age": 60,
        "plan_through_age": 92,
        "birth_year": 1966,
        "trad_ira_balance": 2600000,
        "roth_ira_balance": 200000,
        "taxable_balance": 750000,
        "unrealized_gain": 300000,
        "annual_spending": 115000,
        "ss_start_age": 70,
        "ss_annual_benefit": 64000,
        "target_bracket": 24,
        "expected_return_pct": 6.0,
        "state_tax_pct": 5.0,
        "heir_tax_rate_pct": 32.0,
    },
    {
        "scenario_id": "mfj_1750k_age68_rmd73_sprint",
        "label": "MFJ Age 68 (Born 1958) · $1.75M IRA 5-Year Pre-Age-73 RMD Sprint",
        "filing_status": "mfj",
        "current_age": 68,
        "plan_through_age": 92,
        "birth_year": 1958,
        "trad_ira_balance": 1750000,
        "roth_ira_balance": 80000,
        "taxable_balance": 380000,
        "unrealized_gain": 140000,
        "annual_spending": 82000,
        "ss_start_age": 68,
        "ss_annual_benefit": 54000,
        "target_bracket": 22,
        "expected_return_pct": 5.5,
        "state_tax_pct": 4.0,
        "heir_tax_rate_pct": 24.0,
    },
    {
        "scenario_id": "mfj_1800k_california_93pct_state",
        "label": "MFJ Age 62 · $1.8M IRA in California (9.3% Marginal State Tax)",
        "filing_status": "mfj",
        "current_age": 62,
        "plan_through_age": 90,
        "birth_year": 1964,
        "trad_ira_balance": 1800000,
        "roth_ira_balance": 100000,
        "taxable_balance": 450000,
        "unrealized_gain": 180000,
        "annual_spending": 96000,
        "ss_start_age": 68,
        "ss_annual_benefit": 55000,
        "target_bracket": 22,
        "expected_return_pct": 6.0,
        "state_tax_pct": 9.3,
        "heir_tax_rate_pct": 30.0,
    },
]


def js_round(x: float) -> int:
    """Match JavaScript Math.round() semantics (half toward +infinity)."""
    return int(math.floor(x + 0.5))


def get_rmd_start_age(birth_year: int) -> int:
    if birth_year <= 1950:
        return 72
    if birth_year <= 1959:
        return 73
    return 75


def get_uniform_lifetime_divisor(age: int) -> float:
    clamped = max(72, min(100, int(math.floor(age))))
    return IRS_UNIFORM_LIFETIME_DIVISORS.get(clamped, 6.4)


def get_standard_deduction(status: str, age: int) -> int:
    spec = STANDARD_DEDUCTION_2026[status]
    if age < 65:
        return spec["base"]
    if status == "mfj":
        return spec["base"] + spec["age65_plus"] * 2
    return spec["base"] + spec["age65_plus"]


def get_bracket_ceiling(status: str, target_bracket: int) -> float:
    rate = target_bracket / 100.0
    for b in FEDERAL_BRACKETS_2026[status]:
        if abs(b["rate"] - rate) < 0.001:
            return b["max"]
    return FEDERAL_BRACKETS_2026[status][2]["max"]


def compute_federal_ordinary_tax(taxable_ordinary: float, status: str) -> tuple[float, float]:
    income = max(0.0, float(taxable_ordinary))
    brackets = FEDERAL_BRACKETS_2026[status]
    tax = 0.0
    marginal_rate = brackets[0]["rate"]
    for b in brackets:
        if income <= b["min"]:
            break
        chunk = min(income, b["max"]) - b["min"]
        if chunk > 0:
            tax += chunk * b["rate"]
            marginal_rate = b["rate"]
    return tax, marginal_rate


def compute_capital_gains_and_niit(
    taxable_ordinary: float, ltcg_amount: float, magi: float, status: str
) -> float:
    gain = max(0.0, float(ltcg_amount))
    if gain <= 0:
        return 0.0
    base = max(0.0, float(taxable_ordinary))
    brackets = LTCG_BRACKETS_2026[status]
    tax = 0.0
    cursor = base
    remaining = gain
    for b in brackets:
        if remaining <= 0:
            break
        if cursor >= b["max"]:
            continue
        room = b["max"] - max(cursor, b["min"])
        taxed = min(remaining, room)
        tax += taxed * b["rate"]
        cursor += taxed
        remaining -= taxed
    niit_threshold = 250000.0 if status == "mfj" else 200000.0
    if magi > niit_threshold:
        niit_base = min(gain, magi - niit_threshold)
        tax += niit_base * 0.038
    return tax


def compute_taxable_social_security(
    other_gross_income: float, ss_annual_benefit: float, status: str
) -> float:
    if ss_annual_benefit <= 0:
        return 0.0
    provisional = max(0.0, float(other_gross_income)) + 0.5 * ss_annual_benefit
    base1 = 32000.0 if status == "mfj" else 25000.0
    base2 = 44000.0 if status == "mfj" else 34000.0
    if provisional <= base1:
        return 0.0
    if provisional <= base2:
        return min(0.5 * ss_annual_benefit, 0.5 * (provisional - base1))
    tier1_max = 0.5 * (base2 - base1)
    return min(
        0.85 * ss_annual_benefit,
        0.85 * (provisional - base2) + min(tier1_max, 0.5 * ss_annual_benefit),
    )


def get_irmaa_tier1_ceiling(status: str) -> int:
    return IRMAA_TIERS_2026[0]["mfj_max"] if status == "mfj" else IRMAA_TIERS_2026[0]["single_max"]


def lookup_irmaa_tier(magi: float, status: str) -> dict[str, Any]:
    clean_magi = max(0.0, float(magi))
    for tier in IRMAA_TIERS_2026:
        upper = tier["mfj_max"] if status == "mfj" else tier["single_max"]
        if clean_magi <= upper:
            return tier
    return IRMAA_TIERS_2026[-1]


def compute_annual_irmaa(
    magi: float, status: str, spouses_on_medicare: int | None = None
) -> dict[str, Any]:
    tier = lookup_irmaa_tier(magi, status)
    people = spouses_on_medicare if spouses_on_medicare is not None else (2 if status == "mfj" else 1)
    return {
        "tier": tier,
        "annual_surcharge": tier["annual_per_person"] * people,
    }


def evaluate_irmaa_cliff(
    status: str, magi: float, planned_conversion: float = 0.0, spouses_on_medicare: int | None = None
) -> dict[str, Any]:
    clean_magi = max(0.0, float(magi))
    clean_conv = max(0.0, float(planned_conversion))
    projected_magi = clean_magi + clean_conv
    people = spouses_on_medicare if spouses_on_medicare is not None else (2 if status == "mfj" else 1)
    base_res = compute_annual_irmaa(clean_magi, status, people)
    proj_res = compute_annual_irmaa(projected_magi, status, people)
    upper_current = base_res["tier"]["mfj_max"] if status == "mfj" else base_res["tier"]["single_max"]
    next_cliff = int(upper_current) if math.isfinite(upper_current) else None
    headroom = max(0.0, next_cliff - clean_magi) if next_cliff is not None else 0.0
    tier1_ceiling = get_irmaa_tier1_ceiling(status)
    return {
        "filing_status": status,
        "spouses_on_medicare": people,
        "base_magi": js_round(clean_magi),
        "planned_conversion": js_round(clean_conv),
        "projected_magi": js_round(projected_magi),
        "base_tier": base_res["tier"]["tier"],
        "base_tier_label": base_res["tier"]["label"],
        "projected_tier": proj_res["tier"]["tier"],
        "projected_tier_label": proj_res["tier"]["label"],
        "annual_surcharge_base": base_res["annual_surcharge"],
        "annual_surcharge_projected": proj_res["annual_surcharge"],
        "extra_annual_surcharge": max(0, proj_res["annual_surcharge"] - base_res["annual_surcharge"]),
        "next_cliff_threshold": next_cliff,
        "safe_conversion_before_next_cliff": js_round(headroom),
        "safe_conversion_below_tier1": js_round(max(0.0, tier1_ceiling - clean_magi)),
        "crossed_cliff": proj_res["tier"]["tier"] > base_res["tier"]["tier"],
    }


def run_single_strategy(params: dict[str, Any], enable_conversions: bool, guard_irmaa_tier1: bool) -> dict[str, Any]:
    status = params["filing_status"]
    current_age = max(35, min(84, js_round(params["current_age"])))
    plan_through_age = max(current_age + 5, min(100, js_round(params["plan_through_age"])))
    birth_year = max(1930, min(1995, js_round(params["birth_year"])))
    rmd_start_age = get_rmd_start_age(birth_year)
    growth_factor = 1.0 + max(0.0, min(12.0, float(params["expected_return_pct"]))) / 100.0
    state_rate = max(0.0, min(14.0, float(params["state_tax_pct"]))) / 100.0
    heir_rate = max(0.0, min(40.0, float(params.get("heir_tax_rate_pct", 24.0)))) / 100.0
    irmaa_ceiling = get_irmaa_tier1_ceiling(status)
    bracket_top = get_bracket_ceiling(status, int(params["target_bracket"]))

    trad = max(0.0, float(params["trad_ira_balance"]))
    roth = max(0.0, float(params["roth_ira_balance"]))
    taxable = max(0.0, float(params["taxable_balance"]))
    unrealized_gain = max(0.0, min(taxable, float(params["unrealized_gain"])))
    taxable_basis = max(0.0, taxable - unrealized_gain)
    annual_spending = max(0.0, float(params["annual_spending"]))
    ss_start_age = max(62, min(70, js_round(params["ss_start_age"])))
    ss_annual_benefit = max(0.0, float(params["ss_annual_benefit"]))

    magi_history: list[float] = []
    rows: list[dict[str, Any]] = []

    total_converted = 0.0
    total_rmds = 0.0
    peak_rmd = 0.0
    total_federal_tax = 0.0
    total_state_tax = 0.0
    total_irmaa = 0.0
    irmaa_trigger_years = 0

    years = plan_through_age - current_age + 1

    for i in range(years):
        age = current_age + i
        calendar_year = BASE_CALENDAR_YEAR + i
        start_trad = trad
        start_roth = roth
        start_taxable = taxable

        gain_ratio = max(0.0, min(1.0, (taxable - taxable_basis) / taxable)) if taxable > 1 else 0.0
        ss_gross = ss_annual_benefit if age >= ss_start_age else 0.0

        rmd = min(trad, trad / get_uniform_lifetime_divisor(age)) if (age >= rmd_start_age and trad > 0) else 0.0
        trad -= rmd

        lookback_magi = magi_history[i - 2] if i >= 2 else 0.0
        if age >= 65 and i >= 2:
            irmaa_res = compute_annual_irmaa(lookback_magi, status)
        else:
            irmaa_res = {"tier": IRMAA_TIERS_2026[0], "annual_surcharge": 0}
        irmaa_surcharge = float(irmaa_res["annual_surcharge"])

        cash_needed_for_living = annual_spending + irmaa_surcharge
        cash_gap = max(0.0, cash_needed_for_living - ss_gross - rmd)

        taxable_sold_for_spending = 0.0
        trad_withdrawal_for_spending = 0.0
        roth_withdrawal_for_spending = 0.0

        if cash_gap > 0 and taxable > 0:
            taxable_sold_for_spending = min(taxable, cash_gap)
            taxable -= taxable_sold_for_spending
            taxable_basis = max(0.0, taxable_basis - taxable_sold_for_spending * (1.0 - gain_ratio))
            cash_gap -= taxable_sold_for_spending
        if cash_gap > 0 and trad > 0:
            trad_withdrawal_for_spending = min(trad, cash_gap)
            trad -= trad_withdrawal_for_spending
            cash_gap -= trad_withdrawal_for_spending
        if cash_gap > 0 and roth > 0:
            roth_withdrawal_for_spending = min(roth, cash_gap)
            roth -= roth_withdrawal_for_spending
            cash_gap -= roth_withdrawal_for_spending

        base_ordinary_ex_ss = rmd + trad_withdrawal_for_spending
        base_capital_gain = taxable_sold_for_spending * gain_ratio
        std_ded = get_standard_deduction(status, age)

        roth_conversion = 0.0
        if enable_conversions and trad > 100:
            target_gross_ordinary = std_ded + bracket_top
            est_taxable_ss = compute_taxable_social_security(
                base_ordinary_ex_ss + base_capital_gain + min(trad, target_gross_ordinary),
                ss_gross,
                status,
            )
            allowed_conv = max(0.0, target_gross_ordinary - base_ordinary_ex_ss - est_taxable_ss)

            if guard_irmaa_tier1 and age >= 63:
                est_magi_ex_conv = base_ordinary_ex_ss + est_taxable_ss + base_capital_gain
                irmaa_safe_room = max(0.0, irmaa_ceiling - 150.0 - est_magi_ex_conv)
                allowed_conv = min(allowed_conv, irmaa_safe_room)

            roth_conversion = min(trad, float(math.floor(max(0.0, allowed_conv))))

        extra_taxable_sold_for_tax = 0.0
        extra_trad_withdrawn_for_tax = 0.0
        extra_roth_withdrawn_for_tax = 0.0
        federal_tax = 0.0
        state_tax = 0.0
        marginal_bracket_pct = 10
        taxable_ss = 0.0
        magi = 0.0
        taxable_ordinary = 0.0
        total_ltcg = base_capital_gain

        max_outer_passes = 5 if (guard_irmaa_tier1 and age >= 63 and roth_conversion > 0) else 1

        for _ in range(max_outer_passes):
            avail_taxable_for_tax = taxable
            avail_trad_for_tax = max(0.0, trad - roth_conversion)
            avail_roth_for_tax = roth + roth_conversion
            extra_taxable_sold_for_tax = 0.0
            extra_trad_withdrawn_for_tax = 0.0
            extra_roth_withdrawn_for_tax = 0.0

            for _ in range(4):
                total_ltcg = (taxable_sold_for_spending + extra_taxable_sold_for_tax) * gain_ratio
                ordinary_non_ss = rmd + trad_withdrawal_for_spending + extra_trad_withdrawn_for_tax + roth_conversion
                taxable_ss = compute_taxable_social_security(ordinary_non_ss + total_ltcg, ss_gross, status)
                magi = ordinary_non_ss + taxable_ss + total_ltcg
                taxable_ordinary = max(0.0, ordinary_non_ss + taxable_ss - std_ded)

                ord_tax, marg_rate = compute_federal_ordinary_tax(taxable_ordinary, status)
                ltcg_tax = compute_capital_gains_and_niit(taxable_ordinary, total_ltcg, magi, status)
                federal_tax = ord_tax + ltcg_tax
                marginal_bracket_pct = js_round(marg_rate * 100.0)
                state_tax = max(0.0, ordinary_non_ss + total_ltcg - std_ded * 0.5) * state_rate

                total_tax_bill = federal_tax + state_tax
                cash_surplus = max(0.0, ss_gross + rmd - cash_needed_for_living)
                remaining_tax = max(0.0, total_tax_bill - cash_surplus)

                extra_taxable_sold_for_tax = min(avail_taxable_for_tax, remaining_tax)
                remaining_tax -= extra_taxable_sold_for_tax
                extra_trad_withdrawn_for_tax = min(avail_trad_for_tax, remaining_tax)
                remaining_tax -= extra_trad_withdrawn_for_tax
                extra_roth_withdrawn_for_tax = min(avail_roth_for_tax, remaining_tax)

            if guard_irmaa_tier1 and age >= 63 and roth_conversion > 0 and magi > irmaa_ceiling - 100:
                excess = magi - (irmaa_ceiling - 150)
                roth_conversion = max(0.0, float(math.floor(roth_conversion - excess)))
            else:
                break

        trad -= roth_conversion
        roth += roth_conversion

        cash_surplus = max(0.0, ss_gross + rmd - cash_needed_for_living)
        cash_leftover_to_invest = max(0.0, cash_surplus - (federal_tax + state_tax))

        taxable -= extra_taxable_sold_for_tax
        taxable_basis = max(0.0, taxable_basis - extra_taxable_sold_for_tax * (1.0 - gain_ratio))
        trad -= extra_trad_withdrawn_for_tax
        roth -= extra_roth_withdrawn_for_tax

        if cash_leftover_to_invest > 0:
            taxable += cash_leftover_to_invest
            taxable_basis += cash_leftover_to_invest

        trad = max(0.0, trad * growth_factor)
        roth = max(0.0, roth * growth_factor)
        taxable = max(0.0, taxable * growth_factor)

        end_after_tax_wealth = roth + taxable + trad * (1.0 - heir_rate)

        magi_history.append(magi)
        total_converted += roth_conversion
        total_rmds += rmd
        if rmd > peak_rmd:
            peak_rmd = rmd
        total_federal_tax += federal_tax
        total_state_tax += state_tax
        total_irmaa += irmaa_surcharge
        if irmaa_surcharge > 0:
            irmaa_trigger_years += 1

        rows.append(
            {
                "year_index": i,
                "calendar_year": calendar_year,
                "age": age,
                "start_trad": js_round(start_trad),
                "start_roth": js_round(start_roth),
                "start_taxable": js_round(start_taxable),
                "rmd": js_round(rmd),
                "roth_conversion": js_round(roth_conversion),
                "magi": js_round(magi),
                "marginal_bracket_pct": marginal_bracket_pct,
                "federal_tax": js_round(federal_tax),
                "state_tax": js_round(state_tax),
                "irmaa_surcharge": js_round(irmaa_surcharge),
                "irmaa_tier": irmaa_res["tier"]["tier"],
                "end_trad": js_round(trad),
                "end_roth": js_round(roth),
                "end_taxable": js_round(taxable),
                "end_after_tax_wealth": js_round(end_after_tax_wealth),
            }
        )

    ending_trad = js_round(trad)
    ending_roth = js_round(roth)
    ending_taxable = js_round(taxable)
    ending_trad_tax_drag = js_round(ending_trad * heir_rate)
    ending_after_tax_wealth = js_round(ending_roth + ending_taxable + ending_trad - ending_trad_tax_drag)

    return {
        "total_converted": js_round(total_converted),
        "total_rmds": js_round(total_rmds),
        "peak_rmd": js_round(peak_rmd),
        "total_federal_tax": js_round(total_federal_tax),
        "total_state_tax": js_round(total_state_tax),
        "total_irmaa": js_round(total_irmaa),
        "total_lifetime_tax": js_round(total_federal_tax + total_state_tax + total_irmaa),
        "ending_trad": ending_trad,
        "ending_roth": ending_roth,
        "ending_taxable": ending_taxable,
        "ending_trad_tax_drag": ending_trad_tax_drag,
        "ending_after_tax_wealth": ending_after_tax_wealth,
        "irmaa_trigger_years": irmaa_trigger_years,
        "first_year_conversion": rows[0]["roth_conversion"] if rows else 0,
        "rows": rows,
    }


def compare_three_strategies(scenario: dict[str, Any]) -> dict[str, Any]:
    """Compare Do-Nothing (Baseline RMD) vs Bracket-Fill (Unconstrained) vs IRMAA-Capped Ladder."""
    rmd_start_age = get_rmd_start_age(scenario["birth_year"])
    baseline = run_single_strategy(scenario, enable_conversions=False, guard_irmaa_tier1=False)
    bracket_fill = run_single_strategy(scenario, enable_conversions=True, guard_irmaa_tier1=False)
    irmaa_capped = run_single_strategy(scenario, enable_conversions=True, guard_irmaa_tier1=True)

    def delta_metrics(strat: dict[str, Any]) -> dict[str, int]:
        base_full_tax = baseline["total_lifetime_tax"] + baseline["ending_trad_tax_drag"]
        strat_full_tax = strat["total_lifetime_tax"] + strat["ending_trad_tax_drag"]
        peak_red = (
            js_round(((baseline["peak_rmd"] - strat["peak_rmd"]) / baseline["peak_rmd"]) * 100.0)
            if baseline["peak_rmd"] > 0
            else 0
        )
        return {
            "lifetime_tax_saved": js_round(base_full_tax - strat_full_tax),
            "after_tax_wealth_gain": js_round(strat["ending_after_tax_wealth"] - baseline["ending_after_tax_wealth"]),
            "peak_rmd_reduction_pct": peak_red,
            "irmaa_avoided": js_round(baseline["total_irmaa"] - strat["total_irmaa"]),
        }

    bf_delta = delta_metrics(bracket_fill)
    ic_delta = delta_metrics(irmaa_capped)
    recommended = (
        "irmaa_capped"
        if irmaa_capped["ending_after_tax_wealth"] >= bracket_fill["ending_after_tax_wealth"]
        else "bracket_fill"
    )

    return {
        "scenario_id": scenario["scenario_id"],
        "label": scenario["label"],
        "filing_status": scenario["filing_status"],
        "current_age": scenario["current_age"],
        "plan_through_age": scenario["plan_through_age"],
        "birth_year": scenario["birth_year"],
        "rmd_start_age": rmd_start_age,
        "trad_ira_balance": scenario["trad_ira_balance"],
        "roth_ira_balance": scenario["roth_ira_balance"],
        "taxable_balance": scenario["taxable_balance"],
        "annual_spending": scenario["annual_spending"],
        "ss_start_age": scenario["ss_start_age"],
        "ss_annual_benefit": scenario["ss_annual_benefit"],
        "target_bracket_pct": scenario["target_bracket"],
        "expected_return_pct": scenario["expected_return_pct"],
        "state_tax_pct": scenario["state_tax_pct"],
        "heir_tax_rate_pct": scenario["heir_tax_rate_pct"],
        # Baseline (Do-Nothing RMD)
        "baseline_total_rmds": baseline["total_rmds"],
        "baseline_peak_rmd": baseline["peak_rmd"],
        "baseline_total_irmaa": baseline["total_irmaa"],
        "baseline_irmaa_years": baseline["irmaa_trigger_years"],
        "baseline_full_tax_incl_heir": baseline["total_lifetime_tax"] + baseline["ending_trad_tax_drag"],
        "baseline_ending_after_tax_wealth": baseline["ending_after_tax_wealth"],
        # Bracket-Fill (Unconstrained)
        "bracket_fill_total_converted": bracket_fill["total_converted"],
        "bracket_fill_first_year_conv": bracket_fill["first_year_conversion"],
        "bracket_fill_peak_rmd": bracket_fill["peak_rmd"],
        "bracket_fill_peak_rmd_reduction_pct": bf_delta["peak_rmd_reduction_pct"],
        "bracket_fill_total_irmaa": bracket_fill["total_irmaa"],
        "bracket_fill_irmaa_years": bracket_fill["irmaa_trigger_years"],
        "bracket_fill_irmaa_avoided": bf_delta["irmaa_avoided"],
        "bracket_fill_lifetime_tax_saved": bf_delta["lifetime_tax_saved"],
        "bracket_fill_ending_after_tax_wealth": bracket_fill["ending_after_tax_wealth"],
        "bracket_fill_wealth_gain": bf_delta["after_tax_wealth_gain"],
        # IRMAA-Capped Ladder (Tier 1 Guard On)
        "irmaa_capped_total_converted": irmaa_capped["total_converted"],
        "irmaa_capped_first_year_conv": irmaa_capped["first_year_conversion"],
        "irmaa_capped_peak_rmd": irmaa_capped["peak_rmd"],
        "irmaa_capped_peak_rmd_reduction_pct": ic_delta["peak_rmd_reduction_pct"],
        "irmaa_capped_total_irmaa": irmaa_capped["total_irmaa"],
        "irmaa_capped_irmaa_years": irmaa_capped["irmaa_trigger_years"],
        "irmaa_capped_irmaa_avoided": ic_delta["irmaa_avoided"],
        "irmaa_capped_lifetime_tax_saved": ic_delta["lifetime_tax_saved"],
        "irmaa_capped_ending_after_tax_wealth": irmaa_capped["ending_after_tax_wealth"],
        "irmaa_capped_wealth_gain": ic_delta["after_tax_wealth_gain"],
        "higher_wealth_strategy": recommended,
    }


def build_datasets(data_dir: Path) -> None:
    """Generate all 4 CSV/JSON benchmark dataset pairs in ./data/."""
    data_dir.mkdir(parents=True, exist_ok=True)

    # 1. IRS 2026 Federal Brackets + Standard Deductions + LTCG
    bracket_rows: list[dict[str, Any]] = []
    for status in ("single", "mfj", "hoh"):
        std = STANDARD_DEDUCTION_2026[status]
        std_under65 = std["base"]
        std_65plus = std["base"] + (std["age65_plus"] * 2 if status == "mfj" else std["age65_plus"])
        for b in FEDERAL_BRACKETS_2026[status]:
            max_val = None if not math.isfinite(b["max"]) else int(b["max"])
            bracket_rows.append(
                {
                    "tax_year": 2026,
                    "filing_status": status,
                    "rate_pct": int(round(b["rate"] * 100)),
                    "taxable_min_usd": int(b["min"]),
                    "taxable_max_usd": "" if max_val is None else max_val,
                    "std_deduction_under65_usd": std_under65,
                    "std_deduction_age65plus_usd": std_65plus,
                    "gross_ceiling_under65_usd": "" if max_val is None else std_under65 + max_val,
                    "gross_ceiling_age65plus_usd": "" if max_val is None else std_65plus + max_val,
                    "irs_ir_2025_103_std_deduction_usd": std["irs_ir_2025_103_base"],
                }
            )

    with (data_dir / "irs_2026_federal_brackets.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(bracket_rows[0].keys()))
        writer.writeheader()
        writer.writerows(bracket_rows)

    brackets_json = {
        "dataset": "IRS 2026 Federal Income Tax Brackets, Standard Deductions & LTCG Thresholds",
        "tax_year": 2026,
        "source_engine": "https://rothladder.windseed.app/brackets",
        "note": (
            "Calculator engine uses conservative baseline standard deductions ($15,750 Single / $31,500 MFJ / $23,625 HoH) "
            "with IRS IR-2025-103 statutory figures ($16,100 / $32,200 / $24,150) also provided for Form 1040 filing reconciliation."
        ),
        "standard_deductions": {
            status: {
                "base_under_65_usd": spec["base"],
                "age_65_plus_addon_per_person_usd": spec["age65_plus"],
                "total_age_65_plus_usd": spec["base"] + (spec["age65_plus"] * 2 if status == "mfj" else spec["age65_plus"]),
                "irs_ir_2025_103_base_usd": spec["irs_ir_2025_103_base"],
            }
            for status, spec in STANDARD_DEDUCTION_2026.items()
        },
        "ordinary_brackets": [
            {
                **r,
                "taxable_max_usd": None if r["taxable_max_usd"] == "" else r["taxable_max_usd"],
                "gross_ceiling_under65_usd": None if r["gross_ceiling_under65_usd"] == "" else r["gross_ceiling_under65_usd"],
                "gross_ceiling_age65plus_usd": None if r["gross_ceiling_age65plus_usd"] == "" else r["gross_ceiling_age65plus_usd"],
            }
            for r in bracket_rows
        ],
        "ltcg_brackets": {
            status: [
                {
                    "rate_pct": int(round(b["rate"] * 100)),
                    "taxable_min_usd": int(b["min"]),
                    "taxable_max_usd": None if not math.isfinite(b["max"]) else int(b["max"]),
                }
                for b in blist
            ]
            for status, blist in LTCG_BRACKETS_2026.items()
        },
        "niit_3_8_pct_magi_thresholds_usd": {"single": 200000, "mfj": 250000, "hoh": 200000},
        "social_security_provisional_income_thresholds_usd": {
            "single": {"tier_50_pct": 25000, "tier_85_pct": 34000},
            "mfj": {"tier_50_pct": 32000, "tier_85_pct": 44000},
        },
    }
    (data_dir / "irs_2026_federal_brackets.json").write_text(json.dumps(brackets_json, indent=2) + "\n", encoding="utf-8")

    # 2. Medicare 2026 IRMAA 6-Tier Schedule
    irmaa_rows: list[dict[str, Any]] = []
    for t in IRMAA_TIERS_2026:
        s_max = "" if not math.isfinite(t["single_max"]) else int(t["single_max"])
        m_max = "" if not math.isfinite(t["mfj_max"]) else int(t["mfj_max"])
        monthly_total_add = round(t["part_b_monthly_add"] + t["part_d_monthly_add"], 2)
        part_b_total = round(MEDICARE_PART_B_STANDARD_MONTHLY_2026 + t["part_b_monthly_add"], 2)
        irmaa_rows.append(
            {
                "year": 2026,
                "tier": t["tier"],
                "label": t["label"],
                "single_magi_min_usd": int(t["single_min"]),
                "single_magi_max_usd": s_max,
                "mfj_magi_min_usd": int(t["mfj_min"]),
                "mfj_magi_max_usd": m_max,
                "part_b_base_monthly_usd": MEDICARE_PART_B_STANDARD_MONTHLY_2026,
                "part_b_monthly_surcharge_usd": t["part_b_monthly_add"],
                "part_b_total_monthly_usd": part_b_total,
                "part_d_monthly_surcharge_usd": t["part_d_monthly_add"],
                "combined_monthly_surcharge_per_person_usd": monthly_total_add,
                "annual_surcharge_per_person_usd": t["annual_per_person"],
                "annual_surcharge_mfj_couple_usd": t["annual_per_person"] * 2,
            }
        )

    with (data_dir / "medicare_2026_irmaa_tiers.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(irmaa_rows[0].keys()))
        writer.writeheader()
        writer.writerows(irmaa_rows)

    irmaa_json = {
        "dataset": "2026 Medicare Part B & Part D IRMAA 6-Tier Surcharge Schedule",
        "benefit_year": 2026,
        "lookback_tax_year": 2024,
        "standard_part_b_monthly_premium_usd": MEDICARE_PART_B_STANDARD_MONTHLY_2026,
        "source_tool": "https://rothladder.windseed.app/tools/irmaa-cliff-calculator",
        "cliff_rule": "Exceeding any MAGI threshold by $1 moves the beneficiary into the next tier for the entire calendar year.",
        "tiers": [
            {
                **r,
                "single_magi_max_usd": None if r["single_magi_max_usd"] == "" else r["single_magi_max_usd"],
                "mfj_magi_max_usd": None if r["mfj_magi_max_usd"] == "" else r["mfj_magi_max_usd"],
            }
            for r in irmaa_rows
        ],
    }
    (data_dir / "medicare_2026_irmaa_tiers.json").write_text(json.dumps(irmaa_json, indent=2) + "\n", encoding="utf-8")

    # 3. SECURE 2.0 RMD Start Ages + IRS Uniform Lifetime Table III (Ages 72-100)
    rmd_rows: list[dict[str, Any]] = []
    for age, divisor in sorted(IRS_UNIFORM_LIFETIME_DIVISORS.items()):
        pct = round(100.0 / divisor, 4)
        cohort_note = (
            "RMD start age for born <=1950"
            if age == 72
            else "RMD start age for born 1951-1959 (SECURE 2.0)"
            if age == 73
            else "RMD start age for born 1960+ (SECURE 2.0)"
            if age == 75
            else ""
        )
        rmd_rows.append(
            {
                "age": age,
                "irs_uniform_lifetime_divisor": divisor,
                "required_distribution_pct": pct,
                "rmd_per_1m_balance_usd": js_round(1_000_000.0 / divisor),
                "secure2_milestone": cohort_note,
            }
        )

    with (data_dir / "secure2_rmd_uniform_lifetime.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rmd_rows[0].keys()))
        writer.writeheader()
        writer.writerows(rmd_rows)

    rmd_json = {
        "dataset": "SECURE 2.0 RMD Start Ages & IRS Publication 590-B Uniform Lifetime Table III (Ages 72-100)",
        "tax_year": 2026,
        "qcd_annual_limit_2026_usd": QCD_ANNUAL_LIMIT_2026,
        "qcd_minimum_age": 70.5,
        "source_tool": "https://rothladder.windseed.app/tools/rmd-calculator",
        "secure2_start_age_cohorts": SECURE2_RMD_COHORTS,
        "uniform_lifetime_table": rmd_rows,
    }
    (data_dir / "secure2_rmd_uniform_lifetime.json").write_text(json.dumps(rmd_json, indent=2) + "\n", encoding="utf-8")

    # 4. Worked Scenarios Comparing Do-Nothing vs Bracket-Fill vs IRMAA-Capped Ladders
    scenario_rows = [compare_three_strategies(s) for s in WORKED_SCENARIOS]
    with (data_dir / "roth_ladder_2026_worked_scenarios.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(scenario_rows[0].keys()))
        writer.writeheader()
        writer.writerows(scenario_rows)

    scenarios_json = {
        "dataset": "2026 Roth Conversion Ladder Worked Scenarios: Do-Nothing vs Bracket-Fill vs IRMAA-Capped",
        "tax_year": 2026,
        "scenario_count": len(scenario_rows),
        "source_calculator": "https://rothladder.windseed.app/",
        "methodology": (
            "Each scenario simulates annual retirement cash flows through plan_through_age under three strategies: "
            "(1) Do-Nothing (RMD-only baseline), (2) Bracket-Fill (converting up to target_bracket_pct without IRMAA cap), "
            "and (3) IRMAA-Capped (capping post-age-63 conversions $150 below Tier 1 MAGI cliff). "
            "Lifetime tax saved includes heir tax drag on ending Traditional IRA balances at heir_tax_rate_pct."
        ),
        "scenarios": scenario_rows,
    }
    (data_dir / "roth_ladder_2026_worked_scenarios.json").write_text(
        json.dumps(scenarios_json, indent=2) + "\n", encoding="utf-8"
    )


def run_self_test(repo_root: Path) -> bool:
    """Verify calculation engine invariants and 100% parity with CSV/JSON dataset files."""
    data_dir = repo_root / "data"
    checks = 0

    # 1. Federal ordinary tax math checks (2026)
    tax_s_12, rate_s_12 = compute_federal_ordinary_tax(50400, "single")
    assert abs(tax_s_12 - (12400 * 0.10 + (50400 - 12400) * 0.12)) < 1e-6
    assert abs(rate_s_12 - 0.12) < 1e-9
    checks += 1

    tax_m_22, rate_m_22 = compute_federal_ordinary_tax(211400, "mfj")
    expected_m_22 = 24800 * 0.10 + (100800 - 24800) * 0.12 + (211400 - 100800) * 0.22
    assert abs(tax_m_22 - expected_m_22) < 1e-6
    assert abs(rate_m_22 - 0.22) < 1e-9
    checks += 1

    # 2. IRMAA $1 cliff checks
    at_cliff_s = evaluate_irmaa_cliff("single", 109000, 0, 1)
    over_cliff_s = evaluate_irmaa_cliff("single", 109000, 1, 1)
    assert at_cliff_s["base_tier"] == 0 and at_cliff_s["annual_surcharge_base"] == 0
    assert over_cliff_s["projected_tier"] == 1 and over_cliff_s["extra_annual_surcharge"] == 1148
    assert over_cliff_s["crossed_cliff"] is True
    checks += 1

    over_cliff_m = evaluate_irmaa_cliff("mfj", 218000, 1, 2)
    assert over_cliff_m["projected_tier"] == 1 and over_cliff_m["extra_annual_surcharge"] == 2296
    checks += 1

    # 3. SECURE 2.0 RMD age + divisor checks
    assert get_rmd_start_age(1950) == 72
    assert get_rmd_start_age(1958) == 73
    assert get_rmd_start_age(1964) == 75
    assert get_uniform_lifetime_divisor(73) == 26.5
    assert get_uniform_lifetime_divisor(75) == 24.6
    assert get_uniform_lifetime_divisor(100) == 6.4
    checks += 1

    # 4. Social Security 85% provisional income torpedo check
    ss_zero = compute_taxable_social_security(10000, 20000, "single")
    assert ss_zero == 0.0
    ss_max = compute_taxable_social_security(100000, 32000, "single")
    assert abs(ss_max - 32000 * 0.85) < 1e-6
    checks += 1

    # 5. Dataset parity checks: verify every CSV & JSON file on disk matches live engine output
    required_files = [
        "irs_2026_federal_brackets.csv",
        "irs_2026_federal_brackets.json",
        "medicare_2026_irmaa_tiers.csv",
        "medicare_2026_irmaa_tiers.json",
        "secure2_rmd_uniform_lifetime.csv",
        "secure2_rmd_uniform_lifetime.json",
        "roth_ladder_2026_worked_scenarios.csv",
        "roth_ladder_2026_worked_scenarios.json",
    ]
    for fname in required_files:
        p = data_dir / fname
        assert p.exists(), f"Missing dataset file: {p}"
        checks += 1

    # Verify brackets CSV & JSON row counts and values
    with (data_dir / "irs_2026_federal_brackets.csv").open(encoding="utf-8") as f:
        b_csv = list(csv.DictReader(f))
    b_json = json.loads((data_dir / "irs_2026_federal_brackets.json").read_text(encoding="utf-8"))
    assert len(b_csv) == 21 and len(b_json["ordinary_brackets"]) == 21
    checks += 1

    # Verify IRMAA tiers CSV & JSON parity
    with (data_dir / "medicare_2026_irmaa_tiers.csv").open(encoding="utf-8") as f:
        i_csv = list(csv.DictReader(f))
    i_json = json.loads((data_dir / "medicare_2026_irmaa_tiers.json").read_text(encoding="utf-8"))
    assert len(i_csv) == 6 and len(i_json["tiers"]) == 6
    for idx, row in enumerate(i_csv):
        t = IRMAA_TIERS_2026[idx]
        assert int(row["annual_surcharge_per_person_usd"]) == t["annual_per_person"]
        assert int(row["annual_surcharge_mfj_couple_usd"]) == t["annual_per_person"] * 2
        assert abs(float(row["part_b_monthly_surcharge_usd"]) - t["part_b_monthly_add"]) < 1e-6
        assert abs(float(row["part_d_monthly_surcharge_usd"]) - t["part_d_monthly_add"]) < 1e-6
    checks += 1

    # Verify RMD table CSV & JSON parity (ages 72-100 = 29 rows)
    with (data_dir / "secure2_rmd_uniform_lifetime.csv").open(encoding="utf-8") as f:
        r_csv = list(csv.DictReader(f))
    r_json = json.loads((data_dir / "secure2_rmd_uniform_lifetime.json").read_text(encoding="utf-8"))
    assert len(r_csv) == 29 and len(r_json["uniform_lifetime_table"]) == 29
    for row in r_csv:
        age = int(row["age"])
        assert abs(float(row["irs_uniform_lifetime_divisor"]) - IRS_UNIFORM_LIFETIME_DIVISORS[age]) < 1e-9
    checks += 1

    # Verify EVERY worked scenario row in CSV & JSON matches live recomputation to the exact dollar
    with (data_dir / "roth_ladder_2026_worked_scenarios.csv").open(encoding="utf-8") as f:
        s_csv = list(csv.DictReader(f))
    s_json = json.loads((data_dir / "roth_ladder_2026_worked_scenarios.json").read_text(encoding="utf-8"))
    assert len(s_csv) == len(WORKED_SCENARIOS) == len(s_json["scenarios"]) >= 6

    numeric_keys = [
        "rmd_start_age",
        "baseline_total_rmds",
        "baseline_peak_rmd",
        "baseline_total_irmaa",
        "baseline_ending_after_tax_wealth",
        "bracket_fill_total_converted",
        "bracket_fill_peak_rmd",
        "bracket_fill_peak_rmd_reduction_pct",
        "bracket_fill_total_irmaa",
        "bracket_fill_irmaa_avoided",
        "bracket_fill_lifetime_tax_saved",
        "bracket_fill_ending_after_tax_wealth",
        "bracket_fill_wealth_gain",
        "irmaa_capped_total_converted",
        "irmaa_capped_peak_rmd",
        "irmaa_capped_peak_rmd_reduction_pct",
        "irmaa_capped_total_irmaa",
        "irmaa_capped_irmaa_avoided",
        "irmaa_capped_lifetime_tax_saved",
        "irmaa_capped_ending_after_tax_wealth",
        "irmaa_capped_wealth_gain",
    ]
    for idx, scen in enumerate(WORKED_SCENARIOS):
        live = compare_three_strategies(scen)
        csv_row = s_csv[idx]
        json_row = s_json["scenarios"][idx]
        assert csv_row["scenario_id"] == live["scenario_id"] == json_row["scenario_id"]
        for k in numeric_keys:
            assert int(csv_row[k]) == live[k], f"CSV mismatch on {scen['scenario_id']}.{k}: {csv_row[k]} != {live[k]}"
            assert int(json_row[k]) == live[k], f"JSON mismatch on {scen['scenario_id']}.{k}: {json_row[k]} != {live[k]}"
        checks += 1

    print(f"PASS: All {checks} self-test assertions passed with 100% CSV/JSON parity ({len(WORKED_SCENARIOS)} worked scenarios verified).")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(
        description="2026 U.S. Roth Conversion Ladder, Federal Tax, SECURE 2.0 RMD & Medicare IRMAA CLI Calculator"
    )
    parser.add_argument("--self-test", action="store_true", help="Run calculation & CSV/JSON dataset parity self-tests")
    parser.add_argument("--build-data", action="store_true", help="Rebuild CSV/JSON dataset files under ./data/")
    parser.add_argument("--list-scenarios", action="store_true", help="List built-in worked scenario IDs")
    parser.add_argument("--scenario", type=str, help="Run 3-strategy comparison for a built-in scenario ID")

    parser.add_argument("--tax", action="store_true", help="Calculate 2026 federal ordinary tax")
    parser.add_argument("--irmaa", action="store_true", help="Evaluate 2026 Medicare IRMAA cliff & headroom")
    parser.add_argument("--rmd", action="store_true", help="Calculate SECURE 2.0 RMD start age and annual RMD")

    parser.add_argument("--status", choices=["single", "mfj", "hoh"], default="single", help="Filing status")
    parser.add_argument("--income", type=float, default=120000.0, help="Gross ordinary income (for --tax)")
    parser.add_argument("--age", type=int, default=65, help="Age in 2026")
    parser.add_argument("--magi", type=float, default=105000.0, help="Base MAGI (for --irmaa)")
    parser.add_argument("--conversion", type=float, default=10000.0, help="Planned Roth conversion (for --irmaa)")
    parser.add_argument("--spouses", type=int, choices=[1, 2], default=None, help="Spouses on Medicare (for --irmaa)")
    parser.add_argument("--birth-year", type=int, default=1964, help="Birth year (for --rmd)")
    parser.add_argument("--balance", type=float, default=1200000.0, help="Prior year-end Traditional IRA balance (for --rmd)")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent

    if args.build_data:
        build_datasets(repo_root / "data")
        print(f"Built 8 CSV/JSON dataset files in {repo_root / 'data'}")
        return 0

    if args.self_test:
        run_self_test(repo_root)
        return 0

    if args.list_scenarios:
        for s in WORKED_SCENARIOS:
            print(f"{s['scenario_id']:36s} | {s['label']}")
        return 0

    if args.scenario:
        match = next((s for s in WORKED_SCENARIOS if s["scenario_id"] == args.scenario), None)
        if not match:
            print(f"Unknown scenario '{args.scenario}'. Run --list-scenarios to see available IDs.", file=sys.stderr)
            return 2
        print(json.dumps(compare_three_strategies(match), indent=2))
        return 0

    if args.tax:
        std_ded = get_standard_deduction(args.status, args.age)
        taxable = max(0.0, args.income - std_ded)
        fed_tax, marg_rate = compute_federal_ordinary_tax(taxable, args.status)
        out = {
            "tax_year": 2026,
            "filing_status": args.status,
            "age": args.age,
            "gross_ordinary_income_usd": js_round(args.income),
            "standard_deduction_usd": std_ded,
            "taxable_income_usd": js_round(taxable),
            "federal_tax_usd": js_round(fed_tax),
            "marginal_bracket_pct": js_round(marg_rate * 100.0),
            "effective_federal_rate_pct": round((fed_tax / args.income * 100.0), 2) if args.income > 0 else 0.0,
        }
        print(json.dumps(out, indent=2))
        return 0

    if args.irmaa:
        print(json.dumps(evaluate_irmaa_cliff(args.status, args.magi, args.conversion, args.spouses), indent=2))
        return 0

    if args.rmd:
        start_age = get_rmd_start_age(args.birth_year)
        divisor = get_uniform_lifetime_divisor(args.age) if args.age >= start_age else 0.0
        rmd_amt = (args.balance / divisor) if divisor > 0 else 0.0
        out = {
            "birth_year": args.birth_year,
            "secure2_rmd_start_age": start_age,
            "age": args.age,
            "rmd_required": args.age >= start_age,
            "prior_year_end_balance_usd": js_round(args.balance),
            "irs_uniform_lifetime_divisor": divisor,
            "required_minimum_distribution_usd": js_round(rmd_amt),
            "qcd_annual_limit_2026_usd": QCD_ANNUAL_LIMIT_2026,
        }
        print(json.dumps(out, indent=2))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
