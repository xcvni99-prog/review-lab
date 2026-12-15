# V0.5 리뷰어·광고주 서비스 통합 검증본

이 ZIP은 V0.4 운영 소스를 바탕으로 생성한 변경 파일입니다. V0.5 전체 웹 테스트와 실제 운영 배포가 완료된 최종 출시본은 아닙니다.

## 적용 순서
1. GitHub의 main에서 `v05-validation` 브랜치를 생성합니다.
2. ZIP을 풀어 루트의 app.py, requirements.txt, v05_policy.py, v05_store.py, v05_routes.py, v05_mediakit.py 및 DEPLOY-V0.5.md와 tests 폴더의 새 테스트 파일 두 개를 동일 경로에 올립니다. 기존 파일을 삭제하지 않습니다.
3. `.github/workflows/test.yml`을 ZIP의 동일 경로 파일로 마지막에 교체하고 Commit합니다. GitHub 웹 업로드에서 숨김 폴더가 빠질 수 있으므로 직접 편집해도 됩니다. 기존 collect.yml과 diagnostic.yml은 그대로 유지합니다.
4. GitHub Actions의 Review Lab tests 중 v05-validation 브랜치에서 마지막 커밋에 실행된 항목을 엽니다. `v05-validation-results` Artifact를 내려받아 전달합니다. 결과가 실패해도 로그 전체를 전달합니다.
5. 현재는 main 병합, Render 배포 및 실제 DB 설정 변경을 하지 않습니다. SQLite 및 격리 PostgreSQL에서 123개 테스트 각각 통과 및 Ruff 확인 이후 운영 배포 절차를 진행합니다.

## 현재 확인된 결과
- 신규 정책/저장/PDF/템플릿 테스트 34개, 기존 수집/검색/저장 테스트 46개 통과 (총 80개).
- Python 문법 검사 및 워크플로 YAML 파싱 성공. 기존 V0.4 수집기 및 관련 테스트/fixture 파일 12개는 원본과 byte-for-byte 동일.
- 전체 테스트 123개 수집 성공. 전체 로컬 실행은 80개 통과, Flask 미설치로 43개 웹 테스트의 fixture 초기화 실패. Flask와 Ruff 및 PostgreSQL 드라이버가 로컬에 없어 설치도 실패한 상태입니다. GitHub Actions에서 실제 Flask, Ruff, 격리 PostgreSQL 검증을 수행합니다.

## 배포 후 확인 대상 (통합 검증 통과 후)
- /plans : 리뷰어 0/8,900/10,900원, 광고주 0/9,900/11,900원과 전체 혜택/적용 단계 표시.
- /register, /profile, /portfolio, /mediakit, /dashboard : SNS 주제, 채널 4종, 포트폴리오 한도, 미디어킷 권한/PDF, 신청·선정 이력.
- /reviewers, /reviewers?saved=1, /reviewer/<id> : 관심 리뷰어 분류, SNS 링크 및 PRO 이상 포트폴리오 열람 권한.
- /campaign/new, /campaign/<id>, /campaign/<id>/applicants, /campaign/templates : 월 4/30/무제한, 모집 인원 등급 제한 없음, 모집/신청/선정, 예약·복제·템플릿, 리뷰 제출 화면 배너.
- /ads, /admin/ads, /admin/members : 승인된 기간/금액/추가 할인, 카테고리별 3/1 광고 자리, 관리자 결제 확인과 집행·중지, 수동 권한 부여.
- /external, /admin/collection, /admin/campaigns : 기존 기능 유지.

## 구현 기준 및 제한
- 기존 데이터 테이블을 삭제하지 않고 v05_ 접두어 신규 테이블만 추가합니다. 운영 데이터 보존 여부는 실제 운영 검증 전까지 확정하지 않습니다.
- 광고는 공개 동의한 프로필을 대상으로 하며, 대기 신청도 기간별 자리를 예약합니다. 종료일은 노출 기간에서 제외합니다. 결제 확인 및 활성화는 관리자가 처리하고 실제 그로블 결제/구독 자동화는 V0.7 단계입니다. 노출/클릭은 페이지 표시 및 링크 클릭 횟수입니다.
- 포트폴리오는 원본 SNS URL과 선택적 이미지 URL을 등록하며 동영상 자체는 서버에 저장하지 않습니다.
- 신규 공고 전용관은 최근 7일, 고액 원고료 기본 필터는 10만원이며 사용자가 변경할 수 있습니다. 수집 데이터의 확인된 현금 원고료를 사용합니다. 기존 무료 검색은 제한하지 않습니다.
- 월별 모집 공고 한도는 한국 시간 월 경계에 따릅니다. 모집 인원에는 등급별 제한이 없으며 기존 INTEGER 저장 범위는 적용됩니다.
- PDF는 ReportLab의 한국어 CID 글꼴로 생성합니다. 무료 라이브러리이며 외부 유료 API를 도입하지 않습니다.
- V0.6 매칭/캠페인 심화 기능 및 V0.7 결제/통계 심화 기능은 기존 승인 일정대로 요금제 안내에서 개발 예정으로 구분합니다.
