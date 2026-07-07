"""
dashboard.py — "Hype vs. Reality" Streamlit dashboard.

Joins the two CSVs (team performance + Google Trends hype) and shows a casual
soccer fan which teams to watch in the knockout rounds — especially the ones
playing well but flying under the radar.

Run it with:  streamlit run app/dashboard.py
"""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Rough date of the scraped snapshot, shown so viewers know how fresh it is.
SNAPSHOT_LABEL = "Snapshot: 2026-07-07 · Round of 16 in progress"

# Colors per knockout round: deeper run = brighter/greener = more worth watching.
ROUND_COLORS = {
    "Quarterfinals": "#22c55e",
    "Round of 16": "#38bdf8",
    "Round of 32": "#94a3b8",
    "Group stage": "#64748b",
}


@st.cache_data
def load_data():
    """Load and join the team + hype CSVs, and compute a hype-vs-form gap."""
    teams = pd.read_csv(DATA_DIR / "teams.csv")
    hype = pd.read_csv(DATA_DIR / "hype.csv")
    df = teams.merge(hype, on="team", how="left")

    # Rank hype and on-field form as 0–100 percentiles, then take the gap.
    # Positive gap = more buzz than results (overhyped); negative = underrated.
    df["hype_pct"] = df["hype_score"].rank(pct=True) * 100
    df["form_pct"] = df["points"].rank(pct=True) * 100
    df["hype_gap"] = (df["hype_pct"] - df["form_pct"]).round(0)

    # A tidy one-line record for tooltips/tables, e.g. "3-0-0".
    df["record"] = (
        df["wins"].astype(str) + "-" + df["draws"].astype(str) + "-" + df["losses"].astype(str)
    )
    return df


df = load_data()

st.set_page_config(page_title="Hype vs. Reality — 2026 World Cup", page_icon="⚽", layout="wide")

# --- Header ---------------------------------------------------------------
st.title("⚽ Hype vs. Reality")
st.subheader("Which 2026 World Cup teams deserve your attention in the knockouts?")
st.caption(SNAPSHOT_LABEL)

# --- KPI cards ------------------------------------------------------------
alive = df[df["still_in_contention"]]
eliminated = df[~df["still_in_contention"]]
under_radar = alive.sort_values("hype_score").iloc[0]       # lowest hype still alive
biggest_flop = eliminated.sort_values("hype_score").iloc[-1]  # highest hype, already out

k1, k2, k3, k4 = st.columns(4)
k1.metric("🟢 Still in contention", f"{len(alive)} teams")
k2.metric("💎 Top under-the-radar pick", under_radar["team"],
          help="Lowest search interest among teams still alive.")
k3.metric("📉 Biggest overhyped exit", biggest_flop["team"],
          help="Most-Googled team that's already been knocked out.")
k4.metric("🌍 Teams tracked", f"{len(df)}")

st.markdown(
    "**How to read this:** *hype* is how much the world is Googling a team; "
    "*reality* is how they're actually playing. Teams in the **top-left are the "
    "ones to watch** — performing well but under the radar. Teams in the "
    "**bottom-right are overhyped**."
)

# --- Controls -------------------------------------------------------------
only_alive = st.toggle("Show only teams still in contention", value=True)
view = df[df["still_in_contention"]] if only_alive else df

# --- Headline chart: hype vs. performance --------------------------------
# Median lines come from ALL teams (a stable reference) even when filtered.
median_hype = df["hype_score"].median()
median_points = df["points"].median()

if only_alive:
    color_kwargs = dict(
        color="furthest_round",
        color_discrete_map=ROUND_COLORS,
        category_orders={"furthest_round": ["Quarterfinals", "Round of 16"]},
    )
else:
    color_kwargs = dict(
        color="still_in_contention",
        color_discrete_map={True: "#22c55e", False: "#64748b"},
    )

fig = px.scatter(
    view,
    x="hype_score",
    y="points",
    text="team",
    size="hype_score",
    size_max=30,
    hover_data={
        "record": True,
        "goal_difference": True,
        "furthest_round": True,
        "hype_score": ":.0f",
        "points": True,
        "still_in_contention": False,
    },
    labels={
        "hype_score": "HYPE  →  Google search interest (Brazil = 100)",
        "points": "REALITY  →  group-stage points",
        "still_in_contention": "Still in it?",
        "furthest_round": "Furthest round",
    },
    **color_kwargs,
)
fig.update_traces(
    textposition="top center",
    textfont=dict(size=11, color="#e5e7eb"),
    marker=dict(line=dict(width=1, color="rgba(255,255,255,0.35)"), opacity=0.9),
)
fig.add_vline(x=median_hype, line_dash="dot", line_color="gray", opacity=0.35)
fig.add_hline(y=median_points, line_dash="dot", line_color="gray", opacity=0.35)

# Quadrant labels positioned relative to the medians.
x_lo, x_hi = df["hype_score"].min(), df["hype_score"].max()
y_lo, y_hi = df["points"].min(), df["points"].max()
for x, y, label, color, align in [
    (x_lo, y_hi, "★ WATCH THESE — strong but under-hyped", "#22c55e", "left"),
    (x_hi, y_hi, "living up to the hype", "#9ca3af", "right"),
    (x_lo, y_lo, "quietly out of it", "#9ca3af", "left"),
    (x_hi, y_lo, "OVERHYPED", "#f87171", "right"),
]:
    fig.add_annotation(x=x, y=y, text=label, showarrow=False, xanchor=align,
                       font=dict(size=12, color=color), opacity=0.95)

fig.update_layout(
    height=580,
    margin=dict(t=40, b=10, l=10, r=10),
    plot_bgcolor="rgba(0,0,0,0)",
    paper_bgcolor="rgba(0,0,0,0)",
    font=dict(color="#e5e7eb"),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
)
fig.update_xaxes(showgrid=False, zeroline=False)
fig.update_yaxes(showgrid=True, gridcolor="rgba(255,255,255,0.06)", zeroline=False)
st.plotly_chart(fig, width="stretch")

st.divider()

# --- Over/under-hyped callouts -------------------------------------------
col1, col2 = st.columns(2)
with col1:
    st.markdown("#### 🔥 Most **overhyped**")
    st.caption("Lots of buzz, less to show for it on the pitch.")
    over = df.sort_values("hype_gap", ascending=False).head(5)
    st.dataframe(
        over[["team", "hype_score", "points", "furthest_round"]],
        hide_index=True, width="stretch",
    )
with col2:
    st.markdown("#### 💎 Hidden gems **still in it**")
    st.caption("Least-hyped teams still alive — your under-the-radar picks to watch.")
    # Only teams still in contention, ordered by lowest hype = most overlooked.
    gems = (
        df[df["still_in_contention"]]
        .sort_values("hype_score", ascending=True)
        .head(5)
    )
    st.dataframe(
        gems[["team", "hype_score", "points", "furthest_round"]],
        hide_index=True, width="stretch",
    )

# --- Full table -----------------------------------------------------------
with st.expander("See the full data"):
    st.dataframe(
        view.sort_values("hype_score", ascending=False)[
            ["team", "group", "record", "goals_for", "goals_against",
             "goal_difference", "points", "furthest_round",
             "still_in_contention", "hype_score"]
        ],
        hide_index=True, width="stretch",
    )
