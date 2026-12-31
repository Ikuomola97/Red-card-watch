import os
from datetime import date, timedelta
import requests

API_BASE = "https://v3.football.api-sports.io"
API_KEY = os.getenv("API_FOOTBALL_KEY", "")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
LEAGUES = os.getenv("LEAGUE_IDS", "ALL")
CUTOFF = int(os.getenv("EARLY_RED_CUTOFF", "75"))
MINIMUM = int(os.getenv("MIN_RED_CARDS", "2"))

def api_get(endpoint, params):
    r = requests.get(f"{API_BASE}/{endpoint}", headers={"x-apisports-key": API_KEY}, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    if data.get("errors"):
        raise RuntimeError(str(data["errors"]))
    return data.get("response", [])

def season_for(day):
    return day.year if day.month >= 7 else day.year - 1

def discover_event_leagues():
    """Discover worldwide current competitions with fixture-event coverage."""
    items = []
    page = 1
    while True:
        batch = api_get("leagues", {"current": "true", "page": page})
        if not batch:
            break
        items.extend(batch)
        if len(batch) < 100 or page >= 30:
            break
        page += 1
    ids = set()
    for item in items:
        league = item.get("league") or {}
        country = item.get("country") or {}
        seasons = item.get("seasons") or []
        current_seasons = [s for s in seasons if s.get("current")]
        check_seasons = current_seasons or seasons
        events_covered = any(
            ((s.get("coverage") or {}).get("fixtures") or {}).get("events") is True
            for s in check_seasons
        )
        name = str(league.get("name", "")).lower()
        if events_covered and league.get("id") and "women" not in name and "women" not in str(country.get("name", "")).lower():
            ids.add(int(league["id"]))
    return sorted(ids)

def get_reds(fixture_id):
    result = []
    for e in api_get("fixtures/events", {"fixture": fixture_id}):
        if str(e.get("type", "")).lower() != "card":
            continue
        detail = str(e.get("detail", "")).lower()
        if "red card" not in detail and "second yellow" not in detail:
            continue
        t = e.get("time") or {}
        minute = t.get("elapsed")
        if minute is None:
            continue
        result.append({
            "minute": int(minute),
            "extra": t.get("extra"),
            "team": (e.get("team") or {}).get("name", "Unknown"),
            "player": (e.get("player") or {}).get("name", "Unknown"),
            "type": "Second yellow" if "second yellow" in detail else "Straight red",
        })
    return sorted(result, key=lambda x: (x["minute"], x["extra"] or 0))

def telegram(message):
    if not (BOT_TOKEN and CHAT_ID):
        print("Telegram credentials not configured; printing alert instead.")
        print(message)
        return
    requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        json={"chat_id": CHAT_ID, "text": message, "disable_web_page_preview": True},
        timeout=20,
    ).raise_for_status()

def main():
    if not API_KEY:
        raise SystemExit("Missing API_FOOTBALL_KEY environment variable.")
    day = date.fromisoformat(os.getenv("SCAN_DATE", (date.today() - timedelta(days=1)).isoformat()))
    if LEAGUES.strip().upper() == "ALL":
        league_ids = discover_event_leagues()
        print(f"Discovered {len(league_ids)} worldwide competitions with event coverage.")
    else:
        league_ids = [int(x.strip()) for x in LEAGUES.split(",") if x.strip().isdigit()]
    alerts = []
    for league_id in league_ids:
        fixtures = api_get("fixtures", {"date": day.isoformat(), "league": league_id, "season": season_for(day)})
        for f in fixtures:
            fx = f.get("fixture") or {}
            if (fx.get("status") or {}).get("short") not in {"FT", "AET", "PEN"}:
                continue
            fixture_id = fx.get("id")
            if not fixture_id:
                continue
            reds = get_reds(fixture_id)
            early = [r for r in reds if r["minute"] < CUTOFF]
            if len(reds) < MINIMUM:
                continue
            teams = f.get("teams") or {}
            home, away = teams.get("home") or {}, teams.get("away") or {}
            goals = f.get("goals") or {}
            league = f.get("league") or {}
            lines = [
                f"🟥 RED CARD WATCH: {home.get('name')} vs {away.get('name')}",
                f"Competition: {league.get('name')} ({league.get('country')})",
                f"Score: {goals.get('home')} - {goals.get('away')}",
                f"Red cards: {len(reds)} | Before {CUTOFF}': {len(early)}",
                "Dismissals: " + "; ".join(
                    f'{r["minute"]}{"+" + str(r["extra"]) if r["extra"] else ""}′ {r["team"]} — {r["player"]} ({r["type"]})'
                    for r in reds
                ),
                f"Fixture ID: {fixture_id}",
            ]
            alerts.append("\n".join(lines))
    if alerts:
        telegram("\n\n".join(alerts))
    else:
        print(f"No matches with {MINIMUM}+ red cards found on {day.isoformat()}.")

if __name__ == "__main__":
    main()
