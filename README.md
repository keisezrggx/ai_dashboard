# AI Dashboard

An internal dashboard for tracking KULA chatbot performance and reviewing quality-control samples from agent, voice labelling, and hotline workflows.

## Run the dashboard

The current app runs on Streamlit. Use Windows and Python 3.12 with the pinned dependencies in `requirements.txt`. Run these commands from the repository root in PowerShell.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local URL printed by Streamlit and select a page from the sidebar.

## Data and media

The Streamlit pages read the CSVs and media directly from the checkout. Keep these paths relative to the repository root. A standard checkout contains the inputs below.

| Streamlit page | CSV inputs | Media |
| --- | --- | --- |
| KULA Dashboard | `dataset_kula/success_ratio.csv`, `dataset_kula/csat_before_takeout.csv`, `dataset_kula/csat_after_takeout.csv`, `dataset_kula/bad_survey.csv`, `dataset_kula/kula_like_dislike.csv` | None |
| Agent Sample | `dataset_qc/sampling_agent.csv` | Referenced files in `screenshots/` |
| Voice Labelling | `dataset_qc/sampling_voice_labelling.csv` | Referenced files in `screenshots/` and `audio/` |
| Hotline Calibration | `dataset_qc/sampling_hotline.csv` | Referenced files in `screenshots/` and `audio/` |

## Repository layout

| Path | Role |
| --- | --- |
| [`app.py`](app.py) and [`pages/`](pages/) | Streamlit entry point and dashboard pages. Earlier pages are in `pages/archive/`. |
| [`notebooks/`](notebooks/) and [`reports/`](reports/) | Analysis notebooks and report outputs. |
| [`etl/csv_to_sqlite.py`](etl/csv_to_sqlite.py) | Optional, standalone CSV-to-SQLite importer. |
| [`frontend/`](frontend/README.md) | React migration in progress. The navigation is implemented and each route shows a placeholder. |
| [`backend/`](backend/main.py) | FastAPI scaffold with placeholder responses at `/api/dashboard` and `/api/overview`. |
