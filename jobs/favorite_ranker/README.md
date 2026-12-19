# Daily favorite ranking function

This Azure Functions Python v2 timer job creates the latest top-five favorite snapshot every day at **06:00 Asia/Seoul**.

## Schedule

The timer uses `0 0 21 * * *` in UTC. Azure Functions NCRONTAB schedules default to UTC; 21:00 UTC is 06:00 KST on the following day. This avoids relying on `WEBSITE_TIME_ZONE`, which is unsupported for Linux Consumption plans. The snapshot date and refresh timestamp are generated using `Asia/Seoul` in Python.

## Database settings

The Function App's Storage setting is provisioned with the app. Set the database values in Function App environment settings and keep credentials out of this folder and Git:

- `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`: MySQL connection settings.

For local `local.settings.json`, use `AzureWebJobsStorage` and `FUNCTIONS_WORKER_RUNTIME=python`. Flex Consumption stores the Python runtime selection in the Function App configuration, so don't add `FUNCTIONS_WORKER_RUNTIME` as an app setting there.

Use a dedicated server-side MySQL account for the Function App (for example, `whattoeat_ranker`); it is not an application-user login. Grant it `SELECT` on `recipes` and `recipe_favorites`, and `DELETE` and `INSERT` on `favorite_rank_snapshot`. Keep the administrator account for schema changes and ETL only.

## Run locally

Install Azure Functions Core Tools. From the repository root, install the shared dependencies with `python -m pip install -r requirements.txt`. Copy `local.settings.example.json` to `local.settings.json`, fill the local database settings, then run `func start` from this folder. The example settings file is safe to commit; the real `local.settings.json` is ignored and excluded from deployment. The timer runs on schedule; a manual refresh during development can call `refresh_daily_favorite_rankings()` from a Python shell.

## Deploy

Create a separate Azure Function App using the Python v2 programming model and set the application settings above. After running database migration `002_daily_favorite_rank_snapshot.sql`, publish from the repository root with `./jobs/favorite_ranker/publish.ps1 -FunctionAppName <APP_NAME>` in PowerShell. The script stages `function_app.py`, `host.json`, the shared `services/db.py` connection module, and a temporary copy of the repository-root `requirements.txt`, so the root file remains the single dependency source. It explicitly selects the Python worker for Flex Consumption and requests a remote build. The Streamlit App Service and timer Function App are separate Azure apps but can point to the same MySQL database.

Azure references: [Timer trigger](https://learn.microsoft.com/en-us/azure/azure-functions/functions-bindings-timer), [Python Functions developer guide](https://learn.microsoft.com/en-us/azure/azure-functions/functions-reference-python).
