# V0.2 배포
기존 GitHub 저장소 루트의 app.py, requirements.txt, README.md를 교체합니다. Render 기존 서비스에서 Manual Deploy → Deploy latest commit. Build: pip install -r requirements.txt / Start: gunicorn app:app.
Supabase 무료 프로젝트의 Connect 메뉴에서 Session pooler 연결 문자열을 복사하고 비밀번호를 설정한 뒤 Render Environment에 DATABASE_URL로 저장합니다. 연결 문자열에 sslmode=require를 추가합니다. 기존 SECRET_KEY는 유지합니다. DATABASE_URL 미설정 시 SQLite로 동작합니다. 기존 SQLite 데이터는 자동 이전되지 않습니다. 기존 데이터가 있다면 DB 파일을 백업한 후 이전해야 합니다.
외부 공고 수집, 마감일 및 신청자 수 집계, 결제는 후속 버전입니다. 실제 공고만 표시합니다. 나눔스퀘어는 설치된 환경에서 사용하며 미설치 시 시스템 폰트로 대체됩니다.

## V0.3
기존 파일을 덮어쓰고 collector.py 및 .github/workflows/collect.yml을 추가합니다. GitHub Settings > Secrets and variables > Actions > New repository secret에 Render와 동일한 DATABASE_URL을 등록합니다. Actions > External campaign collection > Run workflow로 최초 실행합니다. 이후 매일 한국시간 04:17 예정입니다. 무료 Actions 할당량 안에서 사용하세요.
외부 체험단 메뉴에서 결과와 플랫폼별 수집 상태를 확인합니다. 현재 수집기는 공개 JSON-LD Event 중 제목에 체험단/기자단/리뷰어 모집이 명시되고 원본 링크와 종료일이 있는 경우만 지원합니다. 플랫폼별 실제 HTML/API 어댑터는 아직 구현하지 않았으며 실사이트 수집 성공은 검증되지 않았습니다. robots.txt 조회 실패 또는 차단 시 수집하지 않습니다. 원고료, 신청 인원, 경쟁률은 수집하지 않습니다. 기존 자체 공고와 별도 테이블을 사용합니다.
