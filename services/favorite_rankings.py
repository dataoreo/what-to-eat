"""Daily favorite ranking snapshot generation."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from services.recommend import get_connection


SEOUL_TIMEZONE = ZoneInfo("Asia/Seoul")


def refresh_daily_favorite_rankings() -> dict:
    """Replace the latest snapshot with the current global top five."""
    refreshed_at = datetime.now(SEOUL_TIMEZONE).replace(tzinfo=None)
    snapshot_date = refreshed_at.date()
    connection = get_connection()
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
