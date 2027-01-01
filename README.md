# Red Card Watch — Streamlit app only

A standalone Streamlit dashboard that searches API-Football fixtures for matches with multiple dismissals. There is no Telegram integration, daily scanner, or GitHub Actions workflow.

## Features

- Search a date range (up to 31 days per scan).
- Discover worldwide current competitions that report fixture-event coverage, or enter league IDs manually.
- Count straight red cards and second-yellow dismissals.
- Set the minimum total red cards and early-dismissal cutoff (default: 2 red cards, before minute 75).
- View qualifying matches and export results to CSV.

## Deploy

1. Upload `app.py`, `requirements.txt`, and this README to your GitHub repository.
2. In Streamlit Community Cloud, deploy the repository with `app.py` as the main file.
3. Add this in Streamlit app Settings → Secrets:

```toml
API_FOOTBALL_KEY = "YOUR_API_FOOTBALL_KEY"
```

Alternatively, enter the API key in the app sidebar.

## Notes

- The app scans completed fixtures only.
- Worldwide mode uses API-Football's current league catalogue and filters for reported fixture-event coverage. Actual event availability can vary by competition and match.
- Broad date ranges and large league sets can consume substantial API quota. Start with a short date range.
- This is a historical match scanner, not a prediction or betting guarantee.
