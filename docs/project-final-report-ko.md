# What to Eat 프로젝트 결과보고서

> 제출용 초안 · 2026년 12월 19일

## 1. 프로젝트 개요

### 프로젝트명

**What to Eat — 냉장고 재료 기반 레시피 추천 서비스**

### 개발 배경

집에 있는 재료로 어떤 요리를 만들 수 있는지 빠르게 찾기 어렵고, 필요한 재료와 조리 순서를 여러 곳에서 확인해야 하는 불편을 줄이기 위해 개발했다. 사용자가 보유 재료를 입력하면 등록된 레시피를 재료 일치도에 따라 추천하고, 부족한 재료와 요리 방법을 한 화면에서 확인하도록 구성했다.

### 프로젝트 목표

- 식품안전나라 레시피 데이터를 수집·정리해 MySQL 데이터베이스에 저장한다.
- Streamlit 웹 앱에서 재료 추천, 레시피 탐색, 상세 조리법 확인 기능을 제공한다.
- 로그인 없이도 브라우저별 재료 목록과 즐겨찾기를 유지한다.
- Azure App Service에 웹 앱을 배포하고, Azure Functions Timer Trigger로 즐겨찾기 TOP 5를 매일 갱신한다.
- Gemini API를 이용한 장보기 사진 재료 인식 입력 흐름을 구현한다.

## 2. 주요 기능 및 구현 내용

### 재료 기반 레시피 추천

사용자가 재료를 입력하면 ETL에서 사용한 표준화 규칙으로 재료명을 정리한 뒤 MySQL 레시피 데이터와 비교한다. 정확히 일치하는 재료는 1점, 포함 관계로 찾은 관련 재료는 0.5점으로 계산한다. 같은 레시피 안의 중복 재료는 한 번만 점수에 반영하며, 전체 필요 재료 수 대비 점수를 기준으로 상위 레시피를 보여준다. 추천 결과에는 보유·관련·부족 재료와 일치율을 표시하고, 반찬·밥·국·찌개·후식 등 카테고리로 좁혀 볼 수 있다.

### 레시피 검색과 상세 정보

레시피명 검색과 검색어 없는 전체 레시피 탐색을 지원한다. 전체 목록은 한 번에 모두 표시하지 않고 페이지 단위로 나눠 조회한다. 레시피 상세 패널에는 필요한 재료, 수량, 조리 순서와 사진을 표시한다.

### 즐겨찾기와 로그인 없는 사용자 데이터

브라우저에서 UUID 형식의 익명 식별자를 만들고 `localStorage`에 보관한다. 앱은 이 식별자를 이용해 MySQL의 익명 사용자 재료 목록과 즐겨찾기를 저장하므로 계정 로그인 없이 다시 방문해도 같은 브라우저의 데이터가 이어진다. 조미료 선택 상태는 브라우저에 저장한다. 브라우저 저장 데이터를 지우거나 다른 브라우저·기기를 사용하면 기존 익명 데이터와 연결되지 않을 수 있다.

즐겨찾기 화면에는 개인 즐겨찾기와 전체 즐겨찾기 TOP 5를 별도로 보여준다. TOP 5 스냅샷은 매일 오전 6시(한국 시간)에 갱신한다.

### 장보기 사진 재료 인식

사진을 업로드하면 이미지 형식과 크기를 확인하고 방향을 보정한 뒤 최대 1,600px 크기의 JPEG로 변환해 Gemini API로 전달한다. 응답은 구조화된 재료 후보 목록으로 받고, 사용자가 후보를 검토·수정한 다음 보유 재료에 추가하는 흐름이다. 원본 사진은 앱에 저장하지 않는다.

이 기능은 구현된 MVP이며, 보고서 작성 시점에는 실제 사진 인식의 정확도나 오인식률을 정답 라벨이 있는 테스트 데이터로 측정하지 않았다. 따라서 인식 성능 수치는 제시하지 않는다.

### 이미지 로딩 개선

전체 레시피 데이터의 이미지 URL을 확인하고, 긴 변이 1,200px보다 큰 이미지는 로컬 WebP 썸네일로 최적화했다. 생성한 썸네일과 레시피 ID 매핑은 앱에서 사용하므로 프로젝트 자산으로 관리한다.

## 3. 전체 시스템 아키텍처

```mermaid
flowchart LR
    U[사용자 브라우저<br/>재료 입력·사진 업로드·즐겨찾기]
    GH[GitHub 저장소]
    GA[GitHub Actions]
    WEB[Azure App Service<br/>Linux · Python 3.11 · Streamlit]
    APP[앱 서비스 계층<br/>추천 · 검색 · 사용자 데이터 · 이미지 처리]
    DB[(Azure Database for MySQL<br/>레시피 · 재료 · 익명 사용자 · 즐겨찾기 · TOP 5 스냅샷)]
    GEM[Gemini API<br/>사진 속 재료 후보 추출]
    FUNC[Azure Functions<br/>Timer Trigger · 매일 06:00 KST]
    ETL[ETL 파이프라인<br/>수집 · 변환 · 표준화 · 적재]
    API[식품안전나라 Open API]

    GH -->|main push| GA
    GA -->|웹 앱 배포| WEB
    U <-->|화면과 요청/응답| WEB
    WEB --> APP
    APP <-->|TLS 연결| DB
    APP -->|사진 인식 요청| GEM
    GEM -->|재료 후보| APP
    FUNC -->|즐겨찾기 집계 후 스냅샷 갱신| DB
    API -->|레시피 원본| ETL
    ETL -->|정규화 데이터 적재| DB
```

### 구성 요소와 데이터 흐름

1. 사용자는 브라우저에서 재료를 입력하거나 사진을 올리고, 추천·검색·즐겨찾기 기능을 이용한다.
2. Azure App Service가 Streamlit 앱을 실행한다. 앱은 Python 서비스 계층을 통해 MySQL에 접근하며, Azure 데이터베이스 연결에는 인증서 검증을 포함한 TLS 설정을 사용한다.
3. 사진 재료 인식 요청은 Gemini API로 전달된다. 반환된 후보는 자동 확정하지 않고 사용자가 검토한다.
4. 별도 Azure Functions 앱의 Timer Trigger가 매일 오전 6시에 즐겨찾기 수를 집계해 `favorite_rank_snapshot` 테이블을 갱신한다.
5. 오프라인 ETL은 식품안전나라 API에서 레시피 원본을 가져오고, 재료 추출·표준화 후 MySQL에 적재한다. 레시피 재적재는 DB 데이터를 교체할 수 있으므로 마이그레이션 순서와 백업을 확인해야 한다.

## 4. 개발 환경 및 활용 기술

| 구분 | 적용 기술 |
| --- | --- |
| 웹 프레임워크 | Python 3.11, Streamlit |
| 사용자 인터페이스 | HTML, CSS, JavaScript, Streamlit Components |
| 데이터베이스 | Azure Database for MySQL Flexible Server, MySQL 8.4 |
| 데이터 접근 | `mysql-connector-python`, 공통 연결 모듈 `services/db.py` |
| 데이터 수집 | 식품안전나라 Open API, `requests` |
| AI API | Google Gemini API (`google-genai`) |
| 이미지 처리 | Pillow, WebP 썸네일 |
| 서버리스 작업 | Azure Functions Python v2, Timer Trigger |
| 웹 호스팅·배포 | Azure App Service Linux, GitHub Actions |
| 설정·비밀 관리 | 로컬 `.env`, Azure App Settings / Function App Settings |
| 실행 환경 정의 | 최상위 `requirements.txt`, `startup.sh` |

Docker는 현재 배포에 사용하지 않는다. 웹 앱은 Azure App Service의 Python 런타임과 `startup.sh`로 실행한다.

## 5. 클라우드 배포 및 실행 결과

### Azure 배포 구성

| 항목 | 배포 구성 |
| --- | --- |
| 리소스 그룹 | `what-to-eat` |
| 웹 앱 | `what-to-eat-webapp` — Azure App Service, Linux, Python 3.11 |
| 데이터베이스 | `what-to-eat-db` — Azure Database for MySQL Flexible Server, MySQL 8.4 |
| 서버리스 작업 | `what-to-eat-ranker-a00b04` — Azure Functions Flex Consumption |
| 웹 앱 자동 배포 | GitHub Actions, `main` 브랜치 push 시 실행 |
| TOP 5 갱신 | 매일 06:00 KST (`0 0 21 * * *`, UTC 기준) |

DB 접속 정보와 Gemini API 키는 코드에 저장하지 않고 각 Azure 앱의 환경 변수로 설정한다. 로컬 개발은 프로젝트 루트의 `.env`를 사용한다. 실제 배포 URL은 Azure Portal의 웹 앱 개요 페이지에서 복사해 제출본에 추가한다.

### 확인된 실행 결과

- Azure 웹 앱에서 MySQL 데이터베이스 연결 후 서비스 기능을 실행했다. 초기 배포 중 `Unknown database 'what-to-eat'` 오류가 발생했고, 배포 데이터베이스에 스키마와 데이터가 준비되지 않은 문제를 확인해 DB 생성·마이그레이션·데이터 적재를 진행한 뒤 연결을 정상화했다.
- 추천 기능은 로컬에서 정상 실행됐고, 배포 환경에서는 첫 요청이 느린 뒤 재요청이 빨라지는 콜드 스타트 양상이 관찰됐다. 이 값은 통제된 성능 벤치마크가 아니므로 평균 응답 시간으로 일반화하지 않는다.
- Timer Trigger를 시험을 위해 5분 주기로 임시 배포했고, Azure 메트릭에서 실행 2회, 성공 2회, 실패 0회를 확인했다. 확인 후 매일 오전 6시 설정으로 복구해 배포했다.
- 로컬 브라우저 성능 측정에서 대형 이미지 최적화 후 연두부 카프리제와 토마토 비빔국수의 이미지 디코딩 시간이 약 1.7~2.1초에서 약 14~16ms로 관찰된 캡처가 있었다. 최악 프레임 간격은 약 1,600ms에서 17ms로 낮아진 캡처를 확인했다. 단, 캐시와 기기 조건을 통제한 공식 벤치마크가 아닌 탐색적 측정이다.

## 6. 프로젝트 수행 결과

### 문제 해결 과정

#### Azure에서 MySQL이 로컬 주소로 연결되는 문제

배포 환경에서 `127.0.0.1:3306` 연결 거부가 발생했다. 로컬 `.env` 설정과 Azure 앱 설정의 역할을 분리하고, 공통 DB 연결 모듈에서 Azure 환경에는 App Service/Function App 환경 변수를 사용하도록 정리했다. Azure에서는 `localhost`와 루프백 주소를 거부하고 원격 MySQL 호스트를 사용하게 했다. 필수 설정 누락은 명시적인 오류로 안내하며, Azure MySQL 호스트에는 CA 인증서와 인증서·호스트명 검증을 활성화했다.

#### DB 누락 및 배포 의존성 문제

초기 연결 중 `Unknown database` 오류와 `No module named 'mysql'` 오류를 경험했다. 실제 DB의 스키마 생성과 마이그레이션, 초기 데이터 적재 순서를 정리하고 `mysql-connector-python`을 최상위 `requirements.txt`에 포함해 로컬과 배포 환경의 의존성 기준을 통일했다.

#### 스크롤 중 레시피 이미지로 인한 지연

Chrome Performance 측정과 이미지별 요청·디코딩 시간을 이용해 재료 목록의 지연 구간을 조사했다. 긴 변이 약 5,700px인 이미지 두 장이 각각 약 25MP였고, 해당 이미지가 노출되는 구간에서 디코딩 지연이 컸다. 912×1,200px WebP 썸네일을 만들어 레시피 ID별로 제공했다. 최적화 후 측정 캡처에서는 디코딩 시간이 약 14~16ms, 최악 프레임 간격이 17ms로 관찰됐다.

### 수행 결과와 배운 점

이번 프로젝트에서 프론트엔드 시안으로 시작한 화면을 Streamlit과 연결하고, ETL·MySQL·외부 AI API·Azure 배포까지 하나의 서비스 흐름으로 구성했다. 특히 화면에서 보이는 지연을 감으로 처리하지 않고 브라우저 성능 기록과 이미지별 디코딩 측정으로 좁혀 간 경험을 통해, 네트워크 로딩과 브라우저 렌더링 병목을 구분하는 방법을 익혔다. 또한 로컬에서 동작하는 앱을 클라우드에 올릴 때는 코드뿐 아니라 DB 스키마, 환경 변수, TLS, 시작 명령과 배포 자동화까지 함께 준비해야 함을 배웠다.

### 개선 방향

1. **사진 인식 품질 검증:** 실제 장보기 사진과 정답 재료 라벨을 모아 precision/recall, 오인식·누락 유형을 기록한다. 모델 결과는 사용자가 확인하는 현재 절차를 유지한다.
2. **응답 시간 측정:** 첫 실행과 워밍업 실행을 구분하고, 반복 횟수·재료 조합·배포 환경을 고정해 p50/p95 응답 시간을 측정한다.
3. **SQL 튜닝 여부 판단:** 현재 로컬 데이터 기준 추천 함수 전체 실행의 중앙값은 약 233ms로 측정됐지만, 인덱스·쿼리 변경 전후 비교는 하지 않았다. 운영 환경에서 병목이 확인될 때 동일 조건으로 실행 계획과 성능을 비교한다.
4. **오류 관측성:** 웹 앱과 Function App의 실패, DB 연결 지연, Gemini API 오류를 Application Insights에서 추적하고 알림 기준을 정한다.
5. **데이터 복구와 비용 관리:** MySQL 백업·복원 절차를 문서화하고, App Service·MySQL·Functions·Storage의 월별 사용량과 비용을 확인한다.
6. **제출 문서 정리:** 프로젝트 실행 방법을 담은 `README.md`를 작성하고, 이 보고서의 실제 배포 URL과 실행 화면을 추가한다.

## 7. 소스코드 및 실행 방법

### 주요 디렉터리

| 경로 | 역할 |
| --- | --- |
| `app.py` | Streamlit 진입점, HTML 컴포넌트 연결 및 서비스 요청 처리 |
| `frontend/app_source.html` | 사용자 화면, 상호작용 및 브라우저 상태 관리 |
| `frontend/assets/` | 마스코트 등 화면 자산 |
| `services/` | DB 연결, 추천, 검색, 익명 사용자·즐겨찾기, Vision API 호출 |
| `etl/` | 레시피 수집, 재료 추출·표준화·적재, 썸네일 생성 |
| `sql/migrations/` | MySQL 스키마 및 기능 마이그레이션 |
| `jobs/favorite_ranker/` | 일일 즐겨찾기 순위 Function과 배포 도구 |
| `data/processed/recipe_thumbnails/` | 레시피 ID 매핑 파일과 최적화 WebP 이미지 |
| `requirements.txt` | Python 라이브러리 목록 |
| `startup.sh` | Azure Linux App Service 시작 명령 |

### 로컬 실행

1. Python 3.11을 설치하고 프로젝트를 내려받는다.
2. 프로젝트 루트에서 가상환경을 만들고 라이브러리를 설치한다.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

3. `.env.example`을 참고해 프로젝트 루트에 `.env`를 만들고 `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`을 설정한다. 사진 재료 인식을 사용할 경우 `GEMINI_API_KEY`도 설정한다.
4. SQL 마이그레이션이 적용되고 레시피 데이터가 적재된 MySQL에 연결되는지 확인한다.
5. 앱을 실행한다.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

실제 `.env`, `local.settings.json`, 비밀번호 및 API 키를 저장소에 올리지 않는다. Dockerfile은 현재 배포에서 사용하지 않는다.

## 8. 제출 전 보완 항목

- [ ] Azure Portal에서 실제 웹 앱 URL을 복사해 보고서에 추가한다.
- [ ] 앱 메인 화면, 추천 결과, 레시피 상세, 즐겨찾기 화면의 실행 캡처를 넣는다.
- [ ] Gemini 사진 인식은 샘플 사진으로 실제 호출을 확인하고, 결과를 사실대로 기록한다.
- [ ] 프로젝트 실행 방법과 환경 변수 설정을 `README.md`로 별도 작성한다.
- [ ] 이 보고서를 PDF 또는 PPT로 내보내고, 아키텍처 다이어그램 파일을 함께 제출한다.
- [ ] 제출 직전 `.env`, 실제 Function 설정 파일, 비밀번호, API 키, 개인 식별 정보가 포함되지 않았는지 저장소를 확인한다.

## 참고 자료

- 코드: `app.py`, `services/`, `etl/`, `jobs/favorite_ranker/`
- 데이터베이스 스키마: `sql/migrations/`
- Azure Function 설정 및 실행 안내: `jobs/favorite_ranker/README.md`
- 성능 측정 기록: `docs/performance-troubleshooting.md`
- 트러블슈팅 기록: `docs/portfolio-troubleshooting-ko.md`
