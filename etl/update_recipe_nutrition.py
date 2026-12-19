"""Update nutrition columns in MySQL from the raw recipe source without reloading recipes."""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from etl.load import RAW_PATH, _nutrition_number
from services.db import get_connection


def main():
    with RAW_PATH.open('r', encoding='utf-8') as source:
        raw_recipes = json.load(source)

    rows = [
        (
            (recipe.get('INFO_WGT') or '').strip() or None,
            _nutrition_number(recipe.get('INFO_ENG')),
            _nutrition_number(recipe.get('INFO_CAR')),
            _nutrition_number(recipe.get('INFO_PRO')),
            _nutrition_number(recipe.get('INFO_FAT')),
            _nutrition_number(recipe.get('INFO_NA')),
            str(recipe.get('RCP_SEQ', '')).strip(),
        )
        for recipe in raw_recipes
        if str(recipe.get('RCP_SEQ', '')).strip()
    ]

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT DATABASE(), @@hostname')
        database_name, server_host = cursor.fetchone()
        cursor.execute("SHOW COLUMNS FROM recipes LIKE 'nutrition_basis'")
        if cursor.fetchone() is None:
            raise RuntimeError(
                'Nutrition columns are missing on the database connection used by this script '
                f'(server={server_host}, database={database_name}). Apply '
                'sql/migrations/003_recipe_nutrition.sql to this exact server and database.'
            )
        # Connector starts a transaction for the metadata SELECTs above.
        conn.commit()
        conn.start_transaction()
        cursor.executemany(
            '''UPDATE recipes
               SET nutrition_basis = %s,
                   calories_kcal = %s,
                   carbohydrates_g = %s,
                   protein_g = %s,
                   fat_g = %s,
                   sodium_mg = %s
               WHERE recipe_id = %s''',
            rows,
        )
        conn.commit()
        print(f'Updated nutrition data for {cursor.rowcount:,} recipe rows.')
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


if __name__ == '__main__':
    main()
