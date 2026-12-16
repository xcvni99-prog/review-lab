# PROJECT_STATUS.md — 체험단 설계소 개발 현황

기준일 2026-12-16 KST. 최신 전달 패치 V1.4.3. 실제 현재 main/운영 배포 커밋은 작업 시작 시 확인한다. 2026-12-16 Codex PC 보고에서 V1.4.3 테스트 파일 존재와 main/origin/main 상태 및 SQLite 483건 통과 확인. 이는 운영 배포 또는 PostgreSQL 검증 증명이 아니다.

## 1. 서비스 및 기술 구조
- 서비스 https://review-lab.onrender.com/ / GitHub https://github.com/xcvni99-prog/review-lab / 로컬 C:\Projects\review-lab.
- 리뷰어 유입 → 무료 커뮤니티/공고 탐색 → 리뷰어 활동 증가 → 광고주 유입 → 유료 구독·홍보 광고. 거래 수수료 0%, 원고료 직접 지급.
- Flask `app.py`, 기존 모듈형 v05~v143 계열, Python, SQLite(로컬)/Supabase PostgreSQL(운영), Render gunicorn app:app, GitHub Actions collect.yml/diagnostic.yml/test.yml. 기존 경로 및 실제 파일을 확인 후 변경.
- 운영 수집은 기존 스케줄과 설정 유지. 공개 접근 가능한 외부 공고만 수집; 미확인 마감·원고료·인원·경쟁률을 추정하지 않는다. 접근 제한 플랫폼 우회 금지. 현재 플랫폼별 수집 성공 여부는 실제 관리자 진단에서 확인.

## 2. 요금제 및 권한 (승인 고정)
| 월 구독 | FREE | PRO | PREMIUM |
|---|---:|---:|---:|
| 리뷰어 | 0원 | 8,900원 | 10,900원 |
| 광고주 | 0원 | 9,900원 | 11,900원 |

기본 한도는 v05_policy.py 및 관련 서버 검증이 기준이다. 아래 값은 승인 카탈로그에서 확인한 값이며 이후 승인 기능(예: 무료 커뮤니티, 저장 검색 20개, V1.3.1 추천)은 독립 기능으로 유지한다.
| 항목 | FREE | PRO | PREMIUM |
|---|---:|---:|---:|
| 리뷰어 포트폴리오 | 3 | 20 | 무제한 |
| 광고주 월 공고 등록 | 4 | 30 | 무제한 |
| 광고주 공고 템플릿 | 0 | 5 | 무제한 |
| 광고주 브랜드 | 1 | 5 | 무제한 |
| 리뷰어 월 직접 협업 제안 | 0 | 30 | 무제한 |
| 광고주 월 직접 협업 제안 | 5 | 100 | 500 |
| 저장 검색 조건(공통) | 20 | 20 | 20 |
| 리뷰어 커뮤니티 | 전체 | 전체 | 전체 |

월 경계 KST. 공고당 모집 인원 등급 제한 없음. 미디어킷 PRO 기본/PREMIUM 고급, PDF PREMIUM; 광고주 타인 포트폴리오 열람 PRO 이상. 기존 세부 혜택은 v05_policy.py, 관련 v06/v07 정책 및 /plans, /guide 일치 확인. 등급 하향 시 기존 데이터 보존. 운영자 계정은 기존 관리자 인증 후 ADMIN / PREMIUM 무료 권한, 광고주 역할 유지. 관리자 회원 등급 부여 FREE/PRO/PREMIUM 가능; 유료 구독 원장 별도, 활성 유료 기간의 혜택 유지. 관리자 권한 생성은 별도 승인 사항.

## 3. 그로블 결제 및 광고 (변경 금지)
구독 4개: 리뷰어 PRO CkgkEY, PREMIUM LAr6JS; 광고주 PRO BEyLKG, PREMIUM kWBMFx. 광고 21개 포함 총 25개. 아래는 가격(원)/상품 ID.
| 대상·기간 | FREE | PRO | PREMIUM |
|---|---|---|---|
| 리뷰어 5일 | 25000 ztWead | 24300 tid2Uh | 23800 f42Hge |
| 리뷰어 7일 | 33000 MRJ5ub | 32000 U8snxn | 31400 pxHT39 |
| 리뷰어 14일 | 63000 R56izG | 61100 FvK5YD | 59900 daFhsY |
| 리뷰어 30일 | 129000 yTXGZ7 | 125100 gBQvTv | 122600 x79VcK |
| 광고주 7일 | 42000 ejzkiv | 40700 vsVgHN | 39900 kWBfFx |
| 광고주 14일 | 79000 YHDqAz | 76600 R56GzG | 75100 hrN7ft |
| 광고주 30일 | 159000 Sgjpy5 | 154200 aUvVpJ | 151100 uzkEdR |

결제 링크 https://www.groble.im/payment/<상품ID> + 서버 발급 ref. PRO 3%, PREMIUM 5% 할인, 100원 단위 반올림. 기간·분야별 리뷰어 3자리, 광고주 1자리. 대기 신청 포함 자리 예약, 종료일 제외, 동시 예약/중복 결제 검증. 공개 프로필 필수. 광고주 업종 회원정보에서 자동 적용(기존 12개 분야), 클라이언트 임의 변경 차단. 리뷰어는 /reviewers, 광고주는 /advertiser 및 홈 해당 분야에서 활성 광고 표시. 광고 카드 HTTPS 이미지 URL 및 소개 최대 180자; 이미지 없으면 포트폴리오 또는 브랜드 심볼. 노출·클릭 집계 유지; 미리보기 차감/결제 없음.

공유 웹훅: https://keyword-lab.onrender.com/api/webhooks/groble → 키워드 설계소 서명 검증 → 등록 체험단 상품 원문 전달 → 체험단 동일 시크릿 재검증. `payment_catalog.py`, `payment_bridge.py`, v07 관련 모듈 및 기존 브리지 보존. 주문 ref/sellerReference, 금액/상품/회원/기간/정원, 이벤트 중복 검증. 완료 페이지 이동만으로 권한 부여 금지. 해지 요청과 실제 종료, 회차 환불 구분; 광고 전액 환불 시 노출 중단; 예외는 관리자 확인. 자동 환불 API/정산 대행 없음. `GROBLE_PAYMENTS_ENABLED` 기존 설정 유지. 이전 사용자 확인 probe_ok, payments_enabled:true; 실제 구매/갱신/환불은 미검증. 진단 /api/admin/review-payment-probe (키워드 관리자). 비밀값 기록 금지.

## 4. 기능 및 확인 경로
| 영역 | 구현 보고 및 확인 경로 |
|---|---|
| 홈/외부 공고 | /, /external: 실제 모집 통계, 체험 형태 방문형·배송형·기자단·구매평·구매형·페이백, 전국 시도/시군구, 채널 릴스·블로그+클립, 상세 필터/정렬, 관심 공고, 저장 검색 20개 |
| 계정 | /login, /register, /account, /forgot-password: 세로형 브랜드 로그인, 비밀번호 보기, 선택적 이메일 기억(비밀번호 저장 금지), 로그인 후 홈/4초 인사, 닉네임·휴대폰(선택/비공개), 광고주 업체명·업종, 일회용 30분 재설정 토큰/세션 무효화; SMTP 실발송 미검증 |
| 리뷰어/광고주 | /reviewers, /advertiser, /profile, /portfolio, /mediakit: 공개 프로필, SNS, 관심 리뷰어, 포트폴리오 및 미디어킷 등급별 기능 |
| 공고/협업 | /campaign/manage, /campaign/new, /collaboration, /collaboration/offers, /collaboration/jobs, /collaboration/calendar: 등록·신청·선정·제안·콘텐츠 제출/검토/평가·일정·템플릿·재협업; 소유권/한도 유지 |
| 대시보드/성과 | /dashboard, /performance, /reports: 활동 통계, 협업 상태, 원고료 수령 기록(송금 증명 아님), 유형별 프로필 완성도 6항목; 휴대폰/사진 제외 |
| 결제/광고 | /plans, /billing, /ads, /ads/creative, /ads/preview: 기존 25개 상품, 등급별 가격, 스마트폰 미리보기, 홍보 카드 |
| 추천/기록 | /external/recommended, /external/recent: 조건 기반 추천 및 이유, 회원별 최근 50개 기록/삭제; 비회원 기록 없음, 종료/숨김 제외 |
| 운영 콘텐츠 | /notifications, /notices, /admin/content: 내부 알림·읽음 처리, 공지·홈 배너 등록/수정/삭제/공개/고정, 홈 공개 배너 최대5·공지 최대3; 웰컴 팝업 세션당 1회/7일 숨김 |
| 지원 | /guide, /terms, /privacy, /refund-policy, /support: 안내 및 본인 문의/답변; 관리자 /admin/support |
| 관리자 | /admin/members, /admin/collection, /admin/campaigns, /admin/ads, /admin/billing, /admin/payment-events, /admin/operations, /admin/community: 권한·공고·수집·광고·결제·운영·커뮤니티 관리 |

알림은 내부 조회형. 관심 공고 D-3~오늘, 제출 기한 3일 이내, 구독 종료 7일 이내 등 기존 조건 유지; 외부 푸시/문자/유료 발송 없음. 비밀번호 재설정용 SMTP만 기존 설정 사용.

## 5. 리뷰어 커뮤니티 V1.4.0 승인 정책
- /community, /community/new, /community/activity, /admin/community. 광고주 센터 바로 아래 메뉴. 모든 리뷰어 등급 무료, 비회원/광고주는 소개 화면만; 게시글 접근도 서버에서 제한. ADMIN은 역할과 별개 운영 권한.
- 8개 게시판: 자유게시판, 서이추 품앗이, SNS 품앗이, 체험단 정보 공유, 블로그·SNS 운영 팁, 질문과 답변, 활동 인증·성과 공유, 가입 인사. 공지 별도.
- 승인 범위: 게시글 CRUD/임시저장/태그/HTTPS 이미지·링크, 댓글/대댓글, 좋아요/스크랩, 링크 공유, 검색·정렬·페이지네이션, 인기글, 신고/차단, 답변 채택, 내 활동. 실제 세부 구현 여부는 코드와 요청 테스트로 확인.
- 품앗이 플랫폼: 블로그·인스타그램·클립·유튜브·틱톡·스레드·기타. 인원 5/10/20/30/50/무제한, 기간 1/3/7/14일 또는 직접 지정, 즉시/승인 참여, 종료 및 재모집, 본인/중복/초과 참여 방지. 외부 SNS 자발적 교류와 양측 직접 확인만; 자동 팔로우/좋아요/인증 조작 금지.
- 배지 8종 승인 기준: 첫걸음(첫 글), 첫 소통(첫 댓글), 함께 성장(첫 완료), 소통왕(유효 댓글50), 정보 나눔(정보/팁 글10), 인기 리뷰어(받은 좋아요100), 품앗이 메이트(완료30), 꾸준한 리뷰어(서로 다른 30일 활동). 현금성 혜택 없음.
- 관리자: 게시글/댓글 숨김·복원·삭제, 신고 처리, 모집 강제 마감, 활동 제한 1/3/7/30일 또는 무기한/해제, 게시판 활성/순서, 공지, 관리 이력, 운영 통계. 세부 활동 타임라인 및 운영 통계 일부는 전달본에서 미완료 명시.
- 커뮤니티 알림은 기존 알림센터 사용: 댓글/답글, 참여/승인/완료/마감, 채택, 배지, 공지. 사용자별 격리 및 중복 방지.

## 6. 현재 검증 상태
Codex PC 최종 보고(2026-12-16): SQLite 483/483, 238.89초, 실패·오류·건너뜀 0; Python 74개 문법 및 CI 기준 Ruff 통과, pip check 정상. 서비스 코드 변경 없음, 신규 .gitignore만 미추적. PostgreSQL/실제 브라우저/운영 연동 미검증. 이전 V1.4.3 Chromium은 템플릿 20조합 검사이며 전체 운영 페이지 검증이 아니다. 상세 인수인계는 HANDOFF.md 참조.
