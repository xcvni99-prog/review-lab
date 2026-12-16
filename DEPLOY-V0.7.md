# V0.7 수익화·운영 통합 검증본

기준: V0.6 운영 소스 + 승인된 V0.7 구독 4개 / 광고 21개. 기존 요금제, 광고 할인 및 거래 중개 수수료 0% 유지. 운영 데이터 삭제/초기화 없음. 실제 운영 결제는 아직 검증하지 않음.

## 1. GitHub 검증
- 키워드 설계소: main에서 v07-payment-validation 브랜치 생성. 이 패키지의 keyword-lab/ 내부 루트 파일 4개를 동일 경로에 적용. .github/workflows/review-payment-tests.yml을 마지막에 생성. Keyword Lab payment bridge tests 결과 keyword-payment-validation-results 다운로드.
- 체험단 설계소: main에서 v07-validation 브랜치 생성. review-lab/ 내부 최상위 파일 및 tests 파일을 기존 폴더 구조대로 적용. .github/workflows/test.yml은 마지막에 기존 코드 전체 교체. Review Lab tests 결과 v07-validation-results 다운로드.
- 두 결과 ZIP을 확인하기 전에는 main 병합, Render 배포 및 결제 활성화 금지. 두 프로젝트 파일을 서로 섞어 올리지 않음. 기존 파일을 삭제하지 않음.
- 이번 로컬 검증은 체험단 160개 통과 / 전체 236개 수집. Flask 필요 테스트 76개 미실행. 키워드 140개 통과(19 subtests 별도 포함). Python compileall 통과. Ruff, PostgreSQL, 브라우저 및 실제 운영 결제 미검증.

## 2. 검증 통과 후 배포 순서
1. Supabase 두 프로젝트의 현재 데이터 백업 및 Render의 현재 배포 커밋 확인. 기존 환경변수와 기존 웹훅 주소 유지.
2. 체험단 설계소 Render review-lab 서비스에 GROBLE_WEBHOOK_SECRET을 추가: 키워드 설계소에 설정된 동일한 기존 시크릿 값을 Render 화면에서 복사. 채팅, GitHub 및 ZIP에 시크릿을 저장하지 않음. 기존 키워드 시크릿을 재발급하지 않음.
3. 체험단 설계소의 GROBLE_PAYMENTS_ENABLED=0 설정. 이는 홈페이지 결제 링크 노출 및 광고 결제 진입을 차단하는 플래그이며 서명된 웹훅 처리 자체를 차단하지 않음. 직접 외부 결제 링크는 별도 통제. 검증 완료까지 신규 상품 구매를 개시하지 않음.
4. 체험단 설계소 검증 브랜치를 main으로 병합하고 Render Manual Deploy → Deploy latest commit 실행. 기존 DATABASE_URL, SECRET_KEY, ADMIN_EMAILS 유지. 신규 테이블 자동 생성. 기존 수집 설정 및 수집 워크플로는 변경하지 않음.
5. 키워드 설계소 검증 브랜치를 main으로 병합하고 Render Manual Deploy → Deploy latest commit 실행. 기존 GROBLE_WEBHOOK_SECRET, DATABASE_URL 등 모든 환경변수 유지. 기존 그로블 수신 URL /api/webhooks/groble 유지.
6. 관리자 계정으로 키워드 설계소 로그인 후 https://keyword-lab.onrender.com/api/admin/review-payment-probe 접속. 정상 응답: {"status":"probe_ok","payments_enabled":false}. 결제나 권한 변경이 발생하지 않는 연결 확인용 요청. 503이면 양쪽 배포, 동일 시크릿 및 로그를 점검. 기존 웹훅 변경/시크릿 재발급 금지.
7. 체험단 홈페이지에서 /billing, /ads, /performance, /reports, /operating-policy 및 관리자 /admin/billing, /admin/payment-events, /admin/reports, /admin/operations 확인. /external 기존 공고 유지, /collaboration 기존 캠페인 기능 유지 확인. 키워드 설계소 기존 로그인, 요금제, 결제 기능도 확인.
8. 양쪽 테스트와 연결 확인 통과, 상품 검수/판매 상태 및 실제 결제 전제 확인 후 GROBLE_PAYMENTS_ENABLED=1로 변경하고 Render 적용. 그로블에서 테스트 발송은 전달 확인에 사용; 가상 테스트 이벤트는 실제 권한 부여 증명이 아님. 실제 구매·정기 갱신·환불은 별도 운영 확인이 필요. 본인의 승인 없이 결제를 발생시키지 않음.

## 3. 결제 동작
- 상품 ID 25개와 기존 승인 가격을 고정 매핑. 결제 링크 ref 값을 발급하고 웹훅 sellerReference와 대조. 동일 ID/전달 ID/결제 번호 중복 검사. 결제 완료 화면 이동만으로 권한 부여 금지.
- 키워드 설계소가 기존 그로블 HMAC 서명 검증 후 등록된 체험단 상품 이벤트를 원문 그대로 전달. 체험단 설계소에서 동일 시크릿으로 재검증. 키워드 기존 상품은 기존 처리. 수신 서버 오류 시 503을 반환하여 그로블 재시도 대상이 되도록 함.
- 정기결제 완료: 1개월 주기 및 다음 청구일 검증 후 권한 적용. 실패: 확인된 다음 재시도일 또는 최종 실패 유예 종료일 반영. 해지 요청은 이용 권한 유지, 실제 종료 이벤트에서 구독 권한 해제. 수동 관리자 권한 별도 보존. 활성 구독이 있는 경우 신규 구독/등급 변경 차단.
- 광고: 신청 당시 유형/등급/기간/금액 및 정원을 대조. 유효한 결제에만 집행. 환불 이벤트 기록, 전액 환불 광고 노출 중단. 정기결제 회차 환불은 구독 종료와 별개로 기록하고 관리자 확인. 부분 환불, 주문 식별 불일치, 기간/정원 문제는 관리자 결제 원장에 확인 대상으로 기록. 자동 환불 요청 API나 실제 정산 대행은 구현하지 않음.
- 관리자 수동 결제 승인과 웹훅 처리 원장은 별도. 원장 상품별 결제·환불 합계는 검증되어 매핑된 결제 기준. 예외 결제는 기록을 검토하고 판매자 화면과 대조. 수동 승인 시 운영자가 실제 구매자/상품/금액을 확인해야 함.
- 고급 활동/원고료/경쟁률 통계는 내부 활동 및 확인된 외부 공고 인원 데이터만 사용. 운영 안내 페이지는 서비스 동작 안내 초안이며 법적 약관·실제 환불 조건의 최종 확정과 실제 서비스 화면 검증은 남아 있음.

## 4. 장애 대응
- 신규 결제창 노출 중지: 체험단 GROBLE_PAYMENTS_ENABLED=0. 이미 진행 중인 결제 이벤트 수신은 유지됨. 신규 상품의 외부 직접 판매 중지는 그로블 판매 상태에서 별도 관리. 기존 키워드 상품이나 웹훅 주소 변경 금지.
- 자동 연결에 실패한 결제는 체험단 관리자 결제 원장에서 확인. 서명 오류/서버 오류는 Render 로그와 그로블 웹훅 내역 확인. 같은 결제번호를 수동으로 반복 승인하지 않음.
- 그로블 공식 참조값 설명: https://www.groble.im/help/guides/payment-window
