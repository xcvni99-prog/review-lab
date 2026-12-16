# V1.2 적용 안내
V1.1.2 main 기준 수정 파일을 검증 브랜치 v12-validation에 업로드하고 기존 Actions를 통과한 뒤 main 병합 및 Render 배포. 기존 결제 설정은 변경하지 않습니다.
신규 계정 정보, 재설정 토큰, 세션 버전 테이블은 시작 시 자동 생성합니다. 휴대폰은 선택 입력이며 공개 프로필에 노출하지 않습니다. 기존 광고주는 회원정보에서 업체명/업종을 등록해야 신규 광고 신청이 가능합니다. 기존 광고 신청 기록은 유지합니다. 업종은 기존 광고 정원 분류 12개를 재사용합니다.
비밀번호 재설정 메일 발송에는 review-lab Render의 SMTP_USER, SMTP_PASSWORD(메일 앱 비밀번호), 선택 SMTP_HOST(기본 smtp.gmail.com), SMTP_PORT(기본 465)가 필요합니다. 실제 SMTP 발송 검증 전에는 비밀번호 찾기 동작을 완료로 간주하지 않습니다. 시크릿은 ZIP에 포함하지 않습니다.
검증 위치: /, /external, /login, /register, /account, /forgot-password, /guide, /ads. 이메일 재설정은 테스트 계정으로 요청하고 30분 내 링크에서 변경, 기존 로그인 세션 무효화 확인.
로컬 Python 문법 및 SQLite/Jinja 테스트는 수행. Flask 요청, PostgreSQL, 운영 SMTP, 실제 결제, 브라우저 화면은 미검증. 기존 자동 검증 워크플로 유지.
