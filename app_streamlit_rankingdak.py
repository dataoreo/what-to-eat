"""원본 HTML 디자인을 그대로 사용하는 Streamlit 커스텀 컴포넌트.

실행: python -m streamlit run app_component.py
기존 services/, etl/, .env, DB는 그대로 둡니다.
"""
import json
from pathlib import Path

import streamlit as st
from streamlit.components.v1 import declare_component

from services.recommend import recommend_recipes
from services.recipe_search import get_recipe_detail, search_recipes

def _json_safe(value):
    """MySQL 커넥터 반환 객체를 컴포넌트에 전달 가능한 JSON으로 변환합니다."""
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


def _category_match(selected, actual):
    """HTML 분류명과 DB 카테고리 이름의 흔한 표기 차이를 처리합니다."""
    selected = str(selected).replace(' ', '')
    actual = str(actual or '').replace(' ', '')
    if selected == '국·찌개':
        return ('국' in actual) or ('찌개' in actual) or ('탕' in actual)
    if selected == '밥':
        return ('밥' in actual) or ('일품' in actual)
    if selected == '후식':
        return ('후식' in actual) or ('디저트' in actual)
    return selected in actual


ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title='뭐해먹고살지?', layout='wide', initial_sidebar_state='collapsed')

# 필수 파일이 잘못 배치됐을 때 빈 화면 대신 오류를 보여줍니다.
required_files = [
    ROOT / 'frontend' / 'index.html',
    ROOT / 'frontend' / 'styles' / 'style.css',
    ROOT / 'frontend' / 'styles' / 'streamlit_shell.css',
    ROOT / 'frontend' / 'assets' / 'mascot.png',
    ROOT / 'frontend' / 'assets' / 'Freesentation-4Regular.ttf',
    ROOT / 'frontend' / 'assets' / 'Freesentation-7Bold.ttf',
]
missing = [str(p.relative_to(ROOT)) for p in required_files if not p.is_file()]
if missing:
    st.error('프론트엔드 필수 파일을 찾을 수 없습니다: ' + ', '.join(missing))
    st.stop()

# 표시가 안 될 때 URL에 ?debug=1을 붙이면 진단 안내가 나타납니다.
if st.query_params.get('debug') == '1':
    st.info('Streamlit Python 코드가 실행됐습니다. 아래에 웹 화면이 없으면 브라우저 개발자 도구(F12)의 Console/Network를 확인해 주세요.')
    st.caption('컴포넌트 위치: ' + str(ROOT / 'frontend'))


# Streamlit은 화면을 구성하지 않고, 단 하나의 원본 HTML 컴포넌트만 표시합니다.
st.markdown(f'<style>{(ROOT / "frontend" / "styles" / "streamlit_shell.css").read_text(encoding="utf-8")}</style>', unsafe_allow_html=True)
frontend = declare_component('what_to_eat_original_html', path=str(ROOT / 'frontend'))

if 'component_reply' not in st.session_state:
    st.session_state.component_reply = {'nonce': 0, 'kind': 'init'}
if 'component_last_nonce' not in st.session_state:
    st.session_state.component_last_nonce = None

# 기본값은 정적인 데모 목록이 아니라 실제 DB 검색 결과를 사용합니다.
event = frontend(reply=st.session_state.component_reply, key='original_html_component', default=None)

if isinstance(event, dict) and event.get('nonce') is not None:
    nonce = event['nonce']
    if nonce != st.session_state.component_last_nonce:
        st.session_state.component_last_nonce = nonce
        kind = event.get('kind')
        result = {'nonce': nonce, 'kind': kind}
        try:
            if kind == 'recommend':
                items = [str(x).strip() for x in event.get('ingredients', []) if str(x).strip()][:30]
                if items:
                    recipes = recommend_recipes(items, limit=100)
                else:
                    recipes = []
                category = str(event.get('category', '전체'))
                # 원본 서비스에는 category 인자가 없으므로 상위 추천 결과의 실제 분류를 조회합니다.
                if category != '전체' and recipes:
                    from services.recommend import get_connection
                    ids = [x['recipe_id'] for x in recipes]
                    conn = get_connection()
                    cursor = conn.cursor(dictionary=True)
                    try:
                        marks = ','.join(['%s'] * len(ids))
                        cursor.execute(f'SELECT recipe_id, category FROM recipes WHERE recipe_id IN ({marks})', ids)
                        actual = {str(row['recipe_id']): row.get('category', '') for row in cursor.fetchall()}
                    finally:
                        cursor.close()
                        conn.close()
                    recipes = [x for x in recipes if _category_match(category, actual.get(str(x['recipe_id']), ''))]
                result['recipes'] = _json_safe(recipes[:20])
            elif kind == 'search':
                keyword = str(event.get('query', '')).strip()[:120]
                result['recipes'] = _json_safe(search_recipes(keyword, limit=30)) if keyword else []
            elif kind == 'detail':
                result['detail'] = _json_safe(get_recipe_detail(event.get('recipe_id')))
            else:
                result['error'] = '지원하지 않는 동작입니다.'
        except Exception as exc:
            result['error'] = f'{type(exc).__name__}: {exc}'
        st.session_state.component_reply = result
        st.rerun()

