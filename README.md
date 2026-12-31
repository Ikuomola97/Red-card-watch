# Red Card Watch

A Streamlit dashboard and scheduled Telegram scanner for football matches with multiple red cards, built with API-Football.

## Detection rules

- Counts straight red cards and second-yellow dismissals.
- A match qualifies when it has at least `MIN_RED_CARDS` dismissals (default: 2).
- Separately counts dismissals strictly before `EARLY_RED_CUTOFF` (default: 75).
- Two red cards can be received by the same team or opposite teams.
- Excludes penalty shootout events because only fixture timeline card events are counted.

## Files

- `app.py` — interactive Streamlit dashboard with date range, league filters and CSV export.
- `daily_scan.py` — scheduled daily scanner that sends Telegram alerts.
- `.github/workflows/daily_scan.yml` — GitHub Actions schedule.
- `requirements.txt` — Python dependencies.

## 1. Deploy the dashboard

1. Create a new GitHub repository, e.g. `red-card-watch`.
2. Upload `app.py`, `daily_scan.py`, `requirements.txt`, this README and the `.github/workflows` folder.
3. In Streamlit Community Cloud, create a new app from the repository and select `app.py` as the entry point.
4. In Streamlit app settings, add this secret:

```toml
API_FOOTBALL_KEY = "YOUR_API_FOOTBALL_KEY"
```

You can also enter the key in the dashboard sidebar, but using Secrets is preferable.

## 2. Configure scheduled Telegram alerts

In GitHub, open **Settings → Secrets and variables → Actions → New repository secret** and add:

- `API_FOOTBALL_KEY` — your API-Football key
- `TELEGRAM_BOT_TOKEN` — token from BotFather
- `TELEGRAM_CHAT_ID` — your Telegram chat or group ID

Optional repository variables:

- `LEAGUE_IDS` — comma-separated API-Football league IDs. Defaults are common men's competitions; edit to match the leagues you monitor.
- `EARLY_RED_CUTOFF` — default `75`.
- `MIN_RED_CARDS` — default `2`.

The workflow runs daily at 07:15 UTC and scans the previous UTC date. You can also run it manually from **Actions → Red Card Watch Daily Scan → Run workflow**.

## 3. League IDs

The dashboard defaults to **Worldwide competitions with event coverage**. It discovers competitions through API-Football's `/leagues?current=true` endpoint and filters for `coverage.fixtures.events = true`, so it can include lower divisions and competitions across many countries without hardcoding a short league list. Women's competitions are filtered out. You can switch to manual league IDs if you want a smaller scan.

The scheduled scanner defaults to `LEAGUE_IDS=ALL` and uses the same worldwide discovery approach. Set the GitHub Actions variable `LEAGUE_IDS` to a comma-separated list of IDs to override it.

API-Football currently advertises more than 1,200 leagues and cups, but only competitions with event coverage are eligible. Coverage can vary by season and fixture; consult the [official coverage list](https://www.api-football.com/coverage) and API docs.

## Notes and limitations

- API-Football data coverage and event labelling can differ by competition. Some providers may record a dismissal as `Second Yellow card`; the scanner includes this.
- The dashboard makes one fixture-list request per league per day, then one event request per completed fixture. Large date ranges or many leagues can use many API calls. Start with a small set of competitions.
- The daily script scans completed matches only. It prints results to the Actions log if Telegram credentials are not configured.
- The alert identifies matches that already had multiple dismissals; it does not predict that a match will have two red cards.
- Check source event timelines manually before making decisions based on an alert.
