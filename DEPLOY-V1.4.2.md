# V1.4.2 디자인 완성도 개선
기준: V1.4.1 적용 완료된 main. v142-validation 브랜치에 ZIP 내부 파일을 경로대로 덮어쓰고 Actions 통과 후 main 병합 및 Render 배포.
- 커뮤니티 공개/회원 메인: 8개 게시판 SVG 아이콘, 파스텔 색상, 설명, 4열/2열 반응형 카드, 브랜드 히어로, 회원 통계, 빈 게시판 안내. 공개 소개는 글 접근 권한을 변경하지 않음.
- 공통 레이아웃: 타이포그래피, 색상, 카드, 폼, 테이블, 포커스, 여백, 반응형. 광고주 센터 A안 44px 및 기존 팝업/푸터/ADMIN 정렬 유지.
- 리뷰어/광고주 목록 카드 및 빈 화면, 공지/알림 빈 화면, 최근/추천 공고 빈 화면, 외부 검색 빈 화면 개선. 기존 이미지/결제/DB/권한 처리 유지. 아이콘은 자체 SVG 또는 브랜드 심볼이며 외부 리소스 불필요.
- 로컬 회귀 373개(신규 4개 포함) 통과. Chromium 실제 Jinja 템플릿 4종 x 3개 뷰포트 12회 통과. 전체 개별 기능 페이지를 브라우저에서 검사한 것은 아님. Flask 설치 불가 환경으로 실제 요청 테스트 및 PostgreSQL 검증은 미실행. CI에서 기존 웹 요청 검증 필요.
- scripts/v142_layout_check.py는 로컬 브라우저 검증용(Playwright 및 /usr/bin/chromium 필요). 운영 실행 의존성은 변경하지 않음.
- 환경변수/DB 마이그레이션/결제 설정 변경 없음.
- 배포 후 /community (비회원/리뷰어), /advertiser, /reviewers, /external, /plans, /notifications, /notices, /external/recent, /external/recommended 및 공통 레이아웃 확인.
