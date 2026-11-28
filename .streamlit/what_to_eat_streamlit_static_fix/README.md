# 뭐해먹고살지? — 빈 화면 회피용 Streamlit 정적 HTML 실행

## 기존 앱을 건드리지 않고 테스트
프로젝트 루트에 `app_static_preview.py`, `.streamlit/`, `static/` 폴더를 복사합니다. 기존 `app.py`, `services/`, `.env` 등은 수정하지 않습니다.

```powershell
python -m streamlit run app_static_preview.py
```

브라우저에서 아래 두 주소를 순서대로 확인하세요.
1. Streamlit 안에서 표시: `http://localhost:8501`
2. 원본 HTML을 Streamlit 서버에서 직접 표시: `http://localhost:8501/app/static/index.html`

**중요:** `.streamlit/config.toml`의 `enableStaticServing = true`가 있어야 두 번째 주소가 열립니다. 이미 `.streamlit/config.toml`이 있다면 파일을 통째로 덮어쓰지 말고 `[server]` 아래에 `enableStaticServing = true`만 추가합니다. 기존에 실행 중인 Streamlit을 종료한 뒤 재실행해야 합니다.

## 파일 구조
```text
what-to-eat/
├── app.py                       # 기존 프로그램 유지
├── app_static_preview.py        # 이번 테스트용 앱
├── .streamlit/
│   └── config.toml
└── static/
    ├── index.html               # 원본 HTML/JS, 참조 경로만 분리
    ├── styles/style.css         # 원본 CSS
    └── assets/
        ├── mascot.png
        ├── mascot_hero.png      # 원본 배너 그림이 다를 경우에만
        ├── Freesentation-4Regular.ttf
        └── Freesentation-7Bold.ttf
```

## 참고
- Streamlit `components.html()`에 약 4MB의 데이터를 직접 전달하지 않고, Streamlit의 static URL을 iframe에서 엽니다.
- 디자인은 사용자 확정 원본을 그대로 보존하였으며 HTML 파일의 이미지/폰트 경로만 분리했습니다.
- `static/index.html`에 들어 있는 JS 버튼은 데모 데이터로 동작합니다. **실제 MySQL/Python 추천 로직은 연결되어 있지 않습니다.**
- Streamlit static serving이 지원되는 버전이 필요합니다. `python -m streamlit --version`으로 확인하세요.
- 직접 URL에서도 빈 화면이라면 F12 콘솔의 오류 내용을 확인해야 합니다.
