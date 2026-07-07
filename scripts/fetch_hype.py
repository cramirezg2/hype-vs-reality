"""
fetch_hype.py — Pull Google Trends search interest ("hype") for each team.

Reads the teams from data/teams.csv and, for each one, gets worldwide Google
Trends search interest for "<team> World Cup" over the last 90 days. The average
interest becomes that team's hype score.

Output: data/hype.csv  (columns: team, hype_score)

Why the anchor term (the tricky bit):
    Google Trends scales every query to 0–100 *relative to the top result in
    that query*. So if we looked up each team on its own, they'd all peak at 100
    and be meaningless to compare. Instead we put one fixed "anchor" team in
    every batch and rescale each batch against it, which puts all teams on one
    common 0–100 scale (anchor = 100).

Heads-up: pytrends scrapes an unofficial Google endpoint that rate-limits hard.
If Google pushes back (HTTP 429), we retry a few times with backoff and, if it
still fails, save what we have and say so rather than crashing.
"""

import sys
import time
from pathlib import Path

import pandas as pd
from pytrends.request import TrendReq

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEAMS_PATH = PROJECT_ROOT / "data" / "teams.csv"
OUTPUT_PATH = PROJECT_ROOT / "data" / "hype.csv"

ANCHOR = "Brazil"            # fixed reference team included in every batch
KEYWORD_SUFFIX = " World Cup"  # scopes searches to the tournament, not the country
TIMEFRAME = "today 3-m"     # last ~90 days: buildup + tournament so far
GEO = ""                    # worldwide
BATCH_SIZE = 4              # 4 teams + 1 anchor = 5 terms (Google's max per query)
PAUSE_SECONDS = 3          # be polite between requests to dodge rate limits
MAX_RETRIES = 3


def keyword_for(team):
    return f"{team}{KEYWORD_SUFFIX}"


def mean_interest(pytrends, terms):
    """Return {term -> mean interest} for up to 5 terms, with retry on failure.

    Returns None if Google keeps rejecting us after MAX_RETRIES.
    """
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            pytrends.build_payload(terms, timeframe=TIMEFRAME, geo=GEO)
            df = pytrends.interest_over_time()
            if df.empty:
                return {t: 0.0 for t in terms}
            df = df.drop(columns=[c for c in ("isPartial",) if c in df.columns])
            return {t: float(df[t].mean()) if t in df.columns else 0.0 for t in terms}
        except Exception as e:
            wait = PAUSE_SECONDS * attempt * 2
            print(f"  attempt {attempt}/{MAX_RETRIES} failed ({type(e).__name__}: {e}); "
                  f"waiting {wait}s...")
            time.sleep(wait)
    return None


def main():
    if not TEAMS_PATH.exists():
        print(f"ERROR: {TEAMS_PATH} not found. Run scripts/fetch_teams.py first.")
        sys.exit(1)

    teams = pd.read_csv(TEAMS_PATH)["team"].tolist()
    print(f"Fetching Google Trends hype for {len(teams)} teams "
          f"(anchor = {ANCHOR!r}, timeframe = {TIMEFRAME})...")

    # Anchor should not also appear as one of the batched teams.
    other_teams = [t for t in teams if t != ANCHOR]
    anchor_kw = keyword_for(ANCHOR)

    pytrends = TrendReq(hl="en-US", tz=0)
    hype = {}          # team -> anchor-relative interest
    anchor_values = []  # anchor's mean in each batch (should be similar; we average)

    batches = [other_teams[i:i + BATCH_SIZE] for i in range(0, len(other_teams), BATCH_SIZE)]
    for bi, batch in enumerate(batches, 1):
        terms = [anchor_kw] + [keyword_for(t) for t in batch]
        print(f"Batch {bi}/{len(batches)}: {batch}")

        means = mean_interest(pytrends, terms)
        if means is None:
            print(f"\nERROR: Google Trends kept rate-limiting us (batch {bi}). "
                  f"Saving the {len(hype)} teams pulled so far.")
            break

        anchor_mean = means.get(anchor_kw, 0.0)
        if anchor_mean <= 0:
            # Anchor had no signal in this batch — can't rescale reliably; skip.
            print(f"  WARNING: anchor had zero interest in batch {bi}; "
                  f"leaving these teams unscaled for now.")
            for t in batch:
                hype[t] = means.get(keyword_for(t), 0.0)
        else:
            anchor_values.append(anchor_mean)
            # Rescale so the anchor is 100 in every batch -> teams are comparable.
            for t in batch:
                hype[t] = means.get(keyword_for(t), 0.0) / anchor_mean * 100.0

        time.sleep(PAUSE_SECONDS)

    if not hype:
        print("ERROR: no hype data pulled at all — nothing to save.")
        sys.exit(1)

    # Give the anchor itself a score too (100 by definition of the scale).
    hype[ANCHOR] = 100.0

    result = (
        pd.DataFrame({"team": list(hype.keys()), "hype_score": list(hype.values())})
        .assign(hype_score=lambda d: d["hype_score"].round(1))
        .sort_values("hype_score", ascending=False)
        .reset_index(drop=True)
    )
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT_PATH, index=False)

    print(f"\nPulled hype for {len(result)} teams. Preview:")
    print(result.head().to_string(index=False))
    print(f"\nSaved to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
