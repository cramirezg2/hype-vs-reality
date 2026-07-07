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
SNAPSHOT_LABEL = "Snapshot: 2026-07-07 — Round of 16 in progress"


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

st.title("⚽ Hype vs. Reality")
st.subheader("Which 2026 World Cup teams deserve your attention in the knockouts?")
st.caption(SNAPSHOT_LABEL)

st.markdown(
    "**The idea:** *hype* is how much the world is Googling a team; *reality* is how "
    "they're actually playing. Teams in the **top-left are the ones to watch** — "
    "performing well but under the radar. Teams in the **bottom-right are overhyped**."
)

# --- Controls -------------------------------------------------------------
only_alive = st.toggle("Show only teams still in contention", value=True)
view = df[df["still_in_contention"]] if only_alive else df

# --- Headline chart: hype vs. performance --------------------------------
# Median lines come from ALL teams (a stable reference) even when filtered.
median_hype = df["hype_score"].median()
median_points = df["points"].median()

fig = px.scatter(
    view,
    x="hype_score",
    y="points",
    text="team",
    color="furthest_round" if only_alive else "still_in_contention",
    size="hype_score",
    size_max=28,
    hover_data={
        "record": True,
        "goal_difference": True,
        "furthest_round": True,
        "hype_score": ":.0f",
        "points": True,
    },
    labels={
        "hype_score": "Hype  →  (Google search interest, Brazil = 100)",
        "points": "Reality  →  (group-stage points)",
        "still_in_contention": "Still in it?",
        "furthest_round": "Furthest round",
    },
)
fig.update_traces(textposition="top center", textfont_size=10)
fig.add_vline(x=median_hype, line_dash="dot", line_color="gray", opacity=0.5)
fig.add_hline(y=median_points, line_dash="dot", line_color="gray", opacity=0.5)

# Quadrant labels positioned relative to the medians.
x_lo, x_hi = df["hype_score"].min(), df["hype_score"].max()
y_lo, y_hi = df["points"].min(), df["points"].max()
for x, y, label, color in [
    (x_lo, y_hi, "★ Watch these: strong but under-hyped", "green"),
    (x_hi, y_hi, "Living up to the hype", "gray"),
    (x_lo, y_lo, "Quietly out of it", "gray"),
    (x_hi, y_lo, "Overhyped", "crimson"),
]:
    fig.add_annotation(x=x, y=y, text=label, showarrow=False,
                       font=dict(size=11, color=color), opacity=0.9)

fig.update_layout(height=560, margin=dict(t=30))
st.plotly_chart(fig, width="stretch")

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
