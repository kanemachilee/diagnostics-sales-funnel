import streamlit as st
import pandas as pd
import plotly.express as px 

from model import FunnelInputs, build_funnel, summarize_kpis, unit_economics, run_scenario

st.set_page_config(page_title="revenue funnel project", layout="wide")

st.title("revenue funnel project")
st.subheader("Kane Lee")

st.markdown(
    """
This model shows how changes in the healthcare diagnostics sales funnel
affects revenue outcomes.
"""
)

with st.sidebar:
    st.header("Funnel inputs")
    scenario_choice = st.selectbox(
        "Scenario view",
        ["Base", "Conversion lift", "Pricing lift", "Option 4"],
        index=0,
    )
    months = st.slider("Horizon (months)", min_value=6, max_value=24, value=12, step=1)

    mql_per_month = st.slider("Monthly leads (MQL)", min_value=50, max_value=2000, value=400, step=50)

    mql_to_sql = st.slider("MQL -> SQL conversion %", min_value=0.00, max_value=0.80, value=0.20, step=0.01)
    sql_to_demo = st.slider("SQL -> Demo conversion %", min_value=0.00, max_value=0.90, value=0.40, step=0.01)
    demo_to_close = st.slider("Demo -> Close conversion %", min_value=0.00, max_value=0.70, value=0.25, step=0.01)

    sales_cycle_months = st.slider("Sales cycle (months)", min_value=0, max_value=9, value=2, step=1)

    acv = st.slider("Average annual contract value (ACV)", min_value=5000, max_value=200000, value=25000, step=1000)
    st.divider()
    st.header("Costs and economics")

    cost_per_mql = st.slider("Cost per lead MQL ($)", min_value=1, max_value=200, value=12, step=1)

    reps = st.slider("Number of sales reps", min_value=0, max_value=20, value=2, step=1)
    rep_monthly_cost = st.slider("Sales rep monthly salary ($)", min_value=3000, max_value=30000, value=9000, step=500)

    gross_margin = st.slider("Gross margin", min_value=0.10, max_value=0.95, value=0.65, step=0.01)
    annual_churn = st.slider("Annual churn (customer retention)", min_value=0.02, max_value=0.60, value=0.10, step=0.01)

inputs = FunnelInputs(
    months=months,
    mql_per_month=mql_per_month,
    mql_to_sql=mql_to_sql,
    sql_to_demo=sql_to_demo,
    demo_to_close=demo_to_close,
    sales_cycle_months=sales_cycle_months,
    acv=float(acv),
    cost_per_mql=float(cost_per_mql),
    reps=int(reps),
    rep_monthly_cost=float(rep_monthly_cost),
    gross_margin=float(gross_margin),
    annual_churn=float(annual_churn),
)
base_inputs = inputs

conversion_inputs = FunnelInputs(**vars(base_inputs))
conversion_inputs.mql_to_sql = min(0.80, conversion_inputs.mql_to_sql + 0.05)
conversion_inputs.demo_to_close = min(0.70, conversion_inputs.demo_to_close + 0.05)

pricing_inputs = FunnelInputs(**vars(base_inputs))
pricing_inputs.acv = pricing_inputs.acv * 1.15

reps_inputs = FunnelInputs(**vars(base_inputs))
reps_inputs.reps = reps_inputs.reps + 1
scenarios = {
    "Base": base_inputs,
    "Conversion lift": conversion_inputs,
    "Pricing lift": pricing_inputs,
    "Option 4": reps_inputs,
}
scenario_results = {
    name: run_scenario(inp) for name, inp in scenarios.items()
}
selected = scenario_results[scenario_choice]
funnel_df = selected["funnel_df"]
revenue_df = selected["revenue_df"]
kpis = selected["kpis"]
econ = selected["econ"]

st.info("localhost:8501/#")

kpi_cols = st.columns(5)
for i, (label, val) in enumerate(kpis.items()):
    kpi_cols[i].metric(label, f"{val:,}")
    econ = unit_economics(inputs, funnel_df, revenue_df)

st.divider()
st.markdown("### Made into units more simpler:")
econ_cols = st.columns(4)
econ_cols[0].metric("CAC ($)", "∞" if econ["CAC"] == float("inf") else f"{int(econ['CAC']):,}")
econ_cols[1].metric("LTV ($)", f"{int(econ['LTV']):,}")
econ_cols[2].metric("LTV / CAC", f"{econ['LTV / CAC']}")
econ_cols[3].metric("Payback (in months)", "∞" if econ["Payback (months)"] == float("inf") else f"{econ['Payback (months)']}")
st.caption("CAC = customer acquisition cost, LTV =lifetime value of 1 customer, LTV/CAC = for every dollar spent acquiring customer, how much return |  LTV = (ACV * gross margin) / annual church, CAC includes marketing + sales headcount spend over the months.")

spend_df = pd.DataFrame(
    {
        "Category": ["Marketing spend", "Sales spend", "Total spend"],
        "Amount": [econ["Marketing spend"], econ["Sales spend"], econ["Total spend"]],
    }
)
st.dataframe(spend_df, use_container_width=True, hide_index=True)

left, right = st.columns([1.2, 1.0], gap="large")

with left:
    st.markdown("### Funnel snapshot (latest month)")

    latest = funnel_df.iloc[-1]
    funnel_snapshot = pd.DataFrame(
        {
            "Stage": ["MQL", "SQL", "Demo", "Closed Won cases"],
            "Volume": [latest["MQL"], latest["SQL"], latest["Demo"], latest["Closed Won"]],
        }
    )
    funnel_snapshot["Volume"] = funnel_snapshot["Volume"].round(1)

    fig_funnel = px.funnel(
        funnel_snapshot,
        x="Volume",
        y="Stage",
        orientation="h",
    )
    st.plotly_chart(fig_funnel, use_container_width=True)
    st.markdown("### Funnel volumes by month")
    display_df = funnel_df.copy()
    for c in ["MQL", "SQL", "Demo", "Closed Won"]:
        display_df[c] = display_df[c].round(1)
    st.dataframe(display_df, use_container_width=True, height=260)

with right:
    st.markdown("### Revenue path (12 month view)")

    rev_long = revenue_df.melt(
        id_vars=["Month"],
        value_vars=["New ARR", "Cumulative ARR"],
        var_name="Metric",
        value_name="Value",
    )

    fig_rev = px.line(
        rev_long,
        x="Month",
        y="Value",
        color="Metric",
        markers=True,
    )
    st.plotly_chart(fig_rev, use_container_width=True)
    st.markdown("### Revenue path (contract only)")
    rev_view = revenue_df.copy()
    rev_view["New ARR"] = rev_view["New ARR"].round(0).astype(int)
    rev_view["Cumulative ARR"] = rev_view["Cumulative ARR"].round(0).astype(int)
    st.dataframe(rev_view, use_container_width=True, height=260)

st.caption(
    "keep for line graph"
)