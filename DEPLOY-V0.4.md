# 체험단 설계소 V0.4 통합 개발본 — 최종 검증용

## 상태
- 이전 검증: 5개 플랫폼 실시간 추출 확인, 기존 자동 테스트 48개 통과.
- 이번 검증: 46개 로컬 테스트 통과, 65개 전체 테스트 수집 확인, 16개 Jinja 템플릿 구문 확인.
- 클라우드리뷰: 사용자 제공 진단 로그의 상세 공고 12건을 재추출하고 임시 SQLite에 저장 및 재저장 검증. 실제 외부 사이트 재접속은 미검증.
- 신규 웹서비스 테스트 포함 19개는 이 환경에서 Flask 미설치로 실행하지 못함. GitHub Actions에서 전체 테스트를 SQLite와 테스트 PostgreSQL로 실행.
- 레뷰: 공고 링크 미확보. 서울오빠: HTTP 403. 포포몬·리뷰플레이스: 공개 자동 수집 접근 제한. 제한을 우회하지 않음. 해당 플랫폼의 정상 수집은 미완료.

## 1. 검증 브랜치 적용
1. 기존 v04-validation 브랜치의 루트로 이동.
2. ZIP 압축 해제 후 루트의 Python 파일 7개와 tests 폴더를 경로 그대로 업로드/교체. `tests/fixtures/cloudreview_headers.json` 포함 확인. 기존 requirements.txt 및 DB 설정은 유지.
3. `.github/workflows/diagnostic.yml`의 기존 내용을 ZIP의 같은 경로 파일 내용 전체로 교체하고 Commit. 숨김 폴더는 마지막에 별도 처리. 기존 `collect.yml`과 `test.yml`은 유지.
4. Actions > V0.4 read-only collection diagnostics의 최신 실행 결과 확인. Artifact `collection-diagnostics` 다운로드. 실제 외부 사이트에서는 클라우드리뷰만 접근하고, DB 저장은 임시 SQLite에만 수행한다. PostgreSQL 테스트는 Actions 내부 임시 서비스에 실행된다. 운영 DB 비밀값을 지정하지 않는다.

## 2. 정상 검증 기준
- `test-results.log`, `postgres-test-results.log`: 각 65개 테스트 통과.
- `collection-diagnostics.json`: 클라우드리뷰 `valid_rows` > 0, `test_storage.status` = `passed`, `stored` = `valid_rows`, `first_new` = `stored`, `repeat_updated` = `stored`, `existing_data_preserved` = true.
- 위 조건을 만족하지 않으면 운영 배포하지 않고 오류 로그 확인. 접근 제한 4개는 별도 미완료로 기록.

## 3. 검증 이후 운영 적용
- 결과 확인 후 승인된 경우에만 v04-validation 브랜치를 main에 병합. Render에서 Manual Deploy > Deploy latest commit 실행. 기존 운영 DB 연결 및 환경 변수 유지. 신규 테이블/인덱스는 앱 시작 시 추가되며 기존 공고/회원 삭제 없음.
- 운영 수집 검증은 main 브랜치의 `External campaign collection` 워크플로에서 플랫폼을 선택하여 실행. 검증 브랜치에서 운영 수집 실행 금지. 실제 운영 DB 저장 여부 확인 후 배포 완료 처리.
- 홈페이지 `/external`: 복수 키워드 검색, 유형/채널/지역/플랫폼 필터, 마감/원고료/경쟁률 정렬, 관심 공고 저장 및 종료된 관심 공고 조회.
- `/admin/collection`: 플랫폼별 수집 진단, 신규/갱신 통계. `/admin/campaigns`: 데이터 미확인 필터, 숨김/복원. 실제 홈페이지 정상 작동 및 기존 데이터 보존 확인.

## 다음 개발 단계
V0.4 통합본 검증 및 운영 적용 완료 후 V0.5 리뷰어·광고주 서비스 완성. 모든 플랫폼 정상 수집이 확인된 것으로 처리하지 않음.
