# Daily favorite ranking function

This Azure Functions Python v2 timer job creates the latest top-five favorite snapshot every day at **06:00 Asia/Seoul**.

## Schedule

The timer uses `0 0 21 * * *` in UTC. Azure Functions NCRONTAB schedules default to UTC; 21:00 UTC is 06:00 KST on the following day. This avoids relying on `WEBSITE_TIME_ZONE`, which is unsupported for Linux Consumption plans. The snapshot date and refresh timestamp are generated using `Asia/Seoul` in Python.

## Database settings

Configure these Function App application settings. Keep credentials in Azure settings, not in this folder or Git:

- `AzureWebJobsStorage`: the Function App storage connection setting required by the timer runtime.
- `FUNCTIONS_WORKER_RUNTIME`: `python`.
- `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`: MySQL connection settings.

The database account needs `SELECT` on `recipes` and `recipe_favorites`, plus `SELECT`, `DELETE`, and `INSERT` on `favorite_rank_snapshot`.

## Run locally

Install Azure Functions Core Tools. From the repository root, install the shared dependencies with `python -m pip install -r requirements.txt`. Copy `local.settings.example.json` to `local.settings.json`, fill the local database settings, then run `func start` from this folder. The example settings file is safe to commit; the real `local.settings.json` is ignored and excluded from deployment. The timer runs on schedule; a manual refresh during development can call `refresh_daily_favorite_rankings()` from a Python shell.

## Deploy

Create a separate Azure Function App using the Python v2 programming model and set the application settings above. After running database migration `002_daily_favorite_rank_snapshot.sql`, publish from the repository root with `./jobs/favorite_ranker/publish.ps1 -FunctionAppName <APP_NAME>` in PowerShell. The script stages only `function_app.py`, `host.json`, and a temporary copy of the repository-root `requirements.txt`, so the root file remains the single dependency source. Azure Functions remote build installs the staged dependencies. The Streamlit App Service and timer Function App are separate Azure apps but can point to the same MySQL database.

Azure references: [Timer trigger](https://learn.microsoft.com/en-us/azure/azure-functions/functions-bindings-timer), [Python Functions developer guide](https://learn.microsoft.com/en-us/azure/azure-functions/functions-reference-python).
