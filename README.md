# V0.2 배포
기존 GitHub 저장소 루트의 app.py, requirements.txt, README.md를 교체합니다. Render 기존 서비스에서 Manual Deploy → Deploy latest commit. Build: pip install -r requirements.txt / Start: gunicorn app:app.
Supabase 무료 프로젝트의 Connect 메뉴에서 Session pooler 연결 문자열을 복사하고 비밀번호를 설정한 뒤 Render Environment에 DATABASE_URL로 저장합니다. 연결 문자열에 sslmode=require를 추가합니다. 기존 SECRET_KEY는 유지합니다. DATABASE_URL 미설정 시 SQLite로 동작합니다. 기존 SQLite 데이터는 자동 이전되지 않습니다. 기존 데이터가 있다면 DB 파일을 백업한 후 이전해야 합니다.
외부 공고 수집, 마감일 및 신청자 수 집계, 결제는 후속 버전입니다. 실제 공고만 표시합니다. 나눔스퀘어는 설치된 환경에서 사용하며 미설치 시 시스템 폰트로 대체됩니다.
