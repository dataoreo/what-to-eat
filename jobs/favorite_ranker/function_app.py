"""Daily 06:00 KST favorite ranking snapshot job."""
from __future__ import annotations

import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

import azure.functions as func
import mysql.connector


app = func.FunctionApp()
SEOUL_TIMEZONE = ZoneInfo("Asia/Seoul")


def _database_connection():
    required = ("DB_HOST", "DB_USER", "DB_PASSWORD", "DB_NAME")
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise RuntimeError(f"Missing required database settings: {', '.join(missing)}")
    return mysql.connector.connect(
        host=os.environ["DB_HOST"],
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
        charset="utf8mb4",
    )


def refresh_daily_favorite_rankings() -> dict:
    """Atomically replace the latest top-five snapshot."""
    refreshed_at = datetime.now(SEOUL_TIMEZONE).replace(tzinfo=None)
    snapshot_date = refreshed_at.date()
    connection = _database_connection()
    cursor = connection.cursor()
    try:
        cursor.execute(
            """SELECT r.recipe_id, COUNT(*) AS favorite_count
               FROM recipe_favorites AS f
               JOIN recipes AS r ON r.recipe_id = f.recipe_id
               GROUP BY r.recipe_id
               ORDER BY favorite_count DESC, r.recipe_name ASC, r.recipe_id ASC
               LIMIT 5"""
        )
        rankings = cursor.fetchall()
        connection.commit()
        connection.start_transaction()
        cursor.execute("DELETE FROM favorite_rank_snapshot")
        if rankings:
            cursor.executemany(
                """INSERT INTO favorite_rank_snapshot
                   (rank_position, recipe_id, favorite_count, snapshot_date, refreshed_at)
                   VALUES (%s, %s, %s, %s, %s)""",
                [
                    (position, recipe_id, count, snapshot_date, refreshed_at)
                    for position, (recipe_id, count) in enumerate(rankings, start=1)
                ],
            )
        connection.commit()
        return {
            "snapshot_date": snapshot_date.isoformat(),
            "refreshed_at": refreshed_at.isoformat(timespec="seconds"),
            "count": len(rankings),
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()


@app.timer_trigger(
    schedule="0 0 21 * * *",  # 21:00 UTC = 06:00 the next day in Korea.
    arg_name="timer",
    run_on_startup=False,
    use_monitor=True,
)
def update_favorite_ranking(timer: func.TimerRequest) -> None:
    if timer.past_due:
        logging.warning("Favorite ranking timer is past due; refreshing now.")
    result = refresh_daily_favorite_rankings()
    logging.info(
        "Favorite ranking snapshot refreshed: date=%s count=%d",
        result["snapshot_date"],
        result["count"],
    )
