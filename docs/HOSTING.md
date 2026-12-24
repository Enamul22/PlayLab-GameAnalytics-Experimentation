# Streamlit deployment

The application is prepared for **Streamlit Community Cloud** and is not deployed by this repository.

1. Connect the GitHub repository `Enamul22/PlayLab-GameAnalytics-Experimentation` in Streamlit Community Cloud.
2. Choose branch `main`, entrypoint **`app.py`**, and Python **3.12** in advanced settings.
3. Use the root `requirements.txt`; it installs pinned dependencies and the local package. Commit `data/prepared/` with the application.
4. Leave Secrets empty. This app needs no API keys, `DATABASE_URL`, login, external database or `secrets.toml`.
5. Deploy manually, then check both tabs, an experiment report download and the historical/diagnostic modes.

`.streamlit/config.toml` controls the appearance; it is not a secrets template. `.python-version` records the local version, while Community Cloud’s Python selector determines the hosted interpreter. No absolute developer-machine paths are used. Standard editable installation resolves the project directory; `PLAYLAB_ROOT` is an optional absolute root override for alternate packaging layouts.

The app loads prepared Parquet/JSON, not the full raw event database. It makes no provider API calls or background simulation and does not save user state. Free hosted resources can sleep, restart or have resource limits; the prepared artifacts survive because they are part of Git. Browser selections need not survive a fresh session. Larger source rebuilds should be performed locally or in an adequately sized development environment, not at page load.

## Docker locally

```sh
docker build -t playlab:1.0.0 .
docker run --rm -p 8501:8501 playlab:1.0.0
```

Open `http://localhost:8501`. The image binds `0.0.0.0:8501`, sets its own application root and uses Streamlit’s `/_stcore/health` endpoint. A full Docker engine execution is a separate check; see [verification](VERIFICATION.md) for what was run. Docker is optional for Community Cloud.
