# HANDOFF.md — 최신 작업 인수인계

## V1.9.0 SEO 관리센터 접근 수정 (2026-12-18)
- 운영 GET /admin/seo 403 확인. 직전 ADMIN 표시만으로 해당 요청의 세션 상태를 확정할 수 없음.
- 미로그인과 일반 계정에 구분된 안내 및 재로그인 제공. 로그인 복귀는 정확한 /admin/seo 경로만 추가하고 기존 관리자 판정과 POST 보호 유지.
- 격리 SQLite SEO 테스트 6건, Edge 로그인 복귀 및 관리자 메뉴 이동, 5개 화면 폭, 문법·Ruff 통과. 전체 회귀·CI·운영 결과는 PR 및 배포 기록에서 확인.
- 운영 확인 시 같은 브라우저에서 관리자 메뉴로 접근. 반복 거절 시 표시된 안내 종류와 시각 확인. 환경변수 변경 없음.

갱신일 2026-12-16 KST. 대상 review-lab. 작성 기준: 기존 승인 대화, V1.4.3까지 배포 안내/정책 소스, 사용자 전달 Codex 최종 보고. 이 문서 작성 자체는 서비스 코드 변경 또는 테스트 재실행이 아니다.

## 1. 최신 상태
- 최신 전달 개발 버전 V1.4.3 디자인 정밀 개선. PC에 GitHub 저장소 두 개 복제 완료; 현재 review-lab 폴더가 Cursor에 열려 있다. 실제 운영 커밋은 미확인.
- review-lab: C:\Projects\review-lab, origin https://github.com/xcvni99-prog/review-lab.git, main 추적 origin/main. keyword-lab의 확인된 올바른 원격은 https://github.com/xcvni99-prog/keyword-lab.git (과거 계정명 끝 g 누락 주소 사용 금지). 두 프로젝트는 분리.
- Codex 공식 확장 openai.chatgpt 설치, Windows 초기 설정 및 터미널 실행 확인. 웹 ChatGPT의 대화가 Codex에 자동 공유되는 것은 아님. 문서 7종으로 개발 맥락 전달.
- Python 3.12.10, .venv, Flask 3.1.3, gunicorn 23.0.0, psycopg/psycopg-binary 3.3.10, reportlab 4.5.1, pytest 9.2.0, Ruff 0.17.7. 가상환경 직접 실행. 기존 requirements.txt 미변경.

## 2. 최신 PC 테스트 기준 (Codex 보고 결과)
| 검증 | 결과 |
|---|---|
| SQLite 전체 회귀 | 483 passed in 238.89s (0:03:58), 종료 0 |
| 실패/오류/스킵 | 각각 0 |
| 테스트 파일/함수 정의 | 36개/199개(파라미터화 등으로 실행 수 483개) |
| Python 문법 | Git 관리 74개, compile=0 |
| Ruff | 74개, F821,F822,F823,E9, All checks passed! |
| pip check | No broken requirements found. |
| PostgreSQL | 독립 테스트 DB 미확보로 미실행 |
| 브라우저/운영 로그인/SMTP/실결제 | 이번 PC 검증에서 미실행 |

독립 임시 소스 복사본, 운영 DATABASE_URL/TEST_POSTGRES_URL 제거, 테스트 SECRET_KEY, 임시 SQLite, 외부 네트워크/DNS/프로세스/PG 드라이버/외부 SQLite 경로 차단 사용. 초기 fixture JSON 누락으로 수집 오류 발생; 기존 JSON을 복사 대상에 포함해 원본 코드 수정 없이 전체 재실행 성공. 운영 DB 접근 없음.

## 3. 작업 종료 Git 상태(문서 추가 전)
```text
## main...origin/main
?? .gitignore
```
.gitignore 로컬 신규 생성, .venv 및 캐시/비밀/DB/로그 제외 확인. 기존 서비스·테스트·CI·requirements 변경 없음. Commit/Push/배포 없음. 현재 이 지침 ZIP을 풀면 7개 Markdown 파일이 추가된다. 기존 파일이 동일 이름으로 있다면 덮어쓰기 전 비교한다. 실제 현재 상태는 git status로 재확인.

## 4. 다음 Codex 지시
1. AGENTS.md 및 관련 6개 문서를 읽고 실제 프로젝트 파일·테스트·HEAD와 비교한다. 확인되지 않은 기능/정책 불일치만 보고한다. 문서를 임의 변경하지 않는다.
2. .gitignore와 문서 7종 외에 기존 소스 변경이 없는지 확인한다. 비밀값이나 로컬 DB/venv를 출력하거나 staging하지 않는다.
3. 사용자 승인 시 문서/환경 설정 전용 검증 브랜치에서 해당 8개 파일만 커밋 및 push. main 병합 및 배포는 별도 승인. 사용자 승인이 없으면 로컬 상태 유지.
4. 다음 기능 개발 요청 시 기존 정책과 범위를 확인하고 실제 코드 수정부터 진행한다. 새 버전은 사용자 승인으로 정한다. 483개 기준 테스트를 안전한 독립 환경에서 재현하고 신규 테스트 추가.
5. 키워드 설계소 개발 환경 및 지침은 별도 프로젝트 단계에서 구성. review-lab 문서를 그대로 복사하지 않는다.

## 5. 남은 업무
ROADMAP.md 참고. 특히 상세 회원 활동 타임라인 및 관리자 통계 일부, PostgreSQL, 개별 화면 브라우저, 실SMTP/결제, 법적 전문은 검증 또는 구현 상태를 완료로 바꾸지 않는다. V1.4.3 이전 일부 테스트는 Flask 부재로 제한됐으나 현재 로컬 Flask는 설치됨. 새로운 환경 오류 발생 시 실제 오류를 확인하고 해결/대체 방법을 적용한다.

## 최신 인수인계 · 2026-12-17 · V1.4.4

이전 기록의 지침 등록 작업은 PR #19로 완료했다. 기준 main ed0b9f7의 CI 성공은 이번 변경의 CI 결과와 구분한다. 현재 v144-validation에서 로컬 구현 및 검증을 완료했다. Git 커밋·푸시·운영 배포 미수행. 변경 경로 및 적용 방법은 DEPLOY-V1.4.4.md 참조.

- 변경 전 격리 SQLite 483 passed in 246.65s. 첫 전체 실행에서 기존 test_external_template이 새 chips 변수를 받지 못해 489건 통과·1건 실패. 템플릿 기본값을 수정해 기존 테스트를 그대로 통과하고 신규 검사 2건을 더 추가했다. 최종 492 passed in 260.54s, 실패·오류·스킵 0, 종료 0.
- 가상환경 Python, 운영 환경변수 미상속, 임시 복사본과 테스트 SQLite, 외부 네트워크·PG·외부 경로 DB 및 프로세스 차단. 76개 Python 파일 컴파일 및 Ruff F821,F822,F823,E9 통과, pip check 정상.
- 로컬 Playwright 1.66.0 및 Edge 사용. Flask 테스트 응답 58개를 1920·1440·768·390px에서 확인했다. 페이지 가로 넘침 및 JS 오류 0건. 기본 리뷰어 미디어킷 403은 정상 접근 화면 수에서 제외하고 PREMIUM 화면을 별도로 확인했다. 격리 Flask와 Edge 간 요청 전달로 필터 제거, 관심 저장·위치 복원, 글 오류 복구 및 등록, 댓글 앵커, 관리자 검색 확인. 브라우저 리다이렉트는 테스트 클라이언트가 처리했다. 모든 경로의 모든 조작을 검증한 것은 아니다.
- 이번 버전의 독립 PostgreSQL, GitHub CI, 운영·SMTP·실결제 미실행. GitHub 반영과 배포는 별도 승인 범위. 다음 버전의 신규 기능은 착수하지 않았다.

## V1.4.5 공개 목록 수집 개선 · 2026-12-17

v145-collection-validation, 기준 770739b. 2026-12-17 로컬 SQLite 501 passed in 281.03s, 오류·실패·생략 0. Python 78개 컴파일 및 CI Ruff, pip check 성공. 공개 홈 → 임시 SQLite → 검색에서 리뷰플레이스 20, 레뷰 30, 포포몬 12건 확인, 반복 신규 0건. 서울오빠 robots.txt 시간 초과 및 이전 CI 403. Edge 4개 너비 × 4곳에서 가로 넘침 없음(서울오빠는 접근 제한 테스트 데이터). 해당 수치는 운영 결과와 구분한다. PR·배포 후 확인 절차는 DEPLOY-V1.4.5.md 참조.

## V1.4.6 서울오빠 지원 종료 · 2026-12-17

서울오빠 수집 재시도는 종료한다. 격리 SQLite 첫 실행 499 성공, 관리자 테스트용 테이블의 source 열 누락으로 2 실패. 테스트 테이블 보완 후 관련 29건 성공. 문법·Ruff·pip check 및 Edge 390/768/1440/1920px에서 선택지 9곳과 가로 넘침 없음 확인. 병합 전 전체 재검증과 Actions 확인 필요. 배포 후 /external 선택 목록과 이전 필터 안내를 확인한다.

## V1.5.0 직접 모집 활성화 · 2026-12-17

기존 Render 자동 배포 사용. /direct, /campaign/start, /external, /static/direct150.js 확인. 공개 주소는 review-lab.onrender.com 기준. 비회원 초안은 로그인 또는 가입 버튼을 누를 때 같은 탭의 sessionStorage에 저장하며 30분 내 복원 후 제거한다. 격리 테스트 3건, Edge 390/768/1440/1920에서 작성·미리보기·초안 복원 및 가로 너비 확인. 최종 격리 SQLite 504건 통과, 문법·Ruff·pip check 통과. CI는 병합 전 확인한다. 운영에서 시험 공고나 회원을 생성하지 않는다.

## V1.5.2 모집 성과 · V1.5.3 검색 노출 개선 · 2026-12-17

기존 Render 자동 배포. 시작 시 v152_views(공고·경로별 집계), v152_saved(관심 공고)만 추가 생성한다. 기존 데이터 소급 추정 금지. /campaign/manage에서 모집 성과 확인. 신청 전환율 분자는 첫 집계 이후 취소 제외 신청, 분모는 재방문 포함 조회. /direct, /robots.txt, /sitemap.xml, /static/share153.png 공개 응답 확인. 격리 SQLite 507건 통과, Ruff·문법·pip check 통과. Edge 360·390·768·1440·1920에서 우측 버튼 간격과 유입 요청 및 성과 차트 확인. 실제 검색엔진 색인 여부는 별도 확인 필요.

## V1.5.4 설계소 간 바로가기 · 2026-12-17

SQLite 508건, Ruff·문법·pip check 통과. Edge 320~1920px 8개 너비에서 홈과 캠페인 관리 헤더 정렬과 링크 확인. 관리자 경로는 제외. 배포 후 양방향 새 탭 이동 확인. 구분값은 통계 저장 기능을 포함하지 않는다.

## V1.5.5 브라우저 브랜드 표시 · 2026-12-17

기존 Render 자동 배포 사용. /favicon.ico 및 /favicon.ico?v=155, /manifest.webmanifest와 홈·직접 모집·외부 검색 제목 확인. 격리 Edge 390·1366px에서 12개 화면별 브랜드 제목·자매 사이트 링크와 아이콘 7종 디코딩 확인. 문법·Ruff·pip check 통과. iOS·Android 실기기 홈 화면은 미검증. 신규 의존성·DB·환경 설정 변경 없음.

## V1.6.0 블로그 이웃 초대 · 2026-12-17

기존 Render 자동 배포 시 v160_events·v160_grants 생성, 최초 한 번만 NEIGHBOR 활성화. /admin/events에서 실제 기간·잔여석 확인 및 신규 지급 중단 가능. 중단·수정은 기존 지급분에 소급하지 않는다. 이벤트만으로는 결제 주문이나 구독을 만들지 않는다. 신규 계정 기준 1회, 동일인의 여러 이메일 및 이웃 여부는 판별하지 않는다. 격리 전용 테스트 7건 통과. Edge 360·390·768·1366·1920px에서 코드 확인·혜택·관리 화면 검증. 운영 테스트 회원 생성, 실결제 금지.

## 2026-12-17 · V1.7.0~1.7.4 검증 브랜치
- V1.7.0 공고 유형·복수 채널·일정·미션·금액과 공개 HTTPS 이미지(최대 4장), 홈 검색, 직접 모집 카드와 상세. campaign170.py, v05_routes.py, direct150.py, 관련 템플릿 및 정적 파일.
- V1.7.1 /direct 신청순·24시간 신청순·최소 방문자 없는 모집. /discover 저장 시점 이후 새 공고 알림(최근 일치 30건), 4건 비교와 최초 대비 증감. v130_store.py, workspace17.py.
- V1.7.2 /activity 월간 마감 달력, 완료 단계, 최초 제출 준수율, 외부 개인 기록. 수동 정산은 결제와 무관.
- V1.7.3 /terms/<cid> 신청자 비교와 신청 당시 조건, /schedule/<jid> 일정 변경·연장 협의 및 기존 신고 연결. v05_store.py, v06_store.py, v06_routes.py. 사업자/SNS 인증은 검증 수단·동의·보유 기간이 정해지기 전까지 증빙을 받거나 인증 표시하지 않는다.
- V1.7.4 /friends 개인 초대장, 제3자와 직접 모집 제출·완료 후 추가 배너 최대 3종. 금전·멤버십 보상 없음. 키워드 설계소 PR #5와 명시적 키워드 전달. 자동 분석 없음.
- app.py와 templates/workspace17.html에서 연결. 기존 구독, 권한, 결제, 환경변수 및 의존성 유지. 앱 시작 시 v170_details, v171_pref, v171_compare, v172_track, v173_terms, v173_request, v174_links, v174_refs만 추가 생성. 기존 자료 추정·소급 변환 없음.
- tests/test_workspace17.py 신규 4건. 격리 SQLite 1차 실행 중 협업·알림 단독 초기화에서 v173_terms 및 v171_pref 누락 확인 후 공통 초기화로 이동. 2차 실행 시 세션 없는 홈 렌더링 5건 실패를 확인해 전달된 회원 정보로 분기. v06_store 31건 통과. Edge 1366/390/320, 문법, Ruff, pip check, node --check 통과. 전체 재실행과 PostgreSQL은 최종 실행 기록 및 GitHub Actions에서 확인.
- 신규 설치 절차 없음. 검증 브랜치 CI 성공 후 PR 병합 및 Render 자동 배포. 배포 후 /direct의 유형 선택, /campaign/start의 미션, 홈 검색, Render live SHA를 대조한다.

## 2026-12-18 · V1.8.0~V1.8.4
기준 b036de0. roadmap-184-validation에서 구현. 기존 결제·요금표·선착순 이벤트·역할·환경변수 유지. app.py 및 lab18.py, templates/lab18.html, static/lab18.*에서 연결.
- V1.8.0 campaign170.py, templates/fields170.html 등. 광고주 로그인 후 이미지 4장 선택·교체·대표 전환. 장당 10MiB, JPEG/PNG/WebP, 서버에서 1280px·200KiB 이하 WebP 재인코딩. Pillow 명시. 외부 Storage 무료 잔여량과 전송 한도 미확인으로 기존 DB 내 미디어 예산 0 기본값. /admin/verification에서 무료 DB 여유·전송량·과금 방지를 확인한 뒤에만 1~100MiB 설정. 70·85·95% 표시, 95%부터 신규 저장 제한. 수치에는 DB 오버헤드와 전송량이 포함되지 않는다. 사진 제거는 공고에서 연결 해제하며 과거 이력과 공유 원본 유지.
- V1.8.1 /verify, /admin/verification. 기존 SMTP 사용 가능 시 30분 이메일 코드, 24시간 SNS 코드 및 관리자 대조. 서류 접수는 개인정보 처리방침과 저장 예산을 확인하기 전까지 비활성. 검토·철회 시 원본 제거, 7일 만료 후 첫 홈·직접·정기 모집 조회 시 정리. 사업자 실시간 상태 확인 기능 없음.
- V1.8.2 /recommend, templates/suggest18.html, growth153.py, v131_store.py, v06_routes.py. 자체 및 외부 최근 각 100건 범위, 조건별 점수와 근거, 30일 관심·신청 신호, 비활성화·초기화, 공개 리뷰어 평가. 인접 지역은 직접 지정.
- V1.8.3 /friends, /rewards, promo160.py. 초대 후 인증 시 PRO 7일 또는 14일, 기존 가입 이벤트 수혜자는 신규 혜택 제외. 제3자 직접 모집 완료 시 추천인 PREMIUM 7일, 월 5명·연 15명. 자격 확인·수령 후 FREE에서 사용. 하루 3번째부터 관리자 검토. QR·배너 제공.
- V1.8.4 /repeat, v130_store.py. PRO 이상 원본 최신 정보에서 회차 생성. 별도 작업 서버 없이 홈·직접 목록·예약 관리 조회 시 만기가 된 예약을 요청당 5건까지 처리. 등급·한도 재확인, 일시 중지·취소, 수신 동의한 즐겨찾기 대상 한도 내 재제안, 회차 지표 제공. 지난 마감은 재설정 필요. 정각 실행 보장 없음.
- 앱 시작 시 v05_store.migrate 경유 신규 테이블과 인덱스 추가. pip install -r requirements.txt 후 기존 실행 방식 유지. 신규 tests/test_lab18.py 8건. 격리 로컬 기능 및 디자인 15건 통과, Edge 1920/1440/768/390/320, 문법·Ruff·Node·pip check 검증. 사진 수 입력란과 사진 주소 선택자 충돌, 추천 해제 시 기존 영역 잔류를 수정. 최종 전체 회귀·CI·자동 배포는 실행 결과와 Render live 커밋으로 판정.

## 2026-12-18 · V1.8.5
- 기준 400f5fe. lab18.py, templates/lab18.html 및 workspace17.html에서 친구 초대 광고주의 PRO 14일 지급 조건을 이메일 확인과 첫 정상 직접 모집으로 변경. /rewards에서 수령. 현재 모집 중, 유효한 제목·지역·분야·채널·정원, 혜택 또는 원고료가 있는 공고를 확인한다. 다른 광고주와 제목·설명·혜택이 모두 일치하면 관리자 검토. 기존 지급·회수 기록 및 기존 가입 이벤트 중복 제한 유지. 사업자 서류 불필요.
- templates/fields170.html, static/direct150.js, static/lab18.js 및 lab18.py에서 신규 사진은 대표 1장·상세 2장, 변환 파일당 100,000바이트 이하 WebP로 제한. 기존 네 번째 사진은 수정 시 명시적으로 해제하기 전까지 유지. 브라우저에서 사진을 최적화·미리보기·내려받기 가능. 사용자 결정에 따라 무료 용량·과금 방지 확인 전까지 서버 직접 저장 활성화 보류, 실제 등록은 공개 HTTPS 주소 사용. 운영 설정·요금제·DB 스키마·의존성 변경 없음.
- tests/test_v185.py 신규 4건 포함 관련 12건, Python 문법·Ruff·pip·JS 검사 통과. Edge 1920/1440/768/390/320에서 실제 PNG 파일을 통한 WebP 다운로드, 대표 전환, 저장 보류 시 제출 파일 없음 확인. 테스트용 이메일 전송 대체. 전체 결과는 GitHub Actions와 실행 보고서 참조. 기존 main 병합 및 Render 자동 배포 절차 사용.

## 2026-12-18 · V1.9.0 검색 유입
기준 be1bf7a, seo190-validation. organic190.py 및 articles190.py, 관련 템플릿과 정적 자산으로 통합 모집 디렉터리·외부 요약·정보 연구소 12편·회원 및 광고주 안내·/admin/seo를 제공한다. 기존 app.py, growth153.py, v05_routes.py, templates/detail170.html과 연결. 검색엔진 소유권 설정·제출 순서, 경로별 색인 기준, 보고서 형식, 표본 진단 범위, 신규 테이블 4종은 SEO190.md 참조. 계정 확인과 사이트맵 제출, 색인 검증은 운영자 작업이다. 광고 정원·가격 및 결제·수집 엔진·회원 권한 변경 없음. tests/test_organic190.py 신규 5건과 Edge 1920/1440/768/390/320 확인. 격리 SQLite 최종 538건 통과(실패·건너뜀 0건), Python 문법·Ruff·Node·pip check 및 5개 화면 폭 재검증 통과. PostgreSQL 및 배포 결과는 CI·Render 실행 보고 기준.
