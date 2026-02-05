from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd


@dataclass
class FunnelInputs:
    months: int = 12
    mql_per_month: int = 400
    mql_to_sql: float = 0.20
    sql_to_demo: float = 0.40
    demo_to_close: float = 0.25
    sales_cycle_months: int = 2
    acv: float = 25000.0
    cost_per_mql: float = 12.0
    reps: int = 2
    rep_monthly_cost: float = 9000.0
    gross_margin: float = 0.65
    annual_churn: float = 0.10


def _clamp_rate(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def build_funnel(inputs: FunnelInputs) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Returns:
      1) funnel_df: stage volumes per month (MQL, SQL, Demo, Closed Won)
      2) revenue_df: monthly new ARR and cumulative ARR over the horizon
    """
    months = int(inputs.months)
    cycle = int(inputs.sales_cycle_months)

    mql = np.full(months, int(inputs.mql_per_month), dtype=float)

    mql_to_sql = _clamp_rate(inputs.mql_to_sql)
    sql_to_demo = _clamp_rate(inputs.sql_to_demo)
    demo_to_close = _clamp_rate(inputs.demo_to_close)

    sql = mql * mql_to_sql
    demo = sql * sql_to_demo
    closed_raw = demo * demo_to_close

    closed = np.zeros(months, dtype=float)
    if cycle < months:
        closed[cycle:] = closed_raw[: months - cycle]
    else:
        closed[:] = 0.0

    funnel_df = pd.DataFrame(
        {
            "Month": np.arange(1, months + 1),
            "MQL": mql,
            "SQL": sql,
            "Demo": demo,
            "Closed Won": closed,
        }
    )

    new_arr = closed * float(inputs.acv)
    cum_arr = np.cumsum(new_arr)

    revenue_df = pd.DataFrame(
        {
            "Month": np.arange(1, months + 1),
            "New ARR": new_arr,
            "Cumulative ARR": cum_arr,
        }
    )

    return funnel_df, revenue_df


def summarize_kpis(funnel_df: pd.DataFrame, revenue_df: pd.DataFrame) -> dict:
    total_closed = float(funnel_df["Closed Won"].sum())
    total_new_arr = float(revenue_df["New ARR"].sum())

    avg_mql = float(funnel_df["MQL"].mean())
    avg_sql = float(funnel_df["SQL"].mean())
    avg_demo = float(funnel_df["Demo"].mean())

    return {
        "Total Closed Won (12 mo)": round(total_closed, 1),
        "Total New ARR (12 mo)": round(total_new_arr, 0),
        "Avg MQL / mo": round(avg_mql, 1),
        "Avg SQL / mo": round(avg_sql, 1),
        "Avg demo / mo": round(avg_demo, 1),
    }
def unit_economics(inputs: FunnelInputs, funnel_df: pd.DataFrame, revenue_df: pd.DataFrame) -> dict:
    months = int(inputs.months)

    total_mql = float(funnel_df["MQL"].sum())
    total_closed = float(funnel_df["Closed Won"].sum())

    marketing_spend = total_mql * float(inputs.cost_per_mql)
    sales_spend = months * int(inputs.reps) * float(inputs.rep_monthly_cost)
    total_spend = marketing_spend + sales_spend

    if total_closed > 0:
        cac = total_spend / total_closed
    else:
        cac = float("inf")

    # im gona use the ltv for track model first here then tomorrow fix payback that shitdontworkk
    churn = max(0.01, float(inputs.annual_churn))
    ltv = (float(inputs.acv) * float(inputs.gross_margin)) / churn

    # this part underhere it should be cac / m grossprofit i think 1-03
    monthly_gross_profit_per_customer = (float(inputs.acv) * float(inputs.gross_margin)) / 12.0
    if monthly_gross_profit_per_customer > 0 and cac != float("inf"):
        payback_months = cac / monthly_gross_profit_per_customer
    else:
        payback_months = float("inf")

    ltv_cac = (ltv / cac) if (cac not in [0.0, float("inf")]) else 0.0

    return {
        "Marketing spend": round(marketing_spend, 0),
        "Sales spend": round(sales_spend, 0),
        "Total spend": round(total_spend, 0),
        "CAC": round(cac, 0) if cac != float("inf") else float("inf"),
        "LTV": round(ltv, 0),
        "LTV / CAC": round(ltv_cac, 2),
        "Payback (months)": round(payback_months, 1) if payback_months != float("inf") else float("inf"),
    }
def run_scenario(inputs: FunnelInputs) -> dict:
    funnel_df, revenue_df = build_funnel(inputs)
    kpis = summarize_kpis(funnel_df, revenue_df)
    econ = unit_economics(inputs, funnel_df, revenue_df)

    ending_arr = float(revenue_df["Cumulative ARR"].iloc[-1])
    total_closed = float(funnel_df["Closed Won"].sum())

    return {
        "funnel_df": funnel_df,
        "revenue_df": revenue_df,
        "kpis": kpis,
        "econ": econ,
        "ending_arr": ending_arr,
        "total_closed": total_closed,
    }