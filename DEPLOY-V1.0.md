# 체험단 설계소 V1.0 통합 검증 후보

## 적용 대상
V0.7 운영 버전이 반영된 review-lab 저장소만 수정합니다. 키워드 설계소 코드, Render 환경변수, 그로블 설정은 변경하지 않습니다. 기존 DB 데이터는 유지하고 문의 테이블 및 인덱스만 추가합니다.

## 설치 및 검증
1. GitHub review-lab의 Code 탭에서 main 선택 → 브랜치 목록 → v10-validation 입력 → Create branch from main.
2. v10-validation 브랜치에서 Add file → Upload files. ZIP 내부 파일과 폴더를 동일 경로에 업로드합니다. 기존 파일은 삭제하지 않습니다.
3. Code 탭에서 .github/workflows/test.yml이 v10-validation-results를 생성하도록 바뀌었는지 확인합니다. 누락되면 해당 브랜치에서 기존 파일을 편집하고 ZIP 내부 .github/workflows/test.yml 내용으로 교체합니다.
4. Actions → Review Lab tests → 최신 v10-validation 실행 확인. 자동 실행되지 않았으면 Run workflow에서 해당 브랜치 선택. SQLite 및 PostgreSQL의 전체 274개 테스트와 정적 검사 결과를 확인합니다. Artifacts에서 v10-validation-results 다운로드.
5. 검증 결과 확인 전 main 병합하지 않습니다. 검증 통과 후 Pull requests → New pull request → base main, compare v10-validation → Create pull request → 테스트 통과 확인 → Merge pull request → Confirm merge.
6. Render review-lab → Events → Manual Deploy → Deploy latest commit (자동 배포 중이면 중복 실행하지 않음). Live와 최신 커밋 확인. 환경변수는 유지합니다.

## 홈페이지 확인 위치 및 판단 기준
- / : PC와 모바일에서 홈·전체 메뉴 표시. 모바일 전체 메뉴 열기/닫기 가능.
- /external : 기존 공고 및 검색·관심 공고 유지.
- /guide : 리뷰어, 광고주, 협업 및 구독 가이드 표시.
- /plans : 리뷰어 8,900/10,900원 및 광고주 9,900/11,900원 유지.
- /billing, /ads : 기존 주문·광고 상태 유지, 구독 및 광고 결제창 연결 유지.
- /support : 로그인 회원 문의 접수, 본인 문의 및 답변만 열람. 중복 미처리 문의 차단, 처리 대기 최대 10건, 최대 2,000자.
- /admin/support : 관리자만 접근 및 답변 가능.
- /terms, /privacy, /refund-policy : 이용 기준 및 정책 안내 표시. 법적 전문은 운영자 확정 필요.
- /collaboration, /performance : 기존 협업 및 통계 기능 유지.
- 기존 키워드 설계소 관리자 탭 주소창에 https://keyword-lab.onrender.com/api/admin/review-payment-probe 입력 → 기존 활성화 상태에서 probe_ok / payments_enabled:true 확인. 진단은 실제 결제 없이 동작합니다.

## 실제 결제 최종 검증(미실행)
자동 모의 테스트와 운영 결제는 별개입니다. 실제 구매는 명시적으로 승인된 테스트 계정으로만 진행합니다. 본인 결제 및 판매자 환불이 그로블 정책상 허용되는지 확인하고 실제 비용·수수료가 발생할 수 있음을 고려합니다. 결제창에서 주문 참조값이 보존되는지, 판매자 주문과 서비스 결제 원장이 일치하는지, 구독 등급 및 광고 상태가 실제 결제 이벤트 후 반영되는지 확인합니다. 정기결제 해지 요청 및 종료 이벤트와 회차 환불을 구분합니다. 실제 다음 회차 갱신은 해당 청구 시점의 기록으로 별도 확인합니다. 부분 환불 및 회차 환불은 관리자 확인 대상으로 기록하며 자동 환불 요청 API는 기존과 같이 제공하지 않습니다. 카드번호, 비밀번호, 시크릿을 로그에 남기지 않습니다. 실제 결제 또는 환불을 본 개발 과정에서 발생시키지 않았습니다.

## 검증 범위
로컬 체험단 186개 통과, 키워드 140개 및 하위 테스트 19개 통과. 체험단 전체 274개 수집, Flask 필요 88개 미실행. PostgreSQL 및 Ruff 미실행. Chromium 공통 템플릿 16개 화면 조합 검증. 광고 21개 상품 모의 결제/환불 테스트는 186개에 포함. 법적 이용약관 및 개인정보 처리방침 전문(사업자·보유기간·위탁 등 실제 정보), 실제 운영 결제와 전체 Flask 웹 검증은 남아 있습니다. 정식 출시 확정판이 아닌 통합 검증 후보입니다.
