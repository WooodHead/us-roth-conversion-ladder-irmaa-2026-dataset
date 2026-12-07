# U.S. 2026 Roth Conversion Ladder, Federal Tax Brackets, SECURE 2.0 RMD & Medicare IRMAA Open Benchmark Dataset

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Machine-readable CSV and JSON reference tables—paired with a zero-dependency Python 3 CLI simulator and self-test suite—covering **2026 U.S. federal ordinary & long-term capital gains tax brackets**, **2026 Medicare Part B & Part D IRMAA 6-tier $1 cliffs**, **SECURE 2.0 Required Minimum Distribution (RMD) cohorts & IRS Publication 590-B Uniform Lifetime Table III divisors (ages 72–100)**, and **8 worked multi-decade Roth Conversion Ladder scenarios** comparing **Do-Nothing (RMD-Only)** vs. **Bracket-Fill (Unconstrained)** vs. **IRMAA-Capped** conversion strategies.

> **Interactive Simulator & Visual Schedules:** Explore custom ages, balances, state tax rates, Social Security claiming ages, and year-by-year charts interactively at **[RothLadder Desk](https://rothladder.windseed.app/)** (including standalone tools for the [Roth Conversion Ladder Optimizer](https://rothladder.windseed.app/tools/roth-conversion-ladder), [SECURE 2.0 RMD & QCD Projector](https://rothladder.windseed.app/tools/rmd-calculator), and [2026 Medicare IRMAA Cliff Calculator](https://rothladder.windseed.app/tools/irmaa-cliff-calculator)).

---

## Key 2026 Findings From the Dataset

1. **The 22% federal bracket collides directly with the 2026 Medicare IRMAA Tier 1 cliff starting at age 63:**
   - Under the 2026 federal bracket schedule, the **22% ordinary bracket** reaches **$121,450 gross income** for under-65 Single filers (`$123,500` age 65+) and **$242,900 gross income** for Married Filing Jointly (`$246,200` when both spouses are 65+).
   - However, **2026 Medicare IRMAA Tier 1** starts at just **$109,000 MAGI (Single)** and **$218,000 MAGI (MFJ)**—determined on a **2-year lookback** (MAGI at age 63 sets Medicare premiums at age 65).
   - Crossing either cliff by **$1** triggers **$1,148/year per person** (`+$81.20/mo` Part B + `+$14.50/mo` Part D) or **$2,296/year for a married couple** both enrolled in Medicare.
2. **Blindly filling the 22%–24% bracket after age 63 often trails an IRMAA-capped ladder:**
   - Across all **8 worked multi-decade scenarios** in `data/roth_ladder_2026_worked_scenarios.csv`, capping post-age-63 conversions $150 below Tier 1 (`$109,000` Single / `$218,000` MFJ) eliminated **100% of Medicare IRMAA surcharges (`$0` lifetime IRMAA)** and beat unconstrained bracket-filling on ending after-tax wealth in **7 of 8 cases** (tying in the Early FIRE Age 55 scenario, where conversions finish before age 63).
   - In the **$2.6M MFJ High-Balance 24% scenario**, the IRMAA-capped ladder achieved **+$705,631 higher ending after-tax wealth** than doing nothing (`$11,347,007` vs. `$10,641,376`), saved **$2,664,158** in lifetime + heir taxes, cut peak RMDs by **99%**, and avoided **$147,840** in cumulative Medicare IRMAA surcharges.
3. **Waiting until age 75 under SECURE 2.0 expands the conversion runway—but compounds RMD cliffs if unused:**
   - Individuals born **1951–1959** begin RMDs at **age 73** (IRS divisor `26.5`, or `3.77%` of prior year-end balance), while those born **1960 or later** begin at **age 75** (IRS divisor `24.6`, or `4.07%` of prior year-end balance).
   - Two extra years of tax-deferred compounding paired with a smaller starting divisor raise first-year RMDs sharply unless pre-RMD gap years (ages 55–74) are actively used for bracket-managed conversions or age-70½+ Qualified Charitable Distributions (up to **$108,000/year** in 2026).

---

## Repository Contents & Data Schemas

| File | Format | Rows | Description |
| :--- | :---: | ---: | :--- |
| `data/irs_2026_federal_brackets.csv` | CSV | 21 | 2026 federal ordinary brackets (`10%–37%`) for Single, MFJ, and HoH, plus under-65 and age-65+ standard deductions and gross bracket ceilings |
| `data/irs_2026_federal_brackets.json` | JSON | 21+ | Structured ordinary brackets, LTCG `0%/15%/20%` thresholds, `3.8%` NIIT MAGI thresholds, Social Security provisional income thresholds, and IRS IR-2025-103 reference notes |
| `data/medicare_2026_irmaa_tiers.csv` | CSV | 6 | 2026 Medicare Part B (`$202.90/mo` standard base) & Part D 6-tier IRMAA MAGI brackets and monthly/annual surcharges (Single & MFJ) |
| `data/medicare_2026_irmaa_tiers.json` | JSON | 6 | Structured 2026 IRMAA schedule with 2-year lookback metadata and exact `$1` cliff rules |
| `data/secure2_rmd_uniform_lifetime.csv` | CSV | 29 | IRS Publication 590-B Uniform Lifetime Table III divisors for ages `72–100`, implied RMD percentages, and dollar RMD per `$1,000,000` balance |
| `data/secure2_rmd_uniform_lifetime.json` | JSON | 29+ | Uniform Lifetime Table III plus SECURE 2.0 birth-year start-age cohorts (`72` / `73` / `75`) and 2026 `$108,000` QCD cap |
| `data/roth_ladder_2026_worked_scenarios.csv` | CSV | 8 | Worked multi-decade simulations comparing **Do-Nothing** vs. **Bracket-Fill** vs. **IRMAA-Capped** ladders across Single, MFJ, Early FIRE, Age-73/75 RMD, and High-State-Tax households |
| `data/roth_ladder_2026_worked_scenarios.json` | JSON | 8 | Full structured JSON companion of all 8 worked 3-strategy comparisons |
| `roth_ladder_calc.py` | Python 3 | — | Zero-dependency CLI calculator for 2026 federal tax, IRMAA cliff headroom, SECURE 2.0 RMD projections, 3-strategy Roth ladder simulations, and `--self-test` parity checks |

### Standard Deduction Note

Consistent with the conservative retirement planning baseline on [RothLadder Desk Brackets Reference](https://rothladder.windseed.app/brackets), the simulation engine uses base standard deductions of **$15,750 (Single)**, **$31,500 (MFJ)**, and **$23,625 (HoH)** under age 65 (plus **$2,050** Single/HoH or **$1,650 per spouse** MFJ at age 65+). Both `irs_2026_federal_brackets.csv` and `.json` also include the statutory IRS IR-2025-103 2026 figures (**$16,100 Single / $32,200 MFJ / $24,150 HoH**) for year-end Form 1040 filing reconciliation.

---

## 2026 Medicare Part B & Part D IRMAA Tiers Summary

| Tier | Single MAGI | MFJ MAGI | Part B Monthly Add (Total) | Part D Monthly Add | Annual Surcharge (1 Person) | Annual Surcharge (MFJ Couple) |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| **Tier 0 (Standard)** | `<= $109,000` | `<= $218,000` | `+$0.00` (`$202.90`) | `+$0.00` | `$0` | `$0` |
| **Tier 1** | `$109,001 – $137,000` | `$218,001 – $274,000` | `+$81.20` (`$284.10`) | `+$14.50` | `$1,148` | `$2,296` |
| **Tier 2** | `$137,001 – $171,000` | `$274,001 – $342,000` | `+$202.90` (`$405.80`) | `+$37.50` | `$2,885` | `$5,770` |
| **Tier 3** | `$171,001 – $205,000` | `$342,001 – $410,000` | `+$324.60` (`$527.50`) | `+$60.40` | `$4,620` | `$9,240` |
| **Tier 4** | `$205,001 – $500,000` | `$410,001 – $750,000` | `+$446.30` (`$649.20`) | `+$83.30` | `$6,355` | `$12,710` |
| **Tier 5 (Top)** | `> $500,000` | `> $750,000` | `+$487.00` (`$689.90`) | `+$91.00` | `$6,936` | `$13,872` |

---

## Worked Scenarios Summary: Do-Nothing vs. Bracket-Fill vs. IRMAA-Capped

All dollar values below are generated directly by `roth_ladder_calc.py` and verified to exact `$1` parity by `--self-test`. Lifetime tax saved includes heir tax drag on ending Traditional IRA balances at each scenario's modeled heir marginal tax rate (`24%–32%`).

| Scenario | Baseline Ending Wealth | Bracket-Fill Ending Wealth | IRMAA-Capped Ending Wealth | IRMAA-Capped Tax Saved | Peak RMD Reduction (Capped) | IRMAA Avoided (Capped) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Single Age 62 · $1.0M IRA (22%)** | `$3,034,085` | `$2,913,653` | **`$3,116,018`** | `$539,544` | `-87%` | `$21,313` |
| **Single Age 62 · $1.2M IRA, SS at 70** | `$3,874,016` | `$3,847,093` | **`$4,046,406`** | `$600,995` | `-80%` | `$43,854` |
| **Single Age 63 · $1.15M IRA (24% vs Guard)** | `$4,202,332` | `$3,988,619` | **`$4,397,574`** | `$564,263` | `-78%` | `$42,117` |
| **MFJ Early FIRE Age 55 · $1.45M IRA** | `$8,950,609` | `$8,819,381` | **`$8,819,381`** | `$1,651,393` | `-100%` | `$58,810` |
| **MFJ Age 60 · $2.0M 401(k) (22%)** | `$8,450,221` | `$8,279,715` | **`$8,691,516`** | `$1,547,489` | `-100%` | `$79,586` |
| **MFJ Age 60 · $2.6M IRA High-Balance (24%)** | `$10,641,376` | `$10,387,771` | **`$11,347,007`** | `$2,664,158` | `-99%` | `$147,840` |
| **MFJ Age 68 (Born 1958) · $1.75M Age-73 RMD** | `$5,539,860` | `$5,149,928` | **`$5,435,520`** | `$443,486` | `-72%` | `$4,592` |
| **MFJ Age 62 · $1.8M IRA in California (9.3%)** | `$5,342,647` | `$5,082,933` | **`$5,520,528`** | `$1,248,911` | `-92%` | `$31,086` |

> **Modeling takeaway:** Notice that in **Early FIRE Age 55** and **Age 68 Sprint**, paying conversion taxes from taxable brokerage funds at `22% + state tax` creates an opportunity cost when expected return (`5.5%–6.5%`) compounds over decades and heir tax rates (`24%`) roughly equal conversion rates—even though total lifetime + heir tax dollars drop sharply (`$443k–$1.65M`) and RMDs shrink by `72%–100%`. Conversely, whenever RMDs push baseline retirees into higher IRMAA tiers or `32%+` heir/widow brackets, IRMAA-capped conversions increase ending after-tax wealth by **`+$81,933` to `+$705,631`**.

---

## Quick Start: Zero-Dependency Python 3 CLI

No third-party packages are required (standard library only, Python 3.10+):

```bash
# 1. Verify all 25 assertions and 100% exact parity with ./data/*.csv and ./data/*.json
python3 roth_ladder_calc.py --self-test

# 2. Calculate 2026 federal ordinary income tax (MFJ, age 65, $185,000 gross ordinary income)
python3 roth_ladder_calc.py --tax --status mfj --income 185000 --age 65

# 3. Check 2026 Medicare IRMAA $1 cliff headroom before converting
python3 roth_ladder_calc.py --irmaa --status single --magi 105000 --conversion 10000 --spouses 1

# 4. Calculate SECURE 2.0 RMD start age and annual distribution
python3 roth_ladder_calc.py --rmd --birth-year 1964 --age 75 --balance 1500000

# 5. List and inspect any worked 3-strategy scenario
python3 roth_ladder_calc.py --list-scenarios
python3 roth_ladder_calc.py --scenario mfj_2600k_age60_24pct_high_balance
```

---

## Official Primary Sources & Further Reading

### Official IRS, Medicare, Federal Statute & Regulatory References

- **IRS 2026 Tax Year Inflation Adjustments:** [IRS Releases Tax Inflation Adjustments for Tax Year 2026](https://www.irs.gov/newsroom/irs-releases-tax-inflation-adjustments-for-tax-year-2026-including-amendments-from-the-one-big-beautiful-bill)
- **IRS Federal Income Tax Rates & Brackets:** [IRS Federal Income Tax Rates and Brackets](https://www.irs.gov/filing/federal-income-tax-rates-and-brackets)
- **IRS Publication 590-A (Contributions & Roth Conversions):** [IRS Pub 590-A](https://www.irs.gov/publications/p590a)
- **IRS Publication 590-B (Uniform Lifetime Table III & IRA Distributions):** [IRS Pub 590-B](https://www.irs.gov/publications/p590b)
- **IRS RMD Overview (SECURE 2.0 Age 73 / 75 Rules):** [Retirement Topics — Required Minimum Distributions (RMDs)](https://www.irs.gov/retirement-plans/plan-participant-employee/retirement-topics-required-minimum-distributions-rmds)
- **IRS Publication 915 (Social Security Provisional Income Rules):** [IRS Pub 915](https://www.irs.gov/publications/p915)
- **IRS Form 8606 (Pro-Rata Rule & Nondeductible IRAs):** [About Form 8606](https://www.irs.gov/forms-pubs/about-form-8606)
- **IRS Net Investment Income Tax (3.8% NIIT):** [IRS Net Investment Income Tax](https://www.irs.gov/individuals/net-investment-income-tax)
- **Medicare.gov 2026 Part B Costs & IRMAA Thresholds:** [Medicare Costs (Part A & Part B)](https://www.medicare.gov/basics/costs/medicare-costs)
- **Medicare.gov 2026 Part D IRMAA Surcharges:** [Monthly Premium for Drug Plans](https://www.medicare.gov/drug-coverage-part-d/costs-for-medicare-drug-coverage/monthly-premium-for-drug-plans)
- **Federal IRMAA & Life-Changing Event Regulations (Form SSA-44):** [20 CFR Part 418, Subpart B (eCFR)](https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-B)
- **Statutory Authority (Cornell LII):** [26 U.S.C. § 408A (Roth IRAs)](https://www.law.cornell.edu/uscode/text/26/408A) · [26 U.S.C. § 401(a)(9) (RMDs)](https://www.law.cornell.edu/uscode/text/26/401) · [26 U.S.C. § 86 (Social Security Taxability)](https://www.law.cornell.edu/uscode/text/26/86) · [42 U.S.C. § 1395r (Medicare Part B IRMAA)](https://www.law.cornell.edu/uscode/text/42/1395r)

### Interactive Tools & Methodology Guides

- **[RothLadder Desk (Interactive Multi-Year Calculator)](https://rothladder.windseed.app/)** — Model custom Roth conversion ladders with 2026 brackets, SECURE 2.0 RMDs, LTCG stacking, and IRMAA Tier 1 protection.
- **[2026 US Roth Conversion Research Report](https://rothladder.windseed.app/guides/us-2026-roth-conversion-brackets-and-irmaa-thresholds-research-report)** — Deep dive into all five overlapping 2026 retirement tax cliffs (ordinary brackets, LTCG/NIIT, 400% FPL ACA cliff, Social Security 85% torpedo, and Medicare IRMAA).
- **[2026 Medicare IRMAA $1 Cliff & 2-Year Lookback Guide](https://rothladder.windseed.app/guides/medicare-irmaa-cliff-2-year-lookback)** — Age-63 planning calendar, municipal bond MAGI add-backs, and Form SSA-44 appeal criteria.
- **[SECURE 2.0 RMD Age 73 vs. Age 75 & $108k QCD Guide](https://rothladder.windseed.app/guides/secure-2-0-rmd-age-73-75-guide)** — Birth-cohort timing rules and tax-free charitable distributions.

---

## Disclaimer & License

This dataset and CLI calculator are provided for educational, quantitative research, and planning benchmark purposes only and do not constitute personalized tax, legal, or investment advice. Released under the [MIT License](LICENSE).
