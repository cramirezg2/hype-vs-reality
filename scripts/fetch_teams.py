"""
fetch_teams.py — Scrape the current state of the 2026 FIFA World Cup.

Pulls, for every team, their group-stage record (matches played, W/D/L, goals
for/against, goal difference, points) plus how far they've gotten in the
knockout stage and whether they're still in contention.

Source: https://en.wikipedia.org/wiki/2026_FIFA_World_Cup
Output: data/teams.csv

Design notes (this is a scrappy portfolio project, kept deliberately simple):
- The W/D/L/GF/GA/GD numbers come from the 12 group-standings tables, so they
  reflect the GROUP STAGE ONLY. Knockout progress is captured separately by the
  `furthest_round` column rather than folded into the goal totals.
- If a field can't be found we log a clear message and save what we have,
  rather than crashing.
"""

import io
import re
import sys
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

URL = "https://en.wikipedia.org/wiki/2026_FIFA_World_Cup"
# Wikipedia rejects the default python-requests user agent, so send a real one.
HEADERS = {"User-Agent": "Mozilla/5.0 (hype-vs-reality portfolio project; educational use)"}

# Output goes to data/teams.csv relative to the project root (parent of scripts/).
PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PATH = PROJECT_ROOT / "data" / "teams.csv"

# Knockout rounds in order, from earliest to latest. Used to work out how far
# each team got: the last round its name shows up in is its furthest round.
KNOCKOUT_ROUNDS = ["Round of 32", "Round of 16", "Quarterfinals", "Semifinals", "Final"]
ROUND_ORDER = ["Group stage"] + KNOCKOUT_ROUNDS


def fetch_html():
    """Download the page HTML. Raises if the request fails."""
    resp = requests.get(URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    return resp.text


def clean_team_name(raw):
    """Strip Wikipedia cruft from a team name.

    Examples: 'Mexico (H)' -> 'Mexico', 'Brazil[a]' -> 'Brazil'.
    The '(H)' marks the host nations; '[a]' style markers are footnotes.
    """
    name = str(raw)
    name = re.sub(r"\[.*?\]", "", name)   # footnotes like [a], [E]
    name = re.sub(r"\(H\)", "", name)     # host marker
    name = name.strip()
    return name


def clean_number(raw):
    """Strip footnote markers and '+' signs, return a plain integer.

    Wikipedia tags some cells with footnotes (e.g. points '7[a]') and writes
    goal difference with a leading '+' ('+3') and a Unicode minus sign for
    negatives ('−6', U+2212) — which pandas won't parse unless we normalize it
    to an ASCII hyphen. We want clean numbers in the CSV.
    """
    s = re.sub(r"\[.*?\]", "", str(raw))          # drop footnotes like [a]
    s = s.replace("−", "-").replace("+", "").strip()  # U+2212 minus -> ASCII '-'
    return pd.to_numeric(s, errors="coerce")


def parse_group_standings(html):
    """Return a DataFrame of every team's group-stage record.

    Finds the 12 group tables (they're the only ones with both a 'Pld' and a
    'Qualification' column and exactly 4 rows) and stacks them, tagging each
    team with its group letter (A, B, C, ...) based on page order.
    """
    all_tables = pd.read_html(io.StringIO(html))

    group_frames = []
    group_letter = ord("A")
    for t in all_tables:
        cols = [str(c) for c in t.columns]
        is_group_table = "Pld" in cols and "Qualification" in cols and len(t) == 4
        if not is_group_table:
            continue

        # The team column is named "Teamvte" (view-talk-edit links get appended).
        team_col = next(c for c in t.columns if str(c).startswith("Team"))
        df = pd.DataFrame({
            "team": t[team_col].map(clean_team_name),
            "group": chr(group_letter),
            "matches_played": t["Pld"],
            "wins": t["W"],
            "draws": t["D"],
            "losses": t["L"],
            "goals_for": t["GF"],
            "goals_against": t["GA"],
            "goal_difference": t["GD"].map(clean_number),
            "points": t["Pts"].map(clean_number),
        })
        group_frames.append(df)
        group_letter += 1

    if not group_frames:
        print("WARNING: found 0 group-standings tables — the page layout may have "
              "changed. Saving nothing for group stats.")
        return pd.DataFrame()

    print(f"Found {len(group_frames)} group-standings tables.")
    return pd.concat(group_frames, ignore_index=True)


def _first_pair(text):
    """First 'X–Y' number pair in text as (int, int), or None (– is an en dash)."""
    m = re.search(r"(\d+)\s*[–-]\s*(\d+)", text)
    return (int(m.group(1)), int(m.group(2))) if m else None


def parse_score(score_text, box_text=""):
    """Work out who won a knockout match.

    Returns 'home', 'away', or None (couldn't decide / not played yet).

    The `.fscore` cell only holds the regulation (or a.e.t.) score, so a
    penalty shootout shows up there as a draw like '1–1 (a.e.t.)'. In that case
    we look in the full match box, where Wikipedia prints the shootout result as
    an 'X–Y' pair right after the word 'Penalties' (e.g. '... Penalties ... 3–4 ...').
    """
    reg = _first_pair(score_text)
    if reg is None:
        return None  # no score yet (future match)
    if reg[0] != reg[1]:
        return "home" if reg[0] > reg[1] else "away"

    # Regulation was a draw — try to read the penalty shootout from the box.
    if "Penalties" in box_text:
        after = box_text.split("Penalties", 1)[1]
        pen = _first_pair(after)
        if pen and pen[0] != pen[1]:
            return "home" if pen[0] > pen[1] else "away"

    return None  # drawn with no shootout result we can read


def parse_knockout(html, valid_teams):
    """Walk the page and read the knockout match boxes.

    Returns (furthest_round, eliminated):
      - furthest_round: {team -> latest round name it appears in}
      - eliminated: set of teams that lost a knockout match

    `valid_teams` is the set of real team names (from the group tables); it lets
    us ignore bracket placeholders like 'Winner Match 95'.
    """
    soup = BeautifulSoup(html, "lxml")

    furthest_round = {}
    eliminated = set()
    current_round = None

    # Walk headings and match boxes together, in document order.
    for el in soup.find_all(["h2", "h3", "h4", "div"]):
        if el.name in ("h2", "h3", "h4"):
            heading = el.get_text(" ", strip=True).replace("[edit]", "")
            if heading in KNOCKOUT_ROUNDS:
                current_round = heading
            continue

        # Only care about match boxes once we're inside a knockout round.
        if current_round is None or "footballbox" not in (el.get("class") or []):
            continue

        home_el = el.select_one(".fhome")
        away_el = el.select_one(".faway")
        score_el = el.select_one(".fscore")
        if not (home_el and away_el):
            continue

        home = clean_team_name(home_el.get_text(" ", strip=True))
        away = clean_team_name(away_el.get_text(" ", strip=True))

        for team in (home, away):
            if team in valid_teams:
                furthest_round[team] = current_round

        # Record the loser (if the match has a readable result). We pass the
        # whole box text too, so penalty shootouts can be read (see parse_score).
        if score_el is not None:
            winner = parse_score(
                score_el.get_text(" ", strip=True),
                el.get_text(" ", strip=True),
            )
            if winner == "home" and away in valid_teams:
                eliminated.add(away)
            elif winner == "away" and home in valid_teams:
                eliminated.add(home)

    return furthest_round, eliminated


def main():
    print(f"Fetching {URL} ...")
    try:
        html = fetch_html()
    except requests.RequestException as e:
        print(f"ERROR: could not fetch the page: {e}")
        sys.exit(1)

    teams = parse_group_standings(html)
    if teams.empty:
        print("ERROR: no team data parsed — nothing to save.")
        sys.exit(1)

    valid_teams = set(teams["team"])
    furthest_round, eliminated = parse_knockout(html, valid_teams)

    if not furthest_round:
        print("WARNING: no knockout matches found — every team will be marked as "
              "'Group stage'. The knockout section layout may have changed.")

    # Teams that never appear in a knockout box didn't make it out of the group.
    teams["furthest_round"] = teams["team"].map(furthest_round).fillna("Group stage")

    # Still in contention = reached the knockout stage AND hasn't lost there yet.
    reached_knockout = teams["furthest_round"] != "Group stage"
    not_eliminated = ~teams["team"].isin(eliminated)
    teams["still_in_contention"] = reached_knockout & not_eliminated

    # Sort so the most interesting teams (still alive, furthest along) are on top.
    teams["_round_rank"] = teams["furthest_round"].map(ROUND_ORDER.index)
    teams = teams.sort_values(
        ["still_in_contention", "_round_rank", "points"],
        ascending=[False, False, False],
    ).drop(columns="_round_rank").reset_index(drop=True)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    teams.to_csv(OUTPUT_PATH, index=False)

    alive = int(teams["still_in_contention"].sum())
    print(f"\nPulled {len(teams)} teams ({alive} still in contention). Preview:")
    print(teams.head().to_string(index=False))
    print(f"\nSaved to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
