# 🍲 뭐해먹고살지?

<p align="center">
  <strong>냉장고에 있는 재료로 오늘의 메뉴를 찾아주는 레시피 추천 웹 서비스</strong>
</p>

<p align="center">
  보유 재료 기반 추천 · 레시피 검색 · 즐겨찾기 · 사진 재료 후보 인식
</p>

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Web%20App-FF4B4B?logo=streamlit&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8.4-4479A1?logo=mysql&logoColor=white)
![Azure](https://img.shields.io/badge/Azure-App%20Service-0078D4?logo=microsoftazure&logoColor=white)
![Gemini](https://img.shields.io/badge/AI-Gemini-8E75B2)

집에 있는 재료로 무엇을 만들지 고민하는 시간을 줄이고, 레시피 검색부터 조리 정보 확인까지 한 화면에서 이어지도록 돕습니다. 식품안전나라 레시피 API에서 수집한 1,156개 레시피를 정제해 MySQL에 저장하고, Azure에 웹 앱과 주기 작업을 배포했습니다.

## 📑 목차

- [주요 기능](#-주요-기능)
- [서비스 흐름](#-서비스-흐름)
- [시스템 아키텍처](#-시스템-아키텍처)
- [프로젝트 구조](#-프로젝트-구조)
- [시작하기](#-시작하기)
  - [요구사항](#요구사항)
  - [설치와 실행](#설치와-실행)
  - [환경 변수](#환경-변수)
  - [데이터베이스 준비](#데이터베이스-준비)
- [Azure 배포](#-azure-배포)
- [기술 스택](#-기술-스택)
- [문서](#-문서)

---

## ✨ 주요 기능

### 🥕 보유 재료 기반 레시피 추천

- 보유한 주재료와 조미료를 등록해 만들 수 있는 레시피를 추천합니다.
- 정확히 일치하는 주재료는 1점, 관련 재료는 0.5점을 반영합니다.
- 조미료는 정확 일치 0.25점, 관련 일치 0.125점으로 낮은 가중치를 적용합니다.
- 물은 기본으로 있다고 가정해 점수와 부족 재료 계산에서 제외합니다.
- 정확 일치를 먼저 배정하고 유사 재료는 일대일로 매칭해 한 재료가 여러 필요 재료에 중복 반영되지 않도록 합니다.
- 보유·관련·부족 재료와 일치도를 확인하고, 카테고리나 부족 재료 수로 결과를 좁힐 수 있습니다.

### 🔎 레시피 검색 및 상세 정보

- 레시피 이름으로 검색하거나, 검색어 없이 전체 레시피를 페이지 단위로 탐색할 수 있습니다.
- 상세 화면에서 사진, 필요한 재료와 분량, 조리 순서를 확인합니다.
- 식품안전나라 원본에 값이 있는 경우 중량 기준, 열량, 탄수화물, 단백질, 지방, 나트륨 정보를 보여줍니다.

### ❤️ 로그인 없는 재료·즐겨찾기 저장

- 브라우저별 익명 식별자를 이용해 보유 재료와 즐겨찾기를 MySQL에 저장합니다.
- 계정 가입 없이 같은 브라우저에서 저장한 정보를 이어서 사용할 수 있습니다.
- 브라우저 저장 데이터가 지워지거나 다른 브라우저·기기에서 접속하면 기존 데이터와 연결되지 않습니다.
- 개인 즐겨찾기와 전체 즐겨찾기 TOP 5를 별도로 확인할 수 있습니다.

### ⏰ Azure Functions 인기 레시피 집계

- Timer Trigger가 매일 오전 6시(한국 시간)에 즐겨찾기 데이터를 집계합니다.
- 계산한 TOP 5를 DB 스냅샷 테이블에 저장해 웹 앱 요청 시 순위를 매번 다시 집계하지 않도록 구성했습니다.

### 📷 사진에서 식재료 후보 입력

- JPEG, PNG, WebP 장보기 사진을 Gemini API로 전달해 식재료 후보를 추출합니다.
- 사용자가 후보를 확인하고 수정한 뒤 보유 재료에 추가합니다.
- 사진은 요청 처리에 사용하며 앱 DB에 보관하지 않습니다.

### 🖼️ 레시피 이미지 최적화

- 고해상도 사진에서 발생한 브라우저 디코딩 지연을 측정했습니다.
- 큰 이미지를 레시피 ID와 연결한 WebP 썸네일로 제공해 이미지 처리 부담을 줄였습니다.

---

## 🔄 서비스 흐름

1. 식품안전나라 API에서 레시피 원본을 수집합니다.
2. ETL이 원본에서 재료명과 분량을 추출하고 재료명을 표준화합니다. 자동 처리 결과는 검토 후보로 확인한 뒤 필요에 따라 수동 보정합니다.
3. 정제한 레시피·재료·매핑 데이터를 MySQL에 적재합니다.
4. 사용자는 브라우저에서 재료를 입력하거나 사진으로 재료 후보를 가져오고, 추천 또는 검색 결과를 확인합니다.
5. Azure Functions가 매일 즐겨찾기 순위를 집계해 TOP 5 스냅샷을 갱신합니다.

## 🏗️ 시스템 아키텍처

```mermaid
flowchart LR
    Browser[사용자 브라우저<br/>재료 입력 · 검색 · 즐겨찾기] <--> Web[Azure App Service<br/>Linux · Python 3.11 · Streamlit]
    GitHub[GitHub 저장소] --> Actions[GitHub Actions<br/>main push 배포] --> Web
    Web <--> DB[(Azure Database for MySQL<br/>Flexible Server · MySQL 8.4)]
    Web <--> Gemini[Google Gemini API<br/>사진 속 재료 후보]
    Function[Azure Functions Timer<br/>매일 06:00 KST] --> DB
    Source[식품안전나라 레시피 API] --> ETL[ETL 스크립트<br/>수집 · 추출 · 표준화 · 적재] --> DB
```

편집 가능한 다이어그램: [`docs/what-to-eat-architecture.drawio`](docs/what-to-eat-architecture.drawio)

---

## 📂 프로젝트 구조

```text
app.py                         Streamlit 진입점과 브라우저 이벤트 처리
frontend/app_source.html      화면 UI와 브라우저 상호작용
frontend/assets/              마스코트와 화면 자산
services/                     DB 연결, 추천, 검색, 익명 사용자, Vision API
etl/                          레시피 수집·정제·표준화·적재·이미지 최적화
data/processed/               정제 데이터와 레시피 WebP 썸네일
sql/migrations/               MySQL 스키마 및 기능 마이그레이션
jobs/favorite_ranker/          일일 즐겨찾기 집계 Azure Function
docs/                          배포·아키텍처·트러블슈팅·결과보고서
requirements.txt              공통 Python 의존성 목록
startup.sh                    Azure App Service 시작 스크립트
```

## 🚀 시작하기

### 요구사항

- Python 3.11
- MySQL 데이터베이스와 프로젝트 스키마·레시피 데이터
- 사진 재료 인식 사용 시 Gemini API 키
- Azure Functions를 로컬 실행할 경우 Azure Functions Core Tools

Python 패키지는 저장소 루트의 `requirements.txt`에서 관리합니다. 별도 Dockerfile은 사용하지 않습니다.

### 설치와 실행

프로젝트 루트에서 Windows PowerShell로 실행합니다.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

`.env`에 로컬 DB와 사용할 API 설정을 입력하고 앱을 실행합니다.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

터미널에 표시되는 Streamlit 로컬 주소를 브라우저에서 엽니다. PowerShell 실행 정책으로 가상환경 활성화가 막혀도 위처럼 가상환경 Python 경로를 직접 실행할 수 있습니다.

### 환경 변수

`.env.example`을 복사해 로컬 `.env`를 만들고 아래 변수를 설정합니다. 실제 값이 들어간 `.env`와 API 키·비밀번호는 Git에 올리지 않습니다.

| 변수 | 설명 |
| --- | --- |
| `DB_HOST` | MySQL 호스트. Azure에서는 Azure MySQL 서버 주소 |
| `DB_PORT` | MySQL 포트 (기본 `3306`) |
| `DB_USER` | 데이터베이스 사용자 |
| `DB_PASSWORD` | 데이터베이스 비밀번호 |
| `DB_NAME` | 데이터베이스 이름 (`what_to_eat`) |
| `GEMINI_API_KEY` | 사진 재료 후보 인식 API 키 |
| `GEMINI_VISION_MODEL` | 사진 재료 인식에 사용할 Gemini 모델 |
| `RECIPE_API_KEY` | 식품안전나라 API 키 |

로컬 실행은 프로젝트 루트의 `.env`를 읽습니다. Azure App Service와 Function App은 각 리소스의 환경 변수 설정을 사용합니다. Azure MySQL 연결에는 TLS 인증서와 서버 이름 검증이 적용됩니다.

### 데이터베이스 준비

1. MySQL 서버에 `what_to_eat` 데이터베이스를 준비합니다.
2. 신규 DB에는 `sql/migrations/000_core_schema.sql`부터 필요한 마이그레이션을 순서대로 적용합니다. 이후 마이그레이션은 `001_anonymous_preferences.sql`, `002_daily_favorite_rank_snapshot.sql`, `003_recipe_nutrition.sql`입니다.
3. 레시피 데이터가 없는 경우에만 ETL 수집·정제·적재 단계를 진행합니다.

> `etl/load.py`는 레시피와 재료 테이블을 전체 교체하는 적재 작업입니다. 운영 DB에서 실행하기 전에 백업과 스크립트 동작을 확인하세요. 이미 준비된 DB라면 다시 실행하지 않아도 됩니다.

## ☁️ Azure 배포

- **웹 앱:** Azure App Service Linux, Python 3.11, `startup.sh`
- **자동 배포:** GitHub Actions에서 `main` 브랜치 push 또는 수동 실행
- **데이터베이스:** Azure Database for MySQL Flexible Server
- **인기 순위:** 별도 Azure Function App의 Timer Trigger, 매일 06:00 KST

App Service와 Function App 환경 변수에 DB 접속 설정과 필요한 API 키를 등록합니다. DB 스키마 변경은 `sql/migrations/` 파일을 실제 대상 DB에 별도로 적용해야 합니다. 앱 배포만으로 DB 구조가 자동 변경되지는 않습니다.

Function App 배포 절차와 DB 권한은 [`jobs/favorite_ranker/README.md`](jobs/favorite_ranker/README.md)를 참고하세요. 웹 앱 배포 메모는 [`docs/azure-deployment.md`](docs/azure-deployment.md)에 있습니다.

## 🧰 기술 스택

| 영역 | 기술 |
| --- | --- |
| 웹 앱 | Python 3.11, Streamlit, HTML, CSS, JavaScript |
| 데이터베이스 | Azure Database for MySQL Flexible Server, MySQL 8.4 |
| ETL | Python, 식품안전나라 레시피 API, Gemini API |
| 사진 처리 | Google Gemini API, Pillow, WebP |
| 서버리스 작업 | Azure Functions Python v2, Timer Trigger |
| 배포 | Azure App Service Linux, GitHub Actions |

## 📚 문서

- [결과보고서 PDF](docs/project-final-report-ko.pdf)
- [결과보고서 Word · 제안서 양식](docs/project-final-report-ko-proposal-format.docx)
- [결과보고서 Markdown](docs/project-final-report-ko.md)
- [최종 시스템 아키텍처](docs/what-to-eat-architecture.drawio)
- [포트폴리오 트러블슈팅 기록](docs/portfolio-troubleshooting-ko.md)
- [성능 측정 및 문제 분석](docs/performance-troubleshooting.md)

