"""Persistence for anonymous browser pantry items and recipe favorites."""
from __future__ import annotations

import json
import uuid

from services.recommend import get_connection


MAX_PANTRY_ITEMS = 100
MAX_INGREDIENT_LENGTH = 100
SAMPLE_RECIPE_IDS = ("21", "232", "253", "275", "2958")


def _browser_id(value: object) -> str:
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("브라우저 식별자가 올바르지 않습니다. 페이지를 새로고침해 주세요.") from exc


def _clean_ingredients(values: object) -> list[str]:
    if not isinstance(values, list):
        raise ValueError("재료 목록 형식이 올바르지 않습니다.")
    cleaned = []
    seen = set()
    for value in values[:MAX_PANTRY_ITEMS]:
        if not isinstance(value, str):
            continue
        name = value.strip()
        if not name or len(name) > MAX_INGREDIENT_LENGTH or name in seen:
            continue
        seen.add(name)
        cleaned.append(name)
    return cleaned


def _ensure_browser(cursor, browser_id: str, initial_ingredients: list[str] | None = None) -> None:
    cursor.execute(
        """INSERT IGNORE INTO anonymous_users (browser_id, pantry_items)
           VALUES (%s, %s)""",
        (browser_id, json.dumps(initial_ingredients or [], ensure_ascii=False)),
    )


def _favorite_ids(cursor, browser_id: str) -> list[str]:
    cursor.execute(
        "SELECT recipe_id FROM recipe_favorites WHERE browser_id = %s ORDER BY created_at DESC",
        (browser_id,),
    )
    return [str(row[0]) for row in cursor.fetchall()]


def _user_favorite_recipes(cursor, browser_id: str) -> list[dict]:
    cursor.execute(
        """SELECT r.recipe_id, r.recipe_name, r.category, r.cooking_method, r.image_url
           FROM recipe_favorites AS f
           JOIN recipes AS r ON r.recipe_id = f.recipe_id
           WHERE f.browser_id = %s
           ORDER BY f.created_at DESC, r.recipe_name ASC""",
        (browser_id,),
    )
    return [
        {
            "recipe_id": str(row[0]),
            "recipe_name": row[1],
            "category": row[2],
            "cooking_method": row[3],
            "image_url": row[4],
        }
        for row in cursor.fetchall()
    ]


def _top_favorites(cursor) -> tuple[list[dict], str | None]:
    cursor.execute(
        """SELECT s.rank_position, r.recipe_id, r.recipe_name, r.category,
                  r.cooking_method,
                  COALESCE(
                      NULLIF(TRIM(r.image_url), ''),
                      (SELECT NULLIF(TRIM(other.image_url), '')
                       FROM recipes AS other
                       WHERE other.recipe_name = r.recipe_name
                         AND NULLIF(TRIM(other.image_url), '') IS NOT NULL
                       ORDER BY other.recipe_id ASC
                       LIMIT 1)
                  ) AS image_url,
                  s.favorite_count, s.snapshot_date
           FROM favorite_rank_snapshot AS s
           JOIN recipes AS r ON r.recipe_id = s.recipe_id
           ORDER BY s.rank_position ASC"""
    )
    rows = cursor.fetchall()
    rankings = [
        {
            "rank_position": int(row[0]),
            "recipe_id": str(row[1]),
            "recipe_name": row[2],
            "category": row[3],
            "cooking_method": row[4],
            "image_url": row[5],
            "favorite_count": int(row[6]),
        }
        for row in rows
    ]
    snapshot_date = rows[0][7].isoformat() if rows and rows[0][7] else None
    return rankings, snapshot_date


def _sample_recipes(cursor) -> list[dict]:
    placeholders = ", ".join(["%s"] * len(SAMPLE_RECIPE_IDS))
    cursor.execute(
        f"""SELECT recipe_id, recipe_name, category, image_url
            FROM recipes WHERE recipe_id IN ({placeholders})""",
        SAMPLE_RECIPE_IDS,
    )
    rows = {
        str(row[0]): {
            "recipe_id": str(row[0]),
            "recipe_name": row[1],
            "category": row[2],
            "image_url": row[3],
        }
        for row in cursor.fetchall()
    }
    samples = [rows[recipe_id] for recipe_id in SAMPLE_RECIPE_IDS if recipe_id in rows]
    if len(samples) < 5:
        cursor.execute(
            """SELECT recipe_id, recipe_name, category, image_url
               FROM recipes
               WHERE image_url IS NOT NULL AND image_url <> ''
               ORDER BY recipe_id
               LIMIT 20"""
        )
        seen = {recipe["recipe_id"] for recipe in samples}
        for row in cursor.fetchall():
            recipe_id = str(row[0])
            if recipe_id in seen:
                continue
            samples.append({
                "recipe_id": recipe_id,
                "recipe_name": row[1],
                "category": row[2],
                "image_url": row[3],
            })
            if len(samples) == 5:
                break
    return samples[:5]


def load_user_state(browser_id: object, initial_ingredients: object = None) -> dict:
    """Load this browser's pantry/favorites and the shared top five."""
    browser_id = _browser_id(browser_id)
    initial = _clean_ingredients(initial_ingredients or [])
    conn = get_connection()
    cursor = conn.cursor()
    try:
        _ensure_browser(cursor, browser_id, initial)
        conn.commit()
        cursor.execute(
            "SELECT pantry_items FROM anonymous_users WHERE browser_id = %s",
            (browser_id,),
        )
        row = cursor.fetchone()
        pantry = row[0] if row else []
        if isinstance(pantry, str):
            pantry = json.loads(pantry)
        top_favorites, top_favorites_date = _top_favorites(cursor)
        return {
            "ingredients": _clean_ingredients(pantry),
            "favorite_ids": _favorite_ids(cursor, browser_id),
            "favorite_recipes": _user_favorite_recipes(cursor, browser_id),
            "top_favorites": top_favorites,
            "top_favorites_date": top_favorites_date,
            "sample_recipes": _sample_recipes(cursor),
        }
    finally:
        cursor.close()
        conn.close()


def save_user_ingredients(browser_id: object, ingredients: object) -> list[str]:
    browser_id = _browser_id(browser_id)
    ingredients = _clean_ingredients(ingredients)
    conn = get_connection()
    cursor = conn.cursor()
    try:
        _ensure_browser(cursor, browser_id)
        cursor.execute(
            "UPDATE anonymous_users SET pantry_items = %s WHERE browser_id = %s",
            (json.dumps(ingredients, ensure_ascii=False), browser_id),
        )
        conn.commit()
        return ingredients
    finally:
        cursor.close()
        conn.close()


def toggle_favorite(browser_id: object, recipe_id: object) -> dict:
    browser_id = _browser_id(browser_id)
    recipe_id = str(recipe_id or "").strip()
    if not recipe_id or len(recipe_id) > 30:
        raise ValueError("레시피 ID가 올바르지 않습니다.")

    conn = get_connection()
    cursor = conn.cursor()
    try:
        _ensure_browser(cursor, browser_id)
        cursor.execute("SELECT 1 FROM recipes WHERE recipe_id = %s", (recipe_id,))
        if cursor.fetchone() is None:
            raise ValueError("레시피를 찾을 수 없습니다.")

        cursor.execute(
            "SELECT 1 FROM recipe_favorites WHERE browser_id = %s AND recipe_id = %s",
            (browser_id, recipe_id),
        )
        is_favorite = cursor.fetchone() is not None
        if is_favorite:
            cursor.execute(
                "DELETE FROM recipe_favorites WHERE browser_id = %s AND recipe_id = %s",
                (browser_id, recipe_id),
            )
        else:
            cursor.execute(
                "INSERT INTO recipe_favorites (browser_id, recipe_id) VALUES (%s, %s)",
                (browser_id, recipe_id),
            )
        conn.commit()
        return {
            "is_favorite": not is_favorite,
            "favorite_ids": _favorite_ids(cursor, browser_id),
            "favorite_recipes": _user_favorite_recipes(cursor, browser_id),
            "top_favorites": _top_favorites(cursor)[0],
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()
