"""냉장고에 보유한 식재료로 레시피를 추천한다.

프로젝트 루트에서 실행:
    python -m services.recommend

사용 예시:
    from services.recommend import recommend_recipes
    recipes = recommend_recipes(['계란', '연두부', '칵테일새우'])
"""

from services.db import get_connection
from pathlib import Path
import re


# 프로젝트 폴더를 기준으로 .env와 표준화 코드를 찾는다.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / '.env'
from etl.normalize_ingredients import normalize


# 부분 일치 검색에서만 제외할 가공품 목록
SEARCH_EXCLUSIONS = {
    '고구마': {'고구마칩'},
    '두부': {'두부면', '두부과자'},
    '마늘': {'마늘기름', '마늘가루'},
    '고추': {'고추장', '고추기름', '고춧가루'},
}

BASIC_PANTRY_INGREDIENTS = ('물',)
DEFAULT_SEASONING_NAMES = (
    '소금', '후추', '설탕', '식용유', '참기름', '간장', '국간장', '진간장',
    '식초', '고춧가루', '고추장', '된장', '맛술', '마늘',
)
SEASONING_SECTION_PATTERN = r'양념|소스|조림장|드레싱|밑간|육수|국물|시즈닝|마리네이드'
SEASONING_WEIGHT = 0.25
RELATED_SEASONING_WEIGHT = 0.125


def normalize_user_ingredients(names):
    """사용자 입력을 DB와 동일한 표준 식재료명으로 변환한다."""
    result = []
    seen = set()

    for name in names:
        if not isinstance(name, str) or not name.strip():
            continue

        # 기존 ETL에서 사용한 표준화 규칙을 그대로 재사용한다.
        canonical, _ = normalize(name)
        if canonical and canonical not in seen:
            result.append(canonical)
            seen.add(canonical)

    return result


def get_recipe_categories():
    """MySQL에 저장된 요리 종류를 조회하여 선택지로 반환한다."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            SELECT DISTINCT category
            FROM recipes
            WHERE category IS NOT NULL AND TRIM(category) <> ''
            ORDER BY category
        ''')
        return [row[0] for row in cursor.fetchall()]
    finally:
        cursor.close()
        conn.close()


def recommend_recipes(
    my_ingredients,
    limit=20,
    category=None,
    seasonings=None,
    assume_basic_pantry=True,
    sort_by='match',
):
    '''Rank recipes using full weight for core ingredients and reduced seasoning weight.'''
    basic_names = set(normalize_user_ingredients(BASIC_PANTRY_INGREDIENTS))
    names = normalize_user_ingredients(my_ingredients)
    seasoning_names = normalize_user_ingredients(seasonings or [])
    if assume_basic_pantry:
        names = [name for name in names if name not in basic_names]
        seasoning_names = [name for name in seasoning_names if name not in basic_names]
    all_names = list(dict.fromkeys([*names, *seasoning_names]))
    if not all_names:
        return []
    if not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError('limit은 1~100 사이의 정수여야 합니다.')
    if sort_by not in {'match', 'fewest_missing'}:
        raise ValueError('sort_by must be match or fewest_missing.')

    def exact_condition(values):
        if not values:
            return "0 = 1", []
        return (
            f"i.canonical_name IN ({', '.join(['%s'] * len(values))})",
            list(values),
        )

    def related_condition(values):
        conditions = []
        params = []
        for name in values:
            escaped = name.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
            condition = "i.canonical_name LIKE %s"
            params.append(f"%{escaped}%")
            excluded = sorted(SEARCH_EXCLUSIONS.get(name, set()))
            if excluded:
                condition += f" AND i.canonical_name NOT IN ({', '.join(['%s'] * len(excluded))})"
                params.extend(excluded)
            conditions.append(f"({condition})")
        return (" OR ".join(conditions) or "0 = 1"), params

    main_exact, main_exact_params = exact_condition(names)
    seasoning_exact, seasoning_exact_params = exact_condition(seasoning_names)
    all_exact, all_exact_params = exact_condition(all_names)
    main_related, main_related_params = related_condition(names)
    seasoning_related, seasoning_related_params = related_condition(seasoning_names)
    all_related, all_related_params = related_condition(all_names)
    known_seasonings = normalize_user_ingredients(
        [*DEFAULT_SEASONING_NAMES, *seasoning_names]
    )
    seasoning_condition = (
        "(LOWER(COALESCE(req.section, '')) REGEXP %s OR "
        f"i.canonical_name IN ({', '.join(['%s'] * len(known_seasonings))}))"
    )
    basic_condition = (
        f"i.canonical_name IN ({', '.join(['%s'] * len(basic_names))})"
        if assume_basic_pantry else "0 = 1"
    )
    selected_category = None if category in (None, '', '전체') else category
    category_condition = 'WHERE r.category = %s' if selected_category else ''
    order_clause = (
        'total_count - exact_count - related_count ASC, '
        'main_exact_count DESC, main_related_count DESC, '
        'matched_weight / total_weight DESC, exact_count DESC, related_count DESC, '
        'total_weight ASC, recipe_id ASC'
        if sort_by == 'fewest_missing' else
        'main_exact_count DESC, main_related_count DESC, '
        'matched_weight / total_weight DESC, exact_count DESC, related_count DESC, '
        'total_weight ASC, recipe_id ASC'
    )

    score_sql = f'''
        WITH ingredient_flags AS (
            SELECT
                r.recipe_id,
                r.recipe_name,
                r.category,
                r.image_url,
                i.canonical_name,
                req.original_name,
                req.amount,
                req.section,
                CASE WHEN {basic_condition} THEN 1 ELSE 0 END AS is_assumed_basic,
                CASE WHEN {seasoning_condition} THEN 1 ELSE 0 END AS is_seasoning,
                CASE WHEN {main_exact} THEN 1 ELSE 0 END AS main_exact,
                CASE WHEN {seasoning_exact} THEN 1 ELSE 0 END AS seasoning_exact,
                CASE WHEN {main_related} THEN 1 ELSE 0 END AS main_related,
                CASE WHEN {seasoning_related} THEN 1 ELSE 0 END AS seasoning_related,
                CASE WHEN {all_exact} THEN 1 ELSE 0 END AS any_exact,
                CASE WHEN {all_related} THEN 1 ELSE 0 END AS any_related
            FROM (
                SELECT recipe_id, ingredient_id, MIN(section) AS section,
                       MIN(original_name) AS original_name, MIN(amount) AS amount
                FROM recipe_ingredients
                GROUP BY recipe_id, ingredient_id
            ) AS req
            JOIN recipes AS r ON r.recipe_id = req.recipe_id
            JOIN ingredients AS i ON i.ingredient_id = req.ingredient_id
            {category_condition}
        ), recipe_scores AS (
            SELECT
                recipe_id,
                recipe_name,
                category,
                image_url,
                SUM(CASE WHEN is_assumed_basic = 1 THEN 0 ELSE 1 END) AS total_count,
                SUM(CASE WHEN is_assumed_basic = 1 THEN 0 ELSE any_exact END) AS exact_count,
                SUM(CASE WHEN is_assumed_basic = 1 OR any_exact = 1 THEN 0 ELSE any_related END) AS related_count,
                SUM(CASE WHEN is_assumed_basic = 1 OR is_seasoning = 1 THEN 0 ELSE main_exact END) AS main_exact_count,
                SUM(CASE WHEN is_assumed_basic = 1 OR is_seasoning = 1 OR main_exact = 1 THEN 0 ELSE main_related END) AS main_related_count,
                SUM(CASE WHEN is_assumed_basic = 1 THEN 0 WHEN is_seasoning = 1 THEN {SEASONING_WEIGHT} ELSE 1 END) AS total_weight,
                SUM(CASE
                    WHEN is_assumed_basic = 1 THEN 0
                    WHEN is_seasoning = 1 THEN
                        CASE WHEN any_exact = 1 THEN {SEASONING_WEIGHT}
                             WHEN any_related = 1 THEN {RELATED_SEASONING_WEIGHT}
                             ELSE 0 END
                    WHEN main_exact = 1 THEN 1
                    WHEN main_related = 1 THEN 0.5
                    ELSE 0
                END) AS matched_weight
            FROM ingredient_flags
            GROUP BY recipe_id, recipe_name, category, image_url
        )
        SELECT recipe_id, recipe_name, category, image_url, total_count, exact_count,
               related_count, main_exact_count, main_related_count, total_weight, matched_weight
        FROM recipe_scores
        WHERE matched_weight > 0 AND total_weight > 0
        ORDER BY {order_clause}
    '''

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        score_params = []
        if assume_basic_pantry:
            score_params.extend(basic_names)
        score_params.extend([SEASONING_SECTION_PATTERN, *known_seasonings])
        score_params.extend(main_exact_params)
        score_params.extend(seasoning_exact_params)
        score_params.extend(main_related_params)
        score_params.extend(seasoning_related_params)
        score_params.extend(all_exact_params)
        score_params.extend(all_related_params)
        if selected_category:
            score_params.append(selected_category)
        cursor.execute(score_sql, tuple(score_params))
        scores = cursor.fetchall()
        if not scores:
            return []

        recipe_ids = [row['recipe_id'] for row in scores]
        id_placeholders = ', '.join(['%s'] * len(recipe_ids))
        detail_sql = f'''
            SELECT
                ri.recipe_id,
                i.canonical_name,
                ri.original_name,
                ri.amount,
                ri.section
            FROM recipe_ingredients AS ri
            JOIN ingredients AS i ON i.ingredient_id = ri.ingredient_id
            WHERE ri.recipe_id IN ({id_placeholders})
            ORDER BY ri.id
        '''
        cursor.execute(detail_sql, tuple(recipe_ids))
        detail_rows = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    known_seasonings_set = set(known_seasonings)
    recipe_rows = {}
    requirements_by_recipe = {recipe_id: [] for recipe_id in recipe_ids}
    details_by_recipe = {recipe_id: [] for recipe_id in recipe_ids}
    seen_by_recipe = {recipe_id: set() for recipe_id in recipe_ids}

    for row in scores:
        recipe_id = row['recipe_id']
        recipe_rows[recipe_id] = row

    for ing in detail_rows:
        recipe_id = ing['recipe_id']
        canonical = ing['canonical_name']
        if not canonical or canonical in seen_by_recipe[recipe_id]:
            continue
        seen_by_recipe[recipe_id].add(canonical)

        section = ing['section'] or ''
        is_assumed_basic = assume_basic_pantry and canonical in basic_names
        is_seasoning = (
            bool(re.search(SEASONING_SECTION_PATTERN, section))
            or canonical in known_seasonings_set
        )
        detail = {
            'canonical_name': canonical,
            'original_name': ing['original_name'],
            'amount': ing['amount'],
            'section': ing['section'],
            'status': '\uae30\ubcf8 \uc7ac\ub8cc \uac00\uc815' if is_assumed_basic else '\ubd80\uc871',
        }
        details_by_recipe[recipe_id].append(detail)
        if not is_assumed_basic:
            requirements_by_recipe[recipe_id].append({
                'canonical_name': canonical,
                'is_seasoning': is_seasoning,
                'detail': detail,
                'status': 'missing',
            })

    results = []
    for recipe_id in recipe_ids:
        requirements = requirements_by_recipe[recipe_id]
        available_names = set(all_names)

        # Reserve exact matches first so one pantry item cannot satisfy two recipe requirements.
        for requirement in requirements:
            canonical = requirement['canonical_name']
            if canonical in available_names:
                requirement['status'] = 'exact'
                available_names.remove(canonical)

        related_candidates = {}
        for index, requirement in enumerate(requirements):
            if requirement['status'] != 'missing':
                continue
            canonical = requirement['canonical_name']
            related_candidates[index] = sorted(
                (
                    name for name in available_names
                    if name in canonical
                    and canonical not in SEARCH_EXCLUSIONS.get(name, set())
                ),
                key=lambda name: (-len(name), all_names.index(name)),
            )

        # Match remaining items one-to-one. Main ingredients get priority over seasonings;
        # constrained requirements are assigned first to avoid wasting a pantry item.
        assigned_name_to_requirement = {}

        def assign_related(index, visited_names):
            for name in related_candidates.get(index, []):
                if name in visited_names:
                    continue
                visited_names.add(name)
                previous = assigned_name_to_requirement.get(name)
                if previous is None or assign_related(previous, visited_names):
                    assigned_name_to_requirement[name] = index
                    return True
            return False

        related_order = sorted(
            related_candidates,
            key=lambda index: (
                requirements[index]['is_seasoning'],
                len(related_candidates[index]),
                index,
            ),
        )
        for index in related_order:
            assign_related(index, set())
        for index in assigned_name_to_requirement.values():
            requirements[index]['status'] = 'related'

        exact_count = related_count = main_exact_count = main_related_count = 0
        matched_weight = 0.0
        total_weight = 0.0
        matched_ingredients = []
        related_ingredients = []
        missing_ingredients = []

        for requirement in requirements:
            canonical = requirement['canonical_name']
            is_seasoning = requirement['is_seasoning']
            detail = requirement['detail']
            status = requirement['status']
            detail['status'] = {
                'exact': '\ubcf4\uc720',
                'related': '\ubd80\ubd84 \uc77c\uce58',
                'missing': '\ubd80\uc871',
            }[status]
            total_weight += SEASONING_WEIGHT if is_seasoning else 1.0

            if status == 'exact':
                exact_count += 1
                matched_ingredients.append(canonical)
                weight = SEASONING_WEIGHT if is_seasoning else 1.0
                matched_weight += weight
                if not is_seasoning:
                    main_exact_count += 1
            elif status == 'related':
                related_count += 1
                related_ingredients.append(canonical)
                weight = RELATED_SEASONING_WEIGHT if is_seasoning else 0.5
                matched_weight += weight
                if not is_seasoning:
                    main_related_count += 1
            else:
                missing_ingredients.append(canonical)

        total_count = len(requirements)
        matched_count = exact_count + related_count
        if matched_weight <= 0 or total_weight <= 0:
            continue

        result = {
            'recipe_id': recipe_id,
            'recipe_name': recipe_rows[recipe_id]['recipe_name'],
            'category': recipe_rows[recipe_id]['category'],
            'image_url': recipe_rows[recipe_id]['image_url'],
            'total_count': total_count,
            'matched_count': matched_count,
            'exact_count': exact_count,
            'related_count': related_count,
            'missing_count': total_count - matched_count,
            'match_rate': round(matched_weight / total_weight * 100, 1),
            'matched_ingredients': matched_ingredients,
            'related_ingredients': related_ingredients,
            'missing_ingredients': missing_ingredients,
            'ingredient_details': details_by_recipe[recipe_id],
            '_main_exact_count': main_exact_count,
            '_main_related_count': main_related_count,
            '_total_weight': total_weight,
        }
        results.append(result)

    if sort_by == 'fewest_missing':
        results.sort(key=lambda recipe: (
            recipe['missing_count'],
            -recipe['_main_exact_count'],
            -recipe['_main_related_count'],
            -recipe['match_rate'],
            -recipe['exact_count'],
            -recipe['related_count'],
            recipe['_total_weight'],
            recipe['recipe_id'],
        ))
    else:
        results.sort(key=lambda recipe: (
            -recipe['_main_exact_count'],
            -recipe['_main_related_count'],
            -recipe['match_rate'],
            -recipe['exact_count'],
            -recipe['related_count'],
            recipe['_total_weight'],
            recipe['recipe_id'],
        ))

    for recipe in results:
        recipe.pop('_main_exact_count')
        recipe.pop('_main_related_count')
        recipe.pop('_total_weight')
    return results[:limit]


if __name__ == '__main__':
    # 콘솔에서 쉼표로 재료명을 입력받아 간단히 테스트한다.
    user_input = input('보유한 식재료를 쉼표로 구분해 입력하세요 (예: 계란, 연두부, 칵테일새우): ')
    names = [name.strip() for name in user_input.split(',')]

    results = recommend_recipes(names, limit=10)
    if not results:
        print('입력한 재료와 일치하는 레시피가 없습니다.')

    for index, recipe in enumerate(results, start=1):
        print(f"\n{index}. {recipe['recipe_name']} (일치율 {recipe['match_rate']}%)")
        print(f"   보유 {recipe['exact_count']}/{recipe['total_count']}개: {', '.join(recipe['matched_ingredients'])}")
        print(f"   부분 일치 {recipe['related_count']}개: {', '.join(recipe['related_ingredients'])}")
        print(f"   부족 {recipe['missing_count']}개: {', '.join(recipe['missing_ingredients'])}")
