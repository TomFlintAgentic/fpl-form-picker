import os
from collections import defaultdict

import requests
from dotenv import load_dotenv

load_dotenv()

# -----------------------------
# CONFIG
# -----------------------------
PUSHOVER_API_TOKEN = os.getenv("PUSHOVER_API_TOKEN")
PUSHOVER_USER_KEY = os.getenv("PUSHOVER_USER_KEY")

# -----------------------------
# API ENDPOINTS
# -----------------------------
BOOTSTRAP = "https://fantasy.premierleague.com/api/bootstrap-static/"
GW_LIVE = "https://fantasy.premierleague.com/api/event/{gw}/live/"
FIXTURES = "https://fantasy.premierleague.com/api/fixtures/"
PUSHOVER_URL = "https://api.pushover.net/1/messages.json"


# -----------------------------
# CORE HELPERS
# -----------------------------
def get_bootstrap():
    return requests.get(BOOTSTRAP).json()


def get_current_gw():
    data = get_bootstrap()
    for event in data["events"]:
        if event["is_current"]:
            return event["id"]
    raise Exception("No current gameweek found")


# -----------------------------
# REAL PREMIER LEAGUE TABLE
# -----------------------------
def get_real_league_table():
    fixtures = requests.get(FIXTURES).json()

    table = defaultdict(lambda: {
        "played": 0,
        "won": 0,
        "drawn": 0,
        "lost": 0,
        "gf": 0,
        "ga": 0,
        "gd": 0,
        "points": 0
    })

    for f in fixtures:
        if not f["finished"]:
            continue

        h = f["team_h"]
        a = f["team_a"]
        hs = f["team_h_score"]
        as_ = f["team_a_score"]

        table[h]["played"] += 1
        table[a]["played"] += 1
        table[h]["gf"] += hs
        table[h]["ga"] += as_
        table[a]["gf"] += as_
        table[a]["ga"] += hs

        if hs > as_:
            table[h]["won"] += 1
            table[a]["lost"] += 1
            table[h]["points"] += 3
        elif as_ > hs:
            table[a]["won"] += 1
            table[h]["lost"] += 1
            table[a]["points"] += 3
        else:
            table[h]["drawn"] += 1
            table[a]["drawn"] += 1
            table[h]["points"] += 1
            table[a]["points"] += 1

    for tid in table:
        table[tid]["gd"] = table[tid]["gf"] - table[tid]["ga"]

    return table


def get_bottom_three():
    table = get_real_league_table()

    sorted_teams = sorted(
        table.items(),
        key=lambda x: (x[1]["points"], x[1]["gd"], x[1]["gf"])
    )

    return {tid for tid, _ in sorted_teams[:3]}


# -----------------------------
# FIXTURE FILTER (OPPONENTS ONLY)
# -----------------------------
def get_next_gw_fixtures(next_gw):
    fixtures = requests.get(FIXTURES).json()
    return [f for f in fixtures if f["event"] == next_gw]


def get_teams_playing_bottom_three():
    current_gw = get_current_gw()
    next_gw = current_gw + 1

    bottom_three = get_bottom_three()
    fixtures = get_next_gw_fixtures(next_gw)

    eligible = set()

    for f in fixtures:
        home = f["team_h"]
        away = f["team_a"]

        if home in bottom_three:
            eligible.add(away)
        if away in bottom_three:
            eligible.add(home)

    return eligible


# -----------------------------
# FORM OVER LAST 2 GWs (WITH PER-GW BREAKDOWN)
# -----------------------------
def collect_last_two_gw_stats():
    current_gw = get_current_gw()
    gws = [current_gw - 1, current_gw]

    bootstrap = get_bootstrap()
    players = {p["id"]: p for p in bootstrap["elements"]}
    teams = {t["id"]: t["name"] for t in bootstrap["teams"]}

    agg = defaultdict(lambda: {
        "id": None,
        "name": "",
        "team_id": None,
        "team": "",
        "pos": "",
        "price": 0.0,
        "gw": {},
        "total_points": 0
    })

    for gw in gws:
        gw_data = requests.get(GW_LIVE.format(gw=gw)).json()

        for el in gw_data["elements"]:
            pid = el["id"]
            stats = el["stats"]
            p = players[pid]

            entry = agg[pid]
            entry["id"] = pid
            entry["name"] = f"{p['first_name']} {p['second_name']}"
            entry["team_id"] = p["team"]
            entry["team"] = teams[p["team"]]
            entry["pos"] = p["element_type"]
            entry["price"] = p["now_cost"] / 10

            entry["gw"][gw] = {
                "points": stats["total_points"],
                "goals": stats["goals_scored"],
                "assists": stats["assists"],
                "clean_sheets": stats["clean_sheets"]
            }

            entry["total_points"] += stats["total_points"]

    return list(agg.values())


# -----------------------------
# MAIN SELECTION (RANK BY TOTAL POINTS)
# -----------------------------
def get_in_form_vs_bottom_three(top_n=10):
    players = collect_last_two_gw_stats()
    eligible_teams = get_teams_playing_bottom_three()

    filtered = [
        p for p in players
        if p["team_id"] in eligible_teams and p["total_points"] > 0
    ]

    ranked = sorted(filtered, key=lambda x: x["total_points"], reverse=True)
    return ranked[:top_n]


# -----------------------------
# POSITION MAP
# -----------------------------
POS_MAP = {
    1: "GK",
    2: "DEF",
    3: "MID",
    4: "FWD"
}


# -----------------------------
# PUSHOVER NOTIFICATION
# -----------------------------
def send_pushover_message(title, message):
    payload = {
        "token": PUSHOVER_API_TOKEN,
        "user": PUSHOVER_USER_KEY,
        "title": title,
        "message": message
    }
    r = requests.post(PUSHOVER_URL, data=payload)
    print("Pushover response:", r.status_code, r.text)


# -----------------------------
# FORMATTED SUMMARY
# -----------------------------
def format_player_summary(players):
    lines = []
    for p in players:
        pos = POS_MAP.get(p["pos"], "?")
        gws = sorted(p["gw"].keys())

        line = (
            f"{p['name']} ({p['team']}) — {pos} — £{p['price']}\n"
            f"  TOTAL (GW{gws[0]} + GW{gws[1]}): {p['total_points']} pts\n"
        )

        for gw in gws:
            s = p["gw"][gw]
            line += (
                f"    GW{gw}: "
                f"Pts {s['points']}, "
                f"G {s['goals']}, "
                f"A {s['assists']}, "
                f"CS {s['clean_sheets']}\n"
            )

        line += "\n"
        lines.append(line)

    return "".join(lines)


# -----------------------------
# RUN + NOTIFY (TOP 5 + NEXT 5)
# -----------------------------
if __name__ == "__main__":
    results = get_in_form_vs_bottom_three(top_n=10)

    if results:
        top5 = results[:5]
        next5 = results[5:]

        msg1 = format_player_summary(top5)
        msg2 = format_player_summary(next5)

        send_pushover_message("Top 5 In-Form vs Bottom 3", msg1)
        send_pushover_message("Next 5 In-Form vs Bottom 3", msg2)

        print("Two notifications sent!")
    else:
        send_pushover_message(
            "No Eligible Players",
            "No in-form players facing bottom-three teams next GW."
        )
        print("No players found — notification sent.")
