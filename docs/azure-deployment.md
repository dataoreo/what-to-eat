# Azure App Service 배포 준비

## 준비된 항목

- 앱에서 참조하던 Downloads 폴더의 HTML을 `frontend/app_source.html`로 복사하고 저장소 경로를 사용하도록 변경했습니다.
- `startup.sh`가 Azure Linux App Service에서 Streamlit을 `0.0.0.0:8000`으로 실행합니다.
- Azure App Service 설정에 필요한 환경 변수 이름은 `.env.example`에 정리했습니다. 실제 비밀 값은 이 파일에 넣지 않습니다.

## 배포 전에 필요한 외부 설정

1. Linux 기반 Azure App Service를 준비하고 Python 런타임 버전을 선택합니다.
2. App Service의 Startup Command에 `bash startup.sh`를 지정합니다.
3. App Settings에 `GEMINI_API_KEY`, `GEMINI_VISION_MODEL`, `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`을 등록합니다. 값은 Azure Portal의 환경 변수 설정에 입력하고 코드나 Git에 저장하지 않습니다.
4. MySQL은 인터넷 또는 Azure 네트워크에서 앱이 접근 가능한 호스트여야 합니다. 현재 로컬 `.env`의 DB 호스트는 `localhost`이므로 그대로는 Azure 앱에서 쓸 수 없습니다. Azure Database for MySQL 등 원격 DB를 연결하고 방화벽/네트워크 접근을 허용해야 합니다.
5. 새 DB에는 `sql/migrations/000_core_schema.sql`을 먼저 실행해 레시피·재료 테이블을 생성합니다. 그다음 `DB_HOST`를 Azure MySQL로 설정한 로컬 환경에서 `python etl/load.py`를 실행해 레시피 데이터를 적재합니다. `etl/load.py`는 기존 레시피 테이블의 데이터를 삭제한 뒤 다시 적재하므로, 즐겨찾기 마이그레이션보다 먼저 실행해야 합니다. 마지막으로 `001_anonymous_preferences.sql`, `002_daily_favorite_rank_snapshot.sql`을 순서대로 실행합니다.
   ?? ?? ??? ????? ?? DB?? `sql/migrations/003_recipe_nutrition.sql`? ??? ? `python etl/update_recipe_nutrition.py`? ?????. ? ????? ??? ??? ????? ?? ???? ?? ?? ?? ??? ?????. ? DB? ??? `000_core_schema.sql`? ???? ?? ?? ??? ?????? ?? ??? ? ????.
6. 별도 Azure Function App을 만들고 저장소 루트에서 `jobs/favorite_ranker/publish.ps1 -FunctionAppName <앱 이름>`을 실행하면 매일 오전 6시(한국 시간)에 인기 순위 스냅샷을 갱신합니다. Function App에도 DB 환경 변수와 `AzureWebJobsStorage` 설정이 필요합니다. 자세한 내용은 [즐겨찾기 순위 작업 안내](../jobs/favorite_ranker/README.md)를 참고하세요.
7. 배포 후 로그에서 Streamlit 시작 여부, DB 연결, Gemini 이미지 인식 요청, Function 타이머 실행을 각각 확인합니다.

## 현재 배포 단계

아직 Azure 리소스에 배포하지 않았습니다. 이 개발 환경에는 `az` 명령이 없고, 사용할 App Service 대상도 프로젝트 파일에서 확인되지 않습니다. 배포하려면 Azure에 로그인된 CLI 또는 Portal 접근과 대상 Web App, 원격 MySQL 연결 정보가 필요합니다.

Azure App Service의 Linux Python 앱은 저장소 루트의 `requirements.txt`를 이용해 의존성을 설치하고, 사용자 지정 시작 명령을 지정할 수 있습니다. 참고: [Linux Python 앱 설정](https://learn.microsoft.com/en-us/azure/app-service/containers/how-to-configure-python).
