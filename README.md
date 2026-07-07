# Hype vs. Reality

A dashboard comparing **fan excitement** (Google Trends search volume) with
**actual on-field performance** for teams in the 2026 FIFA World Cup — so a
casual fan can quickly spot which teams are actually worth watching in the
knockout rounds, not just the ones everyone's already talking about.

![snapshot](https://img.shields.io/badge/snapshot-2026--07--07-blue) *(Round of 16 in progress)*

## Problem

During a World Cup, casual fans decide which knockout games to watch based on
**buzz and big names** — but buzz isn't the same as who's actually playing well.
Household names coast on reputation while genuinely in-form teams fly under the
radar. (This tournament: Norway knocked out Brazil and reached the quarterfinals
with a fraction of the search interest, while Mexico won its group then crashed
out — yet kept all the attention.)

## Target User

A **casual soccer fan** following the 2026 World Cup knockouts who wants a
30-second shortcut to which teams to pay attention to — especially the
under-the-radar ones still in contention.

## Solution

A Streamlit dashboard that plots every team on two axes:
- **Hype** — worldwide Google Trends search interest.
- **Reality** — on-field performance (group-stage record + how far they've advanced).

Teams in the **top-left** (strong but under-hyped) are the ones to watch; teams
in the **bottom-right** are overhyped. Callouts surface the *most overhyped*
teams and the *hidden gems still in it*.

## Success Metric

A casual fan can, in **under a minute**, name 2–3 under-the-radar teams still in
contention that are worth watching.

## Non-Goals

- Not a prediction model or betting-odds tool.
- Not full match analytics (xG, possession, lineups, etc.).
- Not real-time — it's a **snapshot** refreshed by re-running the scripts.
- Performance stats are **group-stage only**; knockout progress is captured by
  the `furthest_round` field rather than folded into goal totals (a deliberate
  scope choice for a one-week build — see the note in `scripts/fetch_teams.py`).

## Data Sources

- **Performance:** [2026 FIFA World Cup — Wikipedia](https://en.wikipedia.org/wiki/2026_FIFA_World_Cup),
  scraped with requests + BeautifulSoup / pandas.
- **Hype:** Google Trends search interest via `pytrends`.

## Tech Stack

Python · pandas · requests + BeautifulSoup · pytrends · Streamlit · Plotly

## How to Run

```bash
# 1. Set up the environment
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 2. Pull the data (writes to data/)
python scripts/fetch_teams.py     # performance -> data/teams.csv
python scripts/fetch_hype.py      # Google Trends hype -> data/hype.csv

# 3. Launch the dashboard
streamlit run app/dashboard.py    # opens at http://localhost:8501
```

> Note: `pytrends` uses an unofficial Google Trends endpoint that can rate-limit.
> `fetch_hype.py` retries with backoff and saves partial results if it's throttled.
