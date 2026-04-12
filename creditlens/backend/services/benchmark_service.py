"""
Benchmark Service
Loads industry benchmark data from the JSON dataset and computes
per-metric comparisons against real company financials.

Data source: backend/data/industry_benchmarks.json
(Compiled from NYU Damodaran, World Bank SME Finance, RBI sector reports)
"""
import json
from pathlib import Path
from typing import Any, Dict, Optional

# ── Load benchmark dataset at module import time ──────────────────
_DATA_FILE = Path(__file__).parent.parent / "data" / "industry_benchmarks.json"

def _load_benchmarks() -> Dict[str, Any]:
    if not _DATA_FILE.exists():
        raise RuntimeError(
            f"Benchmark dataset not found at {_DATA_FILE}. "
            "Ensure backend/data/industry_benchmarks.json is present."
        )
    with open(_DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    # Strip metadata key so only industry names remain
    return {k: v for k, v in data.items() if not k.startswith("_")}

_BENCHMARKS: Dict[str, Any] = _load_benchmarks()


# ── Industry resolution ───────────────────────────────────────────
def _resolve_industry(raw_industry: Optional[str]) -> str:
    """
    Map a raw SIC description or freeform industry string to a
    benchmark key. Falls back to 'Other' gracefully.
    """
    if not raw_industry:
        return "Other"
    
    raw = raw_industry.lower()
    mapping = {
        "technology":       ["technology", "software", "internet", "semiconductor", "it ", "computer", "telecom", "saas"],
        "Healthcare":       ["health", "pharma", "biotech", "medical", "hospital", "clinic"],
        "Financial Services":["bank", "financ", "insurance", "credit", "invest", "asset manag", "nbfc"],
        "Manufacturing":    ["manufactur", "industrial", "steel", "chemical", "textile", "auto", "cement"],
        "Retail":           ["retail", "trade", "consumer", "e-commerce", "wholesale"],
        "Real Estate":      ["real estate", "property", "housing", "realty", "reit"],
        "Construction":     ["construct", "infrastructure", "engineer", "civil"],
        "Transportation":   ["transport", "logistic", "shipping", "airline", "freight", "cargo"],
        "Agriculture":      ["agri", "farm", "food process", "dairy", "crop", "fertilizer"],
        "Education":        ["education", "school", "university", "training", "edtech"],
    }
    
    for industry_key, keywords in mapping.items():
        if any(kw in raw for kw in keywords):
            # Return the exact key that exists in _BENCHMARKS
            if industry_key in _BENCHMARKS:
                return industry_key
            # Try title-cased fallback
            title = industry_key.title()
            if title in _BENCHMARKS:
                return title
    
    return "Other"


# ── Metric status classification ──────────────────────────────────
def _classify_status(
    metric: str,
    company_val: float,
    industry_val: float,
) -> str:
    """
    Returns 'better', 'worse', or 'neutral' (within 5% of benchmark).
    For debt_to_equity: lower is better.
    For expense_ratio: lower is better.
    For everything else: higher is better.
    """
    lower_is_better = {"debt_to_equity", "expense_ratio"}
    pct_diff = abs(company_val - industry_val) / max(abs(industry_val), 0.0001)
    
    if pct_diff <= 0.05:                    # within 5% → neutral
        return "neutral"
    
    if metric in lower_is_better:
        return "better" if company_val < industry_val else "worse"
    else:
        return "better" if company_val > industry_val else "worse"


# ── Format helpers ────────────────────────────────────────────────
def _fmt_pct(val: float) -> str:
    return f"{val * 100:.1f}%"

def _fmt_ratio(val: float) -> str:
    return f"{val:.2f}x"


# ── Main comparison function ──────────────────────────────────────
def compute_benchmark(
    company_name: str,
    ext_data: Dict[str, Any],
    csv_metrics: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Compute benchmark comparison from real company data.

    Arguments:
        company_name  – name of the company being evaluated
        ext_data      – dict from fetch_company_data() (Polygon.io response)
        csv_metrics   – optional dict of metrics derived from uploaded CSV

    Returns the structured benchmark JSON.
    Raises ValueError if there is insufficient data to compute any metrics.
    """
    raw_industry = ext_data.get("industry") or (csv_metrics or {}).get("industry")
    industry_key = _resolve_industry(raw_industry)
    benchmarks = _BENCHMARKS.get(industry_key, _BENCHMARKS["Other"])

    # ── Extract real company financials ───────────────────────────
    revenue     = float(ext_data.get("revenue", 0))
    expenses    = float(ext_data.get("expenses", 0))
    assets      = float(ext_data.get("assets", 0))
    liabilities = float(ext_data.get("liabilities", 0))

    # Merge CSV-derived metrics if Polygon data is sparse
    if csv_metrics:
        if revenue == 0:
            revenue  = float(csv_metrics.get("total_inflow", 0))
        if expenses == 0:
            expenses = float(csv_metrics.get("total_outflow", 0))

    if revenue == 0:
        raise ValueError(
            "Insufficient financial data to compute benchmark metrics. "
            "Please provide a company name (for Polygon.io lookup) or upload a CSV."
        )

    # ── Compute real company metrics ──────────────────────────────
    computed_metrics: Dict[str, Any] = {}

    # 1. Profit Margin
    profit_margin = (revenue - expenses) / revenue if revenue > 0 else None
    if profit_margin is not None:
        bm = benchmarks["profit_margin"]
        status = _classify_status("profit_margin", profit_margin, bm["value"])
        computed_metrics["profit_margin"] = {
            "label":        "Profit Margin",
            "description":  bm["description"],
            "company":      _fmt_pct(profit_margin),
            "company_raw":  round(profit_margin, 4),
            "industry_avg": bm["label"],
            "industry_raw": bm["value"],
            "status":       status,
        }

    # 2. Debt-to-Equity
    equity = assets - liabilities
    if assets > 0 and equity != 0:
        debt_to_equity = liabilities / equity if equity > 0 else None
        if debt_to_equity is not None:
            bm = benchmarks["debt_to_equity"]
            status = _classify_status("debt_to_equity", debt_to_equity, bm["value"])
            computed_metrics["debt_to_equity"] = {
                "label":        "Debt-to-Equity",
                "description":  bm["description"],
                "company":      _fmt_ratio(debt_to_equity),
                "company_raw":  round(debt_to_equity, 4),
                "industry_avg": bm["label"],
                "industry_raw": bm["value"],
                "status":       status,
            }

    # 3. Expense Ratio (proxy for operational efficiency)
    if revenue > 0 and expenses >= 0:
        expense_ratio = expenses / revenue
        bm = benchmarks["expense_ratio"]
        status = _classify_status("expense_ratio", expense_ratio, bm["value"])
        computed_metrics["expense_ratio"] = {
            "label":        "Expense Ratio",
            "description":  bm["description"],
            "company":      _fmt_pct(expense_ratio),
            "company_raw":  round(expense_ratio, 4),
            "industry_avg": bm["label"],
            "industry_raw": bm["value"],
            "status":       status,
        }

    # 4. Current Ratio (assets/liabilities as a liquidity proxy)
    if liabilities > 0 and assets > 0:
        current_ratio = assets / liabilities
        bm = benchmarks["current_ratio"]
        status = _classify_status("current_ratio", current_ratio, bm["value"])
        computed_metrics["current_ratio"] = {
            "label":        "Asset Coverage Ratio",
            "description":  bm["description"],
            "company":      _fmt_ratio(current_ratio),
            "company_raw":  round(current_ratio, 4),
            "industry_avg": bm["label"],
            "industry_raw": bm["value"],
            "status":       status,
        }

    # 5. Revenue growth — only if CSV trend data is available
    trend_pct = (csv_metrics or {}).get("trend_pct")
    if trend_pct is not None:
        revenue_growth = float(trend_pct) / 100     # convert % to decimal
        bm = benchmarks["revenue_growth"]
        status = _classify_status("revenue_growth", revenue_growth, bm["value"])
        computed_metrics["revenue_growth"] = {
            "label":        "Revenue Growth",
            "description":  bm["description"],
            "company":      _fmt_pct(revenue_growth),
            "company_raw":  round(revenue_growth, 4),
            "industry_avg": bm["label"],
            "industry_raw": bm["value"],
            "status":       status,
        }

    if not computed_metrics:
        raise ValueError(
            "No computable benchmark metrics found. "
            "Ensure financial data (revenue, expenses, assets, liabilities) is available."
        )

    # ── Summary stats ─────────────────────────────────────────────
    statuses = [m["status"] for m in computed_metrics.values()]
    better_count  = statuses.count("better")
    worse_count   = statuses.count("worse")
    neutral_count = statuses.count("neutral")

    if better_count > worse_count:
        overall = "above_average"
    elif worse_count > better_count:
        overall = "below_average"
    else:
        overall = "average"

    return {
        "benchmark": {
            "company_name":    company_name,
            "industry":        raw_industry or industry_key,
            "industry_key":    industry_key,
            "data_source":     "Polygon.io financials + NYU Damodaran industry benchmarks",
            "metrics":         computed_metrics,
            "summary": {
                "overall":        overall,
                "better_count":   better_count,
                "worse_count":    worse_count,
                "neutral_count":  neutral_count,
                "total_metrics":  len(computed_metrics),
            },
        }
    }
