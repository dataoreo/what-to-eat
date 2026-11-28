"""Run the supplied standalone HTML prototype in Streamlit."""
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components


HTML_NAME = "what_to_eat_catchphrase_bold7 (1).html"
HTML_PATH = Path.home() / "Downloads" / HTML_NAME

st.set_page_config(
    page_title="\ubb50\ud574\uba39\uace0\uc0b4\uc9c0?",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# The prototype owns its layout and scrolling inside the iframe.
st.markdown(
    """<style>
html, body, #root, [data-testid="stAppViewContainer"],
[data-testid="stMain"], [data-testid="stMainBlockContainer"],
[data-testid="stVerticalBlock"] {
  width:100% !important;
  height:100dvh !important;
  max-height:100dvh !important;
  overflow:hidden !important;
  padding:0 !important;
  margin:0 !important;
}
header[data-testid="stHeader"], [data-testid="stToolbar"],
[data-testid="stDecoration"], footer {display:none !important;}
[data-testid="stMainBlockContainer"] {max-width:none !important;}
[data-testid="stElementContainer"]:has(iframe),
[data-testid="stIFrame"] {
  width:100% !important;
  height:100dvh !important;
  min-height:100dvh !important;
  max-height:100dvh !important;
  overflow:hidden !important;
}
iframe, [data-testid="stIFrame"] iframe {
  display:block !important;
  width:100% !important;
  height:100dvh !important;
  min-height:100dvh !important;
  max-height:100dvh !important;
  border:0 !important;
}
</style>""",
    unsafe_allow_html=True,
)

if not HTML_PATH.is_file():
    st.error(f"HTML file not found: {HTML_PATH}")
    st.stop()

try:
    source_html = HTML_PATH.read_text(encoding="utf-8-sig")
except (OSError, UnicodeError) as exc:
    st.error(f"Could not read the HTML file: {exc}")
    st.stop()

# Keep the supplied HTML intact and apply a small, preview-only banner adjustment.
banner_style = """<style>
.hero img {
  width:min(170px,40vw) !important;
  right:-12px !important;
  bottom:-28px !important;
}
@media (max-width:730px) {
  .hero img {
    width:min(160px,42vw) !important;
    right:-12px !important;
    bottom:-28px !important;
  }
}
</style>"""
if "</head>" not in source_html:
    st.error("The HTML file has no closing head tag for the preview style.")
    st.stop()
source_html = source_html.replace("</head>", banner_style + "</head>", 1)

components.html(source_html, height=900, scrolling=False)
