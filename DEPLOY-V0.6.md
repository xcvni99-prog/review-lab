# V0.6 통합 검증 및 배포 안내

기준: 사용자가 배포 확인한 V0.5 통합본 + 이메일 테스트 수정 + V0.5 UI 수정본.
기존 코드에서 app.py, v05_routes.py만 수정했고, v06_store.py/v06_routes.py 및 테스트를 추가했습니다. 수집기, 광고센터 DB 로직, 요금제·광고 가격, 기존 테스트 파일은 유지합니다. 기존 DB 삭제 또는 초기화는 하지 않습니다.

## GitHub 검증
1. main 기준 v06-validation 브랜치 생성.
2. ZIP 최상위 app.py, v05_routes.py, v06_store.py, v06_routes.py, DEPLOY-V0.6.md를 저장소 최상위에 업로드. tests/test_v06_store.py, tests/test_v06_web.py는 기존 tests 폴더에 업로드.
3. 기존 .github/workflows/test.yml의 내용을 ZIP의 동일 경로 파일로 교체 후 Commit. 자동으로 Review Lab tests 실행.
4. 최신 v06-validation 실행 상세 화면의 Artifacts에서 v06-validation-results 다운로드 후 전달. 검증 완료 전 main 병합 및 Render 배포 금지.
5. 최종 검증 성공 확인 후 main 병합, Render review-lab → Manual Deploy → Deploy latest commit. 환경변수 유지. 별도 Supabase SQL 실행 불필요 (앱 시작 시 신규 테이블 생성). 기존 외부 체험단 수집 워크플로 변경 없음.

## 운영 확인 위치
- /external: 기존 6개 플랫폼 및 관심 공고 유지
- /plans: 기존 가격, V0.6 기능 안내
- /ads: 기존 광고센터 및 가격·정원 유지
- /collaboration: 협업 센터, 맞춤 추천, 제안, 캠페인, 캘린더, 유료 기능 링크
- /collaboration/discover: 리뷰어/광고주 맞춤 검색; 광고주는 리뷰어 선택 후 비교, 리뷰어는 자체/외부 공고 적합도
- /collaboration/offers: 송수신, 수락/거절/취소; 수락 시 캠페인 한 건 생성
- /collaboration/jobs: 기존 선정 체험단 연결, 신규 협업, 제출/수정/재제출/완료/평가
- /collaboration/calendar: 월별 일정, 이전/다음 달, 상세 링크
- /collaboration/items: 유료 회원 패키지/제안서/키워드/희망 원고료 관리
- /collaboration/alerts: 페이지 방문 시 최신 조건 알림 조회 (이메일 및 푸시 발송은 없음)
- /collaboration/history: 완료 이력 및 등급별 재협업 제안
- /match/<공고ID>: 소유 광고주의 조건 기반 추천 및 일괄 제안
- /collaboration/applicants/<공고ID>: PRO 이상 소유 광고주 신청자 분류, PREMIUM 추천

## 구현 기준 및 검증 범위
- 기존 가격과 수수료 0% 유지. 원고료는 상대방에게 직접 지급.
- 적합도는 실제로 설정된 분야(35), 채널(30), 지역(20), 최소 방문자(15), 리뷰어가 지정한 희망 원고료(20)의 가중치 일치율. 조건 없음은 미확인. 외부 공고는 확보된 채널·지역·현금 원고료만 사용. 선정 확률이 아님. PREMIUM 세부 근거 제공.
- 우수 리뷰어: 실제 완료 3건 이상 및 평균 평가 4점 이상. 최근 가입은 기존 회원 ID 역순(기존 DB에는 가입일 컬럼 없음). PREMIUM 우선 순위는 추천 조건 일치 점수가 동일한 경우 적용.
- 직접 제안 수락으로 생성된 협업은 자체 모집 공고의 선정 인원과 별도의 직접 계약으로 관리. 기존 공고 기반 선정은 기존 모집 인원 한도 유지.
- 일정 변경 및 검토는 해당 광고주, 콘텐츠 제출 및 체크리스트 완료는 해당 리뷰어, 평가는 완료된 캠페인의 양측만 가능. 제안/패키지/미션 및 기타 기능은 등급별 제한을 서버에서 적용.
- 알림은 사이트 내 조회형, 관심 공고 및 제출 일정 마감 3일 전, 최근 7일의 조건 일치 외부 공고 등. 외부 맞춤 추천은 상위 100개 표시.
- V0.6 캠페인 기능에 대한 실제 웹 요청 검증 및 PostgreSQL 검증은 CI 필요. 로컬은 Flask, Werkzeug, psycopg 및 Ruff 미설치로 실행 불가. pip Flask 설치 시도 실패. 로컬은 SQLite 단위·저장·회귀 테스트 및 문법/Jinja 구문 검사 수행. 실제 브라우저 렌더링 검증 및 운영 DB 검증은 미실시.
- 모든 결제 자동화 및 고급 수익 보고서 등은 기존 승인 로드맵에 따라 V0.7에서 개발.
