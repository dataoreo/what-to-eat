# 뭐해먹고살지? 프로젝트 결과보고서

> 최종 제출용 · 작성일: 2026년 12월 20일

## 1. 프로젝트 개요

### 프로젝트명

**뭐해먹고살지? — 냉장고 재료 기반 레시피 추천 서비스**

### 개발 배경

가정에서 이미 보유한 식재료를 활용할 수 있는 요리를 찾고, 필요한 재료와 조리 방법을 확인하는 과정을 한 곳에서 해결하고자 했다. 레시피를 단순 검색하는 데 그치지 않고 현재 보유 재료에 맞춰 후보를 정렬하며, 부족한 재료와 조리 정보를 함께 제공하는 것을 목표로 했다.

### 프로젝트 목표

- 냉장고에 보유한 식재료로 만들 수 있는 메뉴를 빠르게 찾도록 도와 메뉴 선택의 부담을 줄인다.
- 레시피 탐색부터 필요한 재료와 조리 방법 확인까지 한 서비스에서 이어지도록 해 여러 곳을 찾아보는 불편을 줄인다.
- 공공 레시피 데이터를 활용한 서비스를 데이터베이스와 클라우드에 연결해 실제로 실행·배포 가능한 웹 애플리케이션으로 구현한다.

## 2. 주요 기능 및 구현 내용

### 재료 기반 추천

사용자가 입력한 재료는 ETL에서 쓰는 표준화 규칙으로 정리해 레시피 재료와 비교한다. 주재료는 정확히 일치할 때 1점, 포함 관계로 관련 재료로 판정될 때 0.5점을 반영한다. 한 보유 재료가 여러 필요 재료에 중복 대응하지 않도록 정확 일치를 먼저 배정하고, 유사 일치는 일대일로 연결한다. 물은 기본 보유 재료로 간주해 점수 분모와 부족 재료에서 제외한다. 조미료는 주재료보다 낮은 가중치(정확 일치 0.25, 관련 일치 0.125)를 사용해 조미료 하나가 추천 결과를 과도하게 좌우하지 않게 했다. 사용자는 카테고리로 결과를 좁히거나 부족 재료가 적은 순으로 정렬할 수 있다.

### 레시피 검색과 상세 정보

레시피명 검색과 검색어 없이 전체 레시피를 페이지 단위로 탐색하는 기능을 제공한다. 상세 패널에는 레시피 이미지, 필요 재료와 분량, 조리 순서가 표시된다. 식품안전나라 원본에서 제공하는 중량 기준, 열량, 탄수화물, 단백질, 지방, 나트륨 값도 표시한다. 원본 데이터에 없는 수치는 임의로 보완하지 않는다.

### 익명 사용자 데이터와 즐겨찾기

브라우저에 UUID 형식 식별자를 보관하고, 이를 키로 MySQL에 해당 브라우저의 보유 재료와 즐겨찾기를 저장한다. 사용자 계정이나 로그인은 없다. 브라우저 저장 데이터를 지우거나 다른 브라우저·기기에서 접속하면 기존 데이터와 연결되지 않는다. 개인 즐겨찾기와 전체 즐겨찾기 TOP 5를 제공하며, 순위 스냅샷은 Azure Functions Timer Trigger가 매일 오전 6시(한국 시간)에 갱신한다.

### 사진에서 재료 후보 입력

JPEG, PNG, WebP 파일을 검증하고 이미지 방향을 보정한 뒤 크기를 축소해 Gemini API에 전달한다. 응답은 식재료 후보 목록으로 받고 사용자가 검토한 다음 보유 재료로 등록한다. 원본 사진은 앱 DB에 저장하지 않는다. 이 기능은 프로토타입이며, 정답 라벨을 갖춘 이미지 테스트셋을 이용한 인식 정확도 평가는 아직 수행하지 않았다.

### 레시피 이미지 최적화

스크롤 중 일부 고해상도 레시피 사진의 디코딩 지연을 측정하고, 큰 이미지를 레시피 ID와 연결된 WebP 썸네일로 제공하도록 했다. 측정 결과는 기기·캐시 조건을 통제한 공식 성능시험이 아니므로 최적화 전후 수치를 보편적인 성능으로 해석하지 않는다.

## 3. 전체 시스템 아키텍처

```mermaid
flowchart LR
    Browser[사용자 브라우저<br/>재료 · 검색 · 즐겨찾기] <--> Web[Azure App Service<br/>Linux · Python 3.11 · Streamlit]
    Web <--> DB[(Azure Database for MySQL<br/>레시피 · 재료 · 익명 사용자)]
    Web <--> Gemini[Gemini API<br/>사진 속 재료 후보]
    Timer[Azure Functions Timer<br/>매일 06:00 KST TOP 5 집계] --> DB
    Source[식품안전나라 Open API] --> ETL[ETL<br/>수집 · 정제 · 표준화 · 적재]
    ETL --> DB
    GitHub[GitHub] --> Actions[GitHub Actions] --> Web
```

편집 가능한 원본 다이어그램은 [`what-to-eat-architecture.drawio`](what-to-eat-architecture.drawio)이다. 주요 구성과 흐름은 다음과 같다.

1. 사용자 브라우저가 Streamlit 화면을 통해 재료·검색·즐겨찾기 요청을 보낸다. 브라우저 ID와 조미료 선택 상태 일부는 `localStorage`에 저장한다.
2. Azure App Service(Linux, Python 3.11)가 Streamlit 앱과 Python 서비스 계층을 실행한다.
3. 서비스 계층은 TLS가 설정된 Azure Database for MySQL Flexible Server에 접속해 레시피, 재료, 익명 사용자 선호 및 즐겨찾기를 조회·저장한다.
4. 사진 재료 후보 추출은 외부 Gemini API를 호출한다. 반환 후보는 사용자 확인 후 재료 목록에 반영한다.
5. 별도 Azure Functions Timer Trigger가 매일 오전 6시(KST)에 전체 즐겨찾기 수를 집계하고 TOP 5 스냅샷 테이블을 갱신한다.
6. 오프라인 ETL은 식품안전나라 Open API 원본을 수집·정규화해 MySQL에 적재한다.
7. GitHub 저장소의 `main` 변경은 GitHub Actions를 통해 Azure App Service 배포로 이어진다.

## 4. 개발 환경 및 활용 기술

| 구분 | 기술 |
| --- | --- |
| 언어·웹 앱 | Python 3.11, Streamlit |
| 화면 | HTML, CSS, JavaScript, Streamlit Components |
| 데이터베이스 | Azure Database for MySQL Flexible Server, MySQL 8.4 |
| 데이터 접근 | `mysql-connector-python`, 공통 연결 모듈 `services/db.py` |
| 데이터 수집 | 식품안전나라 Open API, `requests` |
| AI 연동 | Google Gemini API (`google-genai`) |
| 이미지 처리 | Pillow, WebP 썸네일 |
| 서버리스 | Azure Functions Python v2, Timer Trigger |
| 호스팅·배포 | Azure App Service Linux, GitHub Actions |
| 설정 관리 | 로컬 `.env`, Azure App Service/Function App 환경 변수 |
| 실행 정의 | 최상위 `requirements.txt`, `startup.sh` |

Dockerfile은 현재 배포에서 사용하지 않는다. 앱은 Azure App Service Python 런타임과 `startup.sh`로 실행한다.

## 5. 클라우드 배포 및 실행 결과

### 배포 구성

| 항목 | 구성 |
| --- | --- |
| Azure 리소스 그룹 | `what-to-eat` |
| 웹 앱 | `what-to-eat-webapp`, Azure App Service Linux, Python 3.11 |
| 데이터베이스 | `what-to-eat-db`, Azure Database for MySQL Flexible Server, MySQL 8.4 |
| 순위 갱신 작업 | 별도 Azure Function App, Flex Consumption, Python v2 Timer Trigger |
| 자동 배포 | GitHub Actions, `main` push 또는 수동 workflow 실행 |
| 순위 갱신 시각 | 매일 06:00 KST (`0 0 21 * * *` UTC) |

배포 URL은 저장소 문서에 고정하지 않았다. 제출본에는 Azure Portal의 App Service 개요 페이지에서 확인한 실제 URL을 기입한다. API 키와 DB 자격 증명은 소스 코드 대신 Azure 리소스의 환경 변수에 둔다. Azure MySQL 연결은 TLS 인증서 및 호스트명 검증을 사용한다.

### 확인된 실행 결과와 한계

- App Service에서 앱을 실행하고 Azure MySQL에 연결해 추천 기능을 포함한 주요 화면을 확인했다.
- 초기 배포에서 `Unknown database` 오류가 발생했다. 앱 코드와 DB 서버 연결 자체가 되는지, 대상 데이터베이스의 스키마와 데이터가 준비됐는지를 분리해 확인하고 필요한 DB 생성·마이그레이션·적재를 완료했다.
- DB 연결 설정을 공통 모듈에 모으고, 로컬 `.env`와 Azure 환경 변수를 실행 환경에 따라 사용하도록 구성했다. Azure에서 `localhost` 또는 `127.0.0.1`을 DB 주소로 사용하는 설정은 명시 오류로 처리한다.
- 추천 첫 요청은 앱 기동 직후 느리고 이후 재요청이 빨라지는 현상이 관찰됐다. 반복 조건을 통제한 부하 시험은 아니므로 정량적인 평균 응답 시간으로 제시하지 않는다.
- 즐겨찾기 Timer Trigger의 임시 시험 일정에서 Azure 메트릭상 실행 2회, 성공 2회, 실패 0회를 확인한 기록이 있다. 운영 일정은 매일 오전 6시 KST이다.
- 성능 탐색 중 고해상도 사진이 있는 구간에서 긴 프레임 지연을 관찰했고, WebP 썸네일 적용 뒤 캡처에서 최악 프레임 간격이 약 1,600ms에서 17ms로 줄어든 사례가 있었다. 이는 특정 로컬 기기·브라우저의 탐색적 캡처이며 재현 가능한 공식 벤치마크는 아니다.

## 6. 프로젝트 수행 결과

### 주요 문제와 해결

#### Azure 배포에서 로컬 MySQL 주소로 연결

배포 앱이 `127.0.0.1:3306`에 접속해 연결 거부가 발생했다. 로컬 `.env`와 Azure App Service/Function App 환경 변수의 경계를 분리하고, DB 공통 연결 모듈이 해당 환경의 설정을 사용하도록 했다. 필수 환경 변수가 빠졌을 때 변수명을 안내하고, Azure 실행 환경에서 루프백 주소를 DB 호스트로 사용하면 구체적인 오류를 내도록 했다. Azure MySQL에는 TLS와 서버 인증서·호스트명 검증을 적용했다.

#### 데이터베이스와 의존성 준비

`Unknown database`, 스키마 컬럼 누락, `No module named 'mysql'` 등의 오류를 해결하면서 앱 프로세스가 연결하는 DB 서버와 마이그레이션을 실행한 서버가 같은지 확인하는 절차를 정리했다. 앱 배포만으로 DB 스키마가 자동 변경되지 않는 점을 확인하고, 마이그레이션과 의존성 설치를 별도 단계로 문서화했다.

#### 추천 점수의 체감 품질

물이나 기본 조미료가 부족 재료와 점수에 미치는 영향, 유사 재료의 과잉 매칭 문제를 검토했다. 물을 기본 보유 재료로 제외하고, 조미료 가중치를 낮추며, 정확 재료를 먼저 매칭한 후 남은 재료를 일대일로 유사 매칭하도록 개선했다. 추천 결과의 정확도 자체를 대표하는 사용자 평가 데이터는 아직 확보하지 않았다.

#### 스크롤 구간 이미지 지연

Chrome Performance와 이미지별 로딩·디코딩 기록으로 지연 원인을 살폈다. 전체 레시피를 한 번에 불러오는 실험에서는 수백 개의 이미지와 장시간 메인 스레드 작업이 발생할 수 있음을 확인했다. 이후 전체 레시피 탐색은 페이지 단위 조회로 제한하고, 큰 레시피 이미지는 WebP 썸네일을 사용하도록 했다. 스크롤과 맨 위로 이동의 반응 지표를 별도로 관찰해 이미지 처리 지연과 버튼 반응을 구분했다.

#### 모바일 및 패널 스크롤

모바일에서 화면이 잘리거나 상세 패널이 열린 상태에서 배경이 함께 움직이는 문제를 사용자 환경에서 반복 확인했다. 스크롤 컨테이너, 패널 휠 처리와 하단 고정 UI를 조정하며 실제 브라우저에서 확인했다. 브라우저·화면 크기별 전체 회귀 검증은 계속 개선할 영역이다.

### 소감

화면 프로토타입으로 출발한 프로젝트를 데이터 수집·정제, 관계형 DB, 외부 AI API, Azure 배포와 서버리스 스케줄 작업까지 연결했다. 클라우드 장애는 코드 오류만으로 설명되지 않으며 환경 변수, 네트워크, 데이터베이스 스키마, 패키지 설치, 시작 명령을 나눠 확인해야 한다는 점을 배웠다. 또한 체감 성능 문제를 브라우저 기록으로 관찰하고 이미지 크기와 조회량에서 원인을 좁혀 가며, 측정 데이터의 조건과 한계까지 함께 설명하는 경험을 했다.

### 향후 개선 방향

1. 실제 사진과 정답 재료 라벨을 모아 Gemini 후보의 정밀도·재현율과 오인식 사례를 측정한다.
2. 동일한 조건에서 첫 실행/후속 실행, DB 조회, Gemini 호출, 전체 렌더링 시간을 나눠 반복 측정한다.
3. 실제 사용 데이터와 실행 계획을 근거로 SQL 인덱스·쿼리 튜닝의 필요성을 판단한다.
4. 애플리케이션 오류, DB 연결 지연, Function 실패와 외부 API 오류를 중앙 로그·알림으로 관측한다.
5. MySQL 백업·복구 절차와 Azure 리소스 비용 점검을 문서화한다.
6. 다양한 모바일·데스크톱 크기에서 접근성, 탐색 상태, UI 겹침에 대한 회귀 확인을 수행한다.

## 7. 소스코드와 실행 방법

전체 실행 환경, 설치 단계, 환경 변수, DB 준비 및 배포 방법은 저장소 루트의 [`README.md`](../README.md)에 정리했다. 제출 소스에는 `app.py`, `frontend/`, `services/`, `etl/`, `jobs/`, `sql/`, `data/processed/recipe_thumbnails/`, `requirements.txt`, `startup.sh`와 관련 설정 파일이 포함된다. 실제 비밀 값이 든 `.env`와 Function의 `local.settings.json`은 제출·Git에 포함하지 않는다.

## 8. 제출물 체크리스트

- [x] 프로젝트 개요, 주요 기능, 아키텍처, 기술, 배포, 문제 해결을 담은 결과보고서
- [x] 편집 가능한 최종 아키텍처 구성도: [`what-to-eat-architecture.drawio`](what-to-eat-architecture.drawio)
- [x] 실행 환경과 설치·실행·배포 방법을 담은 한국어 README
- [ ] 제출 전에 실제 Azure App Service URL 입력
- [ ] 실행 화면 캡처(메인, 추천, 상세 정보, 즐겨찾기, 사진 재료 후보) 첨부
- [ ] `.env`, 실제 비밀번호·API 키, 개인 정보가 제출물에 없는지 최종 확인

## 참고 파일

- [`project-final-report-ko-proposal-format.docx`](project-final-report-ko-proposal-format.docx) — 제안서 양식으로 구성한 Word 제출본
- [`README.md`](../README.md) — 설치, 환경 설정, 실행 및 배포 방법
- [`what-to-eat-architecture.drawio`](what-to-eat-architecture.drawio) — 아키텍처 원본
- [`azure-deployment.md`](azure-deployment.md) — 배포 구성 메모
- [`portfolio-troubleshooting-ko.md`](portfolio-troubleshooting-ko.md) — 트러블슈팅 기록
- [`performance-troubleshooting.md`](performance-troubleshooting.md) — 브라우저 성능 측정 메모
- `jobs/favorite_ranker/README.md` — Timer Function 배포 방법

