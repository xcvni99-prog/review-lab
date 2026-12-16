# DEVELOPMENT_RULES.md — 개발·검증·배포 절차

## 1. 안전한 시작
Windows PowerShell, C:\Projects\review-lab. GitHub 원격 `xcvni99-prog/review-lab`. 현재 main이 원격과 일치하는지 확인하고 사용자 미커밋 작업을 보존한다. `git status -sb`, `git remote -v`, `git log -1 --oneline`. 원격 최신화가 필요하면 사용자 변경을 먼저 확인하고 승인 범위 내 fetch; 강제 reset/clean/rebase 금지. 새 검증 브랜치 예: `git switch -c v144-validation`(실제 승인 버전명으로 변경). main 직접 커밋·push 금지. 커밋/검증 브랜치 push는 승인 범위에 맞춰 수행하고 main 병합/운영 배포는 명시 승인 후.

## 2. 개발 환경
- Python 3.12.10, Flask 3.1.3, pytest 9.2.0, Ruff 0.17.7(2026-12-16 PC 보고 기준). CI Ubuntu 24.04/Python 3.11/PostgreSQL 16, timeout 15분. 버전 차이 임의 변경 금지. 로컬 및 CI 호환 확인.
- `.venv` Python 직접 실행 가능(활성화 불필요). `requirements.txt` 기존 유지. 필요 시 `python -m venv .venv`, `.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest ruff`, `.\.venv\Scripts\python.exe -m pip check`.
- 신규 .gitignore는 로컬에 생성되어 미추적 상태. .venv, 캐시, .env/비밀 설정, 로컬 DB, 로그 및 테스트 임시 파일 제외; 공개 예제 .env.example 등은 유지. Git 기존 추적 파일을 임의 해제하지 않는다. `git check-ignore -v .venv/`, `git status -sb` 확인. 실제 staging은 명시 파일만.

## 3. 개발 순서
1. 승인 범위 및 영향 분석, 현재 기능/테스트/DB/권한 경로 확인.
2. 안전한 테스트 환경에서 변경 전 기준 테스트 확인(최근 483건 기준은 동일 소스일 때만 유효).
3. 기능별 구현, 신규 테스트 작성, 오류 직접 재현·수정 및 재검증. 기존 데이터 유지 가능한 additive migration, SQLite/PostgreSQL 호환, 동시 저장/중복 방지. 실패 시 원인과 대체 실행 방법을 기록.
4. UI 변경은 실제 템플릿 및 웹 요청 브라우저 검사. DESIGN_SYSTEM.md 기준.
5. 전체 회귀, 정적 분석, 컴파일, Git diff 및 변경 범위 검사. 신규 문서 갱신. 기존 결제/수집 등 미승인 파일 변화 없는지 확인.

## 4. 테스트 안전 및 실행
운영 DB/외부 결제/SMTP/수집 접근은 일반 테스트에서 금지. 특히 tests/test_app.py의 PostgreSQL 초기화 로직을 사전 확인한다. 실행 전 소스·테스트·JSON fixtures 등 필요한 파일을 포함한 임시 복사본, 운영 환경변수 미상속, 테스트 SECRET_KEY, 임시 SQLite 경로를 설정한다. 운영 DB 주소가 설정되어 있으면 실행하지 않는다. 실제 DB 경로를 코드에서 확인하여 지정한다. 기존 Codex 성공 방식은 외부 네트워크/DNS/외부 프로세스/PG 드라이버/임시 경로 외 SQLite 연결을 차단하는 감사 훅을 적용했다. 이를 재현하거나 동등하게 격리된 환경을 구성한다. 안전 조건을 확인하지 않은 단순 pytest 명령 실행 금지.

격리 환경에서 가상환경 Python으로 `pytest -q -rs --tb=short --color=no`(또는 동등한 `pytest.main` 실행). 전체 수집, 실패/오류/스킵, 실행 시간과 종료 코드를 기록. 신규 테스트가 전체에 포함되었는지 확인. PostgreSQL은 운영과 분리된 초기화 허용 테스트 DB(기존 CI 서비스 또는 독립 로컬 PostgreSQL 16)에서만. 독립 DB가 없으면 미실행으로 보고.

CI 기준 정적 검사(프로젝트 루트에서, 신규 Python 파일도 포함하여 실행):
```powershell
$files = git ls-files '*.py'
.\.venv\Scripts\python.exe -m ruff check --select F821,F822,F823,E9 $files --output-format concise
.\.venv\Scripts\python.exe -m compileall -q -f $files
.\.venv\Scripts\python.exe -m pip check
```
미추적 신규 .py 파일은 별도 검사 목록에 추가. Ruff 일부 규칙 통과를 전체 품질 검사로 과장하지 않는다. UI 브라우저 테스트는 독립 로컬 앱/DB, 외부 결제 링크 실제 클릭 금지, 테스트용 회원과 fixture 활용. 기존 scripts/v142_layout_check.py, v143_layout_check.py 등 실제 경로/의존성을 확인. Windows용 Chromium/Playwright가 필요하면 무료 개발 환경에만 설치(승인 범위 준수).

## 5. GitHub 및 배포
- 검증 브랜치에 변경 파일만 반영(숨김 파일 및 tests/fixtures 포함). `git diff --check`, `git status -sb`, staging diff 확인. .venv 및 인증정보 포함 금지. 기존 collect.yml/diagnostic.yml/test.yml, requirements, Render 설정은 미승인 변경 금지.
- 사용자 승인된 push 후 기존 Review Lab tests 확인. SQLite/PostgreSQL CI 및 Ruff 성공 여부를 해당 커밋 기준으로 확인. CI 실패 시 로그/원인 확인 후 수정, 통과 전 main 병합 금지. 통과 시 불필요하게 로그 다운로드나 같은 워크플로 반복 실행을 요구하지 않는다. 검증 브랜치에서 운영 수집 실행 금지.
- 사용자 승인 후 main 병합 및 Render 자동 배포 또는 Manual Deploy → Deploy latest commit. Auto-deploy 중이면 중복 배포하지 않는다. DB 변경 전 백업/복구 계획 확인; 기존 정상 커밋 기록. 운영 서비스 및 데이터 보존 확인.
- 배포 후 변경 페이지 위치, 정상 판단 기준 및 기존 기능 회귀 확인. 실제 운영 결제/환불/메일 발송은 별도 승인 및 안전한 테스트 계정에서만. 필요하면 이전 정상 배포 커밋으로 롤백; 운영 DB 삭제/초기화 금지.

## 6. 완료 보고 양식
버전/기준 HEAD, 승인 범위별 구현 상태, 변경 파일, 신규 기능, 신규·기존 테스트 수/성공/실패/스킵/미실행, 문법/Ruff/브라우저(화면·뷰포트·역할), SQLite/PG/CI/운영 구분, 보안·격리 검증, 구체 오류·대체 방법·미완료, 설정/DB/배포 변경, 적용 방법 및 확인 위치/판단 기준, Git 상태와 다음 단계. 실제 파일 저장·ZIP 요청 시 경로 유지 패치 ZIP 1개 제작 및 압축 검사, 다운로드 링크 실제 확인. 실행하지 않은 결과는 미검증. 사용자가 승인한 개발을 계획 설명만으로 종료하지 않는다. 작업 분할은 시작 전 고지한다.
