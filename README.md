# FPL Form Player Picker

A small automation that checks the official Fantasy Premier League API each
gameweek, finds players in form (by total points over the last two
gameweeks) who are facing one of the bottom three teams in the real Premier
League table next gameweek, and pushes a ranked shortlist straight to your
phone via Pushover.

Originally built to run on [Pythonista](http://omz-software.com/pythonista/)
(Python for iOS) so the shortlist lands as a push notification before setting
a Fantasy team each week — it's a plain script, so it runs anywhere Python
does.

## How it works

1. Pulls the current gameweek and the real league table from the FPL API.
2. Works out the bottom three teams by points/goal difference/goals for.
3. Finds which teams are facing one of those bottom three next gameweek.
4. Pulls each player's stats over the last two gameweeks and ranks players
   from those eligible teams by total points.
5. Sends the top 5 and next 5 as two separate Pushover notifications.

## Setup

```bash
pip install -r requirements.txt
```

Create a `.env` file:

```
PUSHOVER_API_TOKEN=your-pushover-api-token
PUSHOVER_USER_KEY=your-pushover-user-key
```

Get Pushover keys at [pushover.net](https://pushover.net).

## Run

```bash
python fpl_picker.py
```

## Running on Pythonista (iOS)

Paste `fpl_picker.py` into a new Pythonista script, hardcode your Pushover
keys locally (Pythonista doesn't read `.env` files) or use Pythonista's
`keychain` module to store them securely, then run it manually or schedule it
with an iOS Shortcuts automation before each gameweek deadline.
