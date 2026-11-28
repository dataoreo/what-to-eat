"""Standalone HTML preview in Streamlit."""
import base64
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"
ASSETS = FRONTEND / "assets"
CSS_PATH = FRONTEND / "styles" / "style.css"
PREVIEW_CSS_PATH = FRONTEND / "styles" / "preview.css"
HTML_PATH = FRONTEND / "index.html"


def _as_data_uri(path: Path, mime: str) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def load_html() -> str:
    """Inline styles and local assets so the iframe does not need relative URLs."""
    required = [
        HTML_PATH,
        CSS_PATH,
        PREVIEW_CSS_PATH,
        ASSETS / "mascot.png",
        ASSETS / "Freesentation-4Regular.ttf",
        ASSETS / "Freesentation-7Bold.ttf",
    ]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing frontend files: " + ", ".join(missing))

    html = HTML_PATH.read_text(encoding="utf-8")
    css = CSS_PATH.read_text(encoding="utf-8")
    css += "\n" + PREVIEW_CSS_PATH.read_text(encoding="utf-8")
    for stem, weight in (("Freesentation-4Regular", 400), ("Freesentation-7Bold", 700)):
        font_uri = _as_data_uri(ASSETS / f"{stem}.ttf", "font/ttf")
        css += (
            f"\n@font-face{{font-family:'Freesentation';src:url('{font_uri}') "
            f"format('truetype');font-weight:{weight};font-display:swap;}}\n"
        )

    link = '<link rel="stylesheet" href="./styles/style.css">'
    if link not in html:
        raise ValueError("CSS link not found in frontend/index.html")
    html = html.replace(link, "<style>" + css + "</style>", 1)
    html = html.replace(
        "./assets/mascot.png",
        _as_data_uri(ASSETS / "mascot.png", "image/png"),
    )
    return html


st.set_page_config(
    page_title="\ubb50\ud574\uba39\uace0\uc0b4\uc9c0?",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Keep the outer Streamlit page fixed; scrolling belongs to the dashboard in the iframe.
st.markdown(
    """<style>
html, body, #root, [data-testid="stAppViewContainer"],
[data-testid="stMain"], [data-testid="stMainBlockContainer"],
[data-testid="stVerticalBlock"] {
  height:100dvh !important;
  max-height:100dvh !important;
  overflow:hidden !important;
  padding:0 !important;
  margin:0 !important;
}
header[data-testid="stHeader"] {display:none !important;}
[data-testid="stMainBlockContainer"] {max-width:none !important;}
[data-testid="stElementContainer"]:has(iframe) {
  height:100dvh !important;
  max-height:100dvh !important;
  overflow:hidden !important;
}
[data-testid="stIFrame"] {
  display:block !important;
  height:100dvh !important;
  min-height:100dvh !important;
  max-height:100dvh !important;
  overflow:hidden !important;
}
[data-testid="stIFrame"] iframe,
[data-testid="stElementContainer"] iframe {
  display:block;
  width:100% !important;
  height:100dvh !important;
  min-height:100dvh !important;
  max-height:100dvh !important;
}
</style>""",
    unsafe_allow_html=True,
)

try:
    html = load_html()
except Exception as exc:
    st.error(f"Frontend preview could not load: {exc}")
    st.stop()

st.iframe(
    html,
    width="stretch",
    height=1,
    alt="\ubb50\ud574\uba39\uace0\uc0b4\uc9c0? HTML \ubbf8\ub9ac\ubcf4\uae30",
)
