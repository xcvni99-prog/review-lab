# HANDOFF.md — 최신 작업 인수인계

갱신일 2026-12-16 KST. 대상 review-lab. 작성 기준: 기존 승인 대화, V1.4.3까지 배포 안내/정책 소스, 사용자 전달 Codex 최종 보고. 이 문서 작성 자체는 서비스 코드 변경 또는 테스트 재실행이 아니다.

## 1. 최신 상태
- 최신 전달 개발 버전 V1.4.3 디자인 정밀 개선. PC에 GitHub 저장소 두 개 복제 완료; 현재 review-lab 폴더가 Cursor에 열려 있다. 실제 운영 커밋은 미확인.
- review-lab: C:\Projects\review-lab, origin https://github.com/xcvni99-prog/review-lab.git, main 추적 origin/main. keyword-lab의 확인된 올바른 원격은 https://github.com/xcvni99-prog/keyword-lab.git (과거 계정명 끝 g 누락 주소 사용 금지). 두 프로젝트는 분리.
- Codex 공식 확장 openai.chatgpt 설치, Windows 초기 설정 및 터미널 실행 확인. 웹 ChatGPT의 대화가 Codex에 자동 공유되는 것은 아님. 문서 7종으로 개발 맥락 전달.
- Python 3.12.10, .venv, Flask 3.1.3, gunicorn 23.0.0, psycopg/psycopg-binary 3.3.10, reportlab 4.5.1, pytest 9.2.0, Ruff 0.17.7. 가상환경 직접 실행. 기존 requirements.txt 미변경.

## 2. 최신 PC 테스트 기준 (Codex 보고 결과)
| 검증 | 결과 |
|---|---|
| SQLite 전체 회귀 | 483 passed in 238.89s (0:03:58), 종료 0 |
| 실패/오류/스킵 | 각각 0 |
| 테스트 파일/함수 정의 | 36개/199개(파라미터화 등으로 실행 수 483개) |
| Python 문법 | Git 관리 74개, compile=0 |
| Ruff | 74개, F821,F822,F823,E9, All checks passed! |
| pip check | No broken requirements found. |
| PostgreSQL | 독립 테스트 DB 미확보로 미실행 |
| 브라우저/운영 로그인/SMTP/실결제 | 이번 PC 검증에서 미실행 |

독립 임시 소스 복사본, 운영 DATABASE_URL/TEST_POSTGRES_URL 제거, 테스트 SECRET_KEY, 임시 SQLite, 외부 네트워크/DNS/프로세스/PG 드라이버/외부 SQLite 경로 차단 사용. 초기 fixture JSON 누락으로 수집 오류 발생; 기존 JSON을 복사 대상에 포함해 원본 코드 수정 없이 전체 재실행 성공. 운영 DB 접근 없음.

## 3. 작업 종료 Git 상태(문서 추가 전)
```text
## main...origin/main
?? .gitignore
```
.gitignore 로컬 신규 생성, .venv 및 캐시/비밀/DB/로그 제외 확인. 기존 서비스·테스트·CI·requirements 변경 없음. Commit/Push/배포 없음. 현재 이 지침 ZIP을 풀면 7개 Markdown 파일이 추가된다. 기존 파일이 동일 이름으로 있다면 덮어쓰기 전 비교한다. 실제 현재 상태는 git status로 재확인.

## 4. 다음 Codex 지시
1. AGENTS.md 및 관련 6개 문서를 읽고 실제 프로젝트 파일·테스트·HEAD와 비교한다. 확인되지 않은 기능/정책 불일치만 보고한다. 문서를 임의 변경하지 않는다.
2. .gitignore와 문서 7종 외에 기존 소스 변경이 없는지 확인한다. 비밀값이나 로컬 DB/venv를 출력하거나 staging하지 않는다.
3. 사용자 승인 시 문서/환경 설정 전용 검증 브랜치에서 해당 8개 파일만 커밋 및 push. main 병합 및 배포는 별도 승인. 사용자 승인이 없으면 로컬 상태 유지.
4. 다음 기능 개발 요청 시 기존 정책과 범위를 확인하고 실제 코드 수정부터 진행한다. 새 버전은 사용자 승인으로 정한다. 483개 기준 테스트를 안전한 독립 환경에서 재현하고 신규 테스트 추가.
5. 키워드 설계소 개발 환경 및 지침은 별도 프로젝트 단계에서 구성. review-lab 문서를 그대로 복사하지 않는다.

## 5. 남은 업무
ROADMAP.md 참고. 특히 상세 회원 활동 타임라인 및 관리자 통계 일부, PostgreSQL, 개별 화면 브라우저, 실SMTP/결제, 법적 전문은 검증 또는 구현 상태를 완료로 바꾸지 않는다. V1.4.3 이전 일부 테스트는 Flask 부재로 제한됐으나 현재 로컬 Flask는 설치됨. 새로운 환경 오류 발생 시 실제 오류를 확인하고 해결/대체 방법을 적용한다.
