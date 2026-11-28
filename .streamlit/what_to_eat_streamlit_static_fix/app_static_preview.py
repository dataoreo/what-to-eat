"""원본 HTML을 Streamlit 정적 파일 서버로 제공하는 안정적인 미리보기 앱.

실행: python -m streamlit run app_static_preview.py
이 화면은 HTML 데모 데이터입니다. MySQL은 아직 연결하지 않았습니다.
"""
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="뭐해먹고살지?", layout="wide", initial_sidebar_state="collapsed")

# 실제 HTML은 Streamlit의 static 서버에서 제공하므로 대용량 srcdoc을 쓰지 않습니다.
STYLES = """
<style>
  header[data-testid="stHeader"], [data-testid="stToolbar"],
  [data-testid="stDecoration"], footer {display:none !important;}
  [data-testid="stMainBlockContainer"], .block-container {
    width:100% !important; max-width:100% !important;
    padding:0 !important; margin:0 !important;
  }
  [data-testid="stMain"], [data-testid="stAppViewContainer"] {
    padding:0 !important; margin:0 !important;
  }
  [data-testid="stVerticalBlock"], [data-testid="stElementContainer"] {
    gap:0 !important; padding:0 !important; margin:0 !important;
  }
  iframe {display:block !important; width:100% !important; border:0 !important;}
</style>
"""
st.markdown(STYLES, unsafe_allow_html=True)

if not (ROOT / "static" / "index.html").is_file():
    st.error("static/index.html 파일을 찾지 못했습니다.")
    st.stop()

# 브라우저에서 /app/static/index.html 로 직접 접속하여 독립 확인도 가능합니다.
components.iframe("/app/static/index.html", height=1000, scrolling=False)

# 문제 진단용: URL에 ?debug=1 을 붙일 때만 안내를 표시합니다.
if st.query_params.get("debug") == "1":
    st.info("위 iframe이 비어 있으면 http://localhost:8501/app/static/index.html 을 직접 열어보세요.")
