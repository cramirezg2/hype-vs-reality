# ⚽ Hype vs. Reality

**A dashboard that compares how much fans are *talking* about each 2026 World Cup team (Google Trends search interest) with how well they're *actually playing* — so a casual fan can spot which teams are worth watching in the knockouts, not just the ones everyone already hypes.**

![Hype vs. Reality dashboard](docs/dashboard.png)

*Snapshot: 2026-07-07, Round of 16 in progress.*

---

## The problem I wanted to solve

During a World Cup, I noticed I decide which knockout games to watch based on **buzz and big names** — but buzz isn't the same thing as who's actually playing well. Household names coast on reputation while genuinely in-form teams fly under the radar.

This tournament made the point for me: **Norway knocked out Brazil and reached the quarterfinals** on a fraction of the search interest, while **Mexico won its group and then crashed out** — yet kept most of the attention. I wanted a single view that separates the noise (hype) from the signal (results).

## Who it's for

A **casual soccer fan** following the knockout rounds who wants a 30-second shortcut to which teams to pay attention to — especially the under-the-radar ones still alive.

**Success looks like:** that fan can name 2–3 under-hyped teams still in contention, in under a minute, without knowing anything about the group stage.

## How I approached it (my thinking)

I treated this like a small product problem rather than a coding exercise, and made a few deliberate calls:

**1. I scoped hard before writing anything.** The temptation was to build a full analytics tool. Instead I wrote down what this is *not*: not a prediction model, not betting odds, not deep match analytics, not real-time. Keeping it a focused "signal vs. noise" view is what makes it usable in 30 seconds.

**2. I inspected the data before trusting it.** For the performance side I scraped the [Wikipedia 2026 World Cup page](https://en.wikipedia.org/wiki/2026_FIFA_World_Cup), but I looked at the *actual* page structure first (149 tables!) rather than guessing at selectors. The 12 group-standings tables were the clean, reliable source for each team's record.

**3. I made an explicit trade-off on stats vs. effort.** I use **group-stage stats** (record, goals, points) for the "reality" numbers, and capture knockout progress with a separate `furthest_round` field. Aggregating knockout scores across 100+ match boxes would've been fragile and slow to build — not worth it for the value it adds. I'd rather ship a clean, defensible metric than a shaky "complete" one, and say so out loud.

**4. I solved the hard measurement problem honestly.** Google Trends normalizes every query to 0–100 *within that query*, so naively pulling each team makes them all look identical. I fixed this with an **anchor team** ("Brazil") included in every batch, then rescaled each batch against it — putting all 48 teams on one comparable scale. That's the difference between a chart that looks right and one that *is* right.

**5. I let the data catch my own bugs.** While building the "still in contention" logic, my script said 13 teams were alive but I'd counted 10 by hand. Chasing that gap surfaced a real bug: three teams (Germany, Netherlands, Australia) lost on **penalty shootouts**, whose result lives in a different part of the page than the main score — so my code wrongly kept them "alive." I also hit a classic gotcha where negative goal differences used a Unicode minus sign that broke number parsing. Both are fixed, and I added a sanity check (`goal difference == goals for − goals against` for all 48 teams).

## What the data showed

- **Hidden gems still in it:** Switzerland (7 points, still alive, but low search interest), Norway (beat Brazil, reached the QF), Colombia, Egypt, Morocco.
- **Overhyped:** Iran, Canada, Portugal — lots of Googling, early exits.
- **The headline contrast:** Mexico had the 2nd-highest hype and won its group, then went out in the Round of 16 — while quieter Argentina and Norway play on.

## Non-goals (what I deliberately left out)

- Not a prediction or betting tool.
- Not full match analytics (xG, possession, lineups).
- Not real-time — it's a snapshot you refresh by re-running the scripts.
- Reality stats are group-stage only; knockout progress is captured by `furthest_round`.

## Data sources

- **Performance:** [2026 FIFA World Cup — Wikipedia](https://en.wikipedia.org/wiki/2026_FIFA_World_Cup) (scraped with requests + BeautifulSoup / pandas).
- **Hype:** Google Trends search interest via `pytrends`.

## Tech stack

Python · pandas · requests + BeautifulSoup · pytrends · Streamlit · Plotly

## How to run it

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

> `pytrends` uses an unofficial Google Trends endpoint that can rate-limit. `fetch_hype.py` retries with backoff and saves partial results if it's throttled.

## If I had more time

- A live-deployed link (Streamlit Community Cloud) so no setup is needed.
- Team flags/badges in the chart for faster scanning.
- A "hype trend" sparkline per team to show buzz rising or fading during the tournament.
- Fold knockout results into the performance stats for a fuller "reality" score.
