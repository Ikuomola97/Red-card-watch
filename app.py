import os
from datetime import date, timedelta
import requests
import pandas as pd
import streamlit as st

API_BASE = "https://v3.football.api-sports.io"
DEFAULT_LEAGUES = "39,40,41,42,43,44,45,48,61,78,88,94,135,140"


st.set_page_config(page_title="Red Card Watch", page_icon="🟥", layout="wide")
st.title("🟥 Red Card Watch")
st.caption("Find football matches with multiple dismissals, especially two or more before a chosen minute.")

def get_api_key():
    try:
        return st.secrets.get("API_FOOTBALL_KEY", "")
    except Exception:
        return os.getenv("API_FOOTBALL_KEY", "")

def api_get(endpoint, params, api_key):
    response = requests.get(
        f"{API_BASE}/{endpoint}",
        headers={"x-apisports-key": api_key},
        params=params,
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("errors"):
        raise RuntimeError(str(payload["errors"]))
    return payload.get("response", [])

def season_for(day):
    return day.year if day.month >= 7 else day.year - 1

@st.cache_data(ttl=3600, show_spinner=False)
def get_worldwide_event_leagues(api_key):
    """Return current competitions whose season reports fixture-event coverage."""
    all_items = []
    page = 1
    while True:
        response = requests.get(
            f"{API_BASE}/leagues",
            headers={"x-apisports-key": api_key},
            params={"current": "true", "page": page},
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("errors"):
            raise RuntimeError(str(payload["errors"]))
        batch = payload.get("response", [])
        if not batch:
            break
        all_items.extend(batch)
        paging = payload.get("paging") or {}
        total_pages = int(paging.get("total", page))
        if page >= total_pages:
            break
        page += 1

    eligible = []
    for item in all_items:
        league = item.get("league") or {}
        country = item.get("country") or {}
        seasons = item.get("seasons") or []
        current_seasons = [s for s in seasons if s.get("current")]
        event_ok = any(
            ((s.get("coverage") or {}).get("fixtures") or {}).get("events") is True
            for s in (current_seasons or seasons)
        )
        name = str(league.get("name", "")).lower()
        if not event_ok or not league.get("id") or "women" in name:
            continue
        eligible.append({
            "id": int(league["id"]),
            "name": league.get("name", "Unknown competition"),
            "country": country.get("name", "International"),
            "type": league.get("type", ""),
        })
    deduped = {x["id"]: x for x in eligible}
    return sorted(deduped.values(), key=lambda x: (x["country"], x["name"]))

def red_card_events(fixture_id, api_key):
    events = api_get("fixtures/events", {"fixture": fixture_id}, api_key)
    found = []
    for event in events:
        if str(event.get("type", "")).lower() != "card":
            continue
        detail = str(event.get("detail", "")).lower()
        # API-Football labels dismissals as Red Card or Second Yellow card.
        if "red card" not in detail and "second yellow" not in detail:
            continue
        time_data = event.get("time") or {}
        minute = time_data.get("elapsed")
        extra = time_data.get("extra")
        if minute is None:
            continue
        team = (event.get("team") or {}).get("name", "Unknown")
        player = (event.get("player") or {}).get("name", "Unknown")
        found.append({
            "minute": int(minute),
            "extra": extra,
            "team": team,
            "player": player,
            "card_type": "Second yellow" if "second yellow" in detail else "Straight red",
        })
    return sorted(found, key=lambda x: (x["minute"], x["extra"] or 0))

def scan_day(day, league_ids, cutoff, minimum, api_key, include_unfinished=False):
    rows = []
    for league_id in league_ids:
        fixtures = api_get(
            "fixtures",
            {"date": day.isoformat(), "league": league_id, "season": season_for(day)},
            api_key,
        )
        for fixture in fixtures:
            fixture_data = fixture.get("fixture") or {}
            status = (fixture_data.get("status") or {}).get("short", "")
            if not include_unfinished and status not in {"FT", "AET", "PEN"}:
                continue
            fixture_id = fixture_data.get("id")
            if not fixture_id:
                continue
            cards = red_card_events(fixture_id, api_key)
            early_cards = [c for c in cards if c["minute"] < cutoff]
            if len(cards) < minimum:
                continue
            home = (fixture.get("teams") or {}).get("home") or {}
            away = (fixture.get("teams") or {}).get("away") or {}
            goals = fixture.get("goals") or {}
            league = fixture.get("league") or {}
            rows.append({
                "Date": day.isoformat(),
                "League": league.get("name", ""),
                "Country": league.get("country", ""),
                "Match": f'{home.get("name", "Home")} vs {away.get("name", "Away")}',
                "Score": f'{goals.get("home")} - {goals.get("away")}',
                "Total red cards": len(cards),
                f"Red cards before {cutoff}'": len(early_cards),
                "All red-card minutes": ", ".join(
                    f'{c["minute"]}{"+" + str(c["extra"]) if c["extra"] else ""}′ {c["team"]} ({c["card_type"]})'
                    for c in cards
                ),
                "Fixture ID": fixture_id,
                "Status": status,
            })
    return rows

with st.sidebar:
    st.header("Scan settings")
    api_key = get_api_key()
    if not api_key:
        api_key = st.text_input("API-Football API key", type="password", help="Or save API_FOOTBALL_KEY in Streamlit Secrets.")
    start_date = st.date_input("Start date", value=date.today() - timedelta(days=7))
    end_date = st.date_input("End date", value=date.today())
    league_mode = st.radio(
        "Competition coverage",
        ["Worldwide competitions with event coverage", "Choose league IDs manually"],
        help="Worldwide mode loads competitions from your API-Football account and filters for fixture event coverage.",
    )
    if league_mode == "Choose league IDs manually":
        league_text = st.text_area("League IDs (comma-separated)", value=DEFAULT_LEAGUES, height=100)
    else:
        league_text = ""
        st.caption("Worldwide mode discovers eligible leagues automatically when you start the scan.")
    cutoff = st.number_input("Early red-card cutoff (minute)", min_value=1, max_value=120, value=75)
    minimum = st.number_input("Minimum red cards in match", min_value=2, max_value=10, value=2)
    scan_button = st.button("Scan matches", type="primary", use_container_width=True)

st.info("A match qualifies when it has at least the selected total number of red cards. The early-card column separately counts dismissals before your cutoff minute.")

if start_date > end_date:
    st.error("Start date must be on or before end date.")
    st.stop()

league_ids = []
for item in league_text.replace("\n", ",").split(","):
    item = item.strip()
    if item and item.isdigit():
        league_ids.append(int(item))
league_ids = sorted(set(league_ids))

if scan_button:
    if not api_key:
        st.error("Enter your API-Football key or add API_FOOTBALL_KEY to Streamlit Secrets.")
    else:
        days = (end_date - start_date).days + 1
        if days > 31:
            st.warning("For API usage and speed, scan no more than 31 days at a time.")
            st.stop()
        results = []
        progress = st.progress(0)
        status_box = st.empty()
        try:
            if league_mode == "Worldwide competitions with event coverage":
                worldwide = get_worldwide_event_leagues(api_key)
                league_ids = [x["id"] for x in worldwide]
                st.write(f"Loaded **{len(league_ids)} competitions** with reported fixture-event coverage.")
                with st.expander("View competitions included"):
                    st.dataframe(pd.DataFrame(worldwide), use_container_width=True, hide_index=True)
            if not league_ids:
                st.error("No eligible leagues found. Try manual league IDs or check your API-Football key.")
                st.stop()
            for i in range(days):
                day = start_date + timedelta(days=i)
                status_box.write(f"Scanning {day.isoformat()}…")
                results.extend(scan_day(day, league_ids, int(cutoff), int(minimum), api_key))
                progress.progress((i + 1) / days)
            st.session_state["red_card_results"] = results
            st.session_state["red_card_cutoff"] = int(cutoff)
            st.session_state["red_card_minimum"] = int(minimum)
            status_box.success("Scan complete.")
        except Exception as exc:
            st.error(f"Scan failed: {exc}")

if "red_card_results" in st.session_state:
    results = st.session_state["red_card_results"]
    df = pd.DataFrame(results)
    if df.empty:
        st.warning("No qualifying matches were found for the selected dates and leagues.")
    else:
        # Match the exact column label generated by scan_day (ASCII apostrophe).
        early_col = f"Red cards before {st.session_state['red_card_cutoff']}'"
        if early_col not in df.columns:
            st.error(
                "The early-red-card results column is missing. "
                f"Expected {early_col!r}; available columns: {list(df.columns)}"
            )
            st.stop()
        early_count = int((df[early_col] >= 2).sum())
        c1, c2, c3 = st.columns(3)
        c1.metric("Qualifying matches", len(df))
        c2.metric("Matches with 2+ early reds", early_count)
        c3.metric("Highest red-card count", int(df["Total red cards"].max()))
        st.subheader("Qualifying matches")
        st.dataframe(df.sort_values(["Date", "Total red cards"], ascending=[False, False]), use_container_width=True, hide_index=True)
        st.download_button(
            "Download results as CSV",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="red_card_watch_results.csv",
            mime="text/csv",
        )
        st.subheader("Early-dismissal shortlist")
        early_df = df[df[early_col] >= 2]
        if early_df.empty:
            st.caption("No match had at least two dismissals before the selected cutoff.")
        else:
            st.dataframe(early_df, use_container_width=True, hide_index=True)

st.markdown("---")
st.caption("Important: API-Football event labels and coverage can vary by competition. Check the match event timeline before relying on a result. This is a research scanner, not a prediction or betting guarantee.")
