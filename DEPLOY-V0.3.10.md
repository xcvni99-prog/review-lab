# V0.3.10 안정화 1차 검증 후보 (완료 아님)
기준: V0.3.8.1 app.py, V0.3.9 collector.py. collector.py는 변경하지 않음.
1. Render Settings > Auto-Deploy를 Off로 설정하여 테스트 전 배포 방지.
2. app.py, tests/test_app.py, tests/test_collector.py, .github/workflows/test.yml을 동일 경로에 업로드. 기존 collect.yml, requirements.txt, 환경변수 유지.
3. GitHub Actions > Review Lab tests에서 해당 커밋의 테스트 성공 여부 확인. 실패 시 배포 금지.
4. 모든 테스트 성공 후 Render Manual Deploy에서 테스트한 커밋 배포. 최신 커밋이 동일한지 확인.
5. 홈페이지 관리자 메뉴, 공고 관리 및 외부 체험단 확인. 기존 정상 커밋은 Render 배포 이력에서 복구 가능.
로컬: python -m pytest -q tests/test_collector.py 6개 통과. 전체 23개 수집 확인. Flask 설치 불가로 웹 테스트 17개 미실행. CI PostgreSQL은 별도 임시 DB이며 운영 비밀값을 사용하지 않음. 브라우저 테스트 및 실서비스 검증 미완료. V0.3.11 진행 금지.
