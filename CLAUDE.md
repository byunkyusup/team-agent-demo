# CLAUDE.md — 팀 규칙 (Agent Teams)

이 디렉터리에서 소환된 모든 팀원이 자동으로 읽는 규칙이다.

## 언어
사용자 대상 설명·요약은 한국어로 한다.

## 6역할 명부 (온디맨드 소환)

| 역할 | 소싱 subagent | 소환 시점 |
|------|---------------|-----------|
| 팀장(Lead) | 메인 세션 | 항상 (spawn 안 함) |
| 기획자(Planner) | planner | 설계·분해 |
| 개발자(Developer) | general-purpose | 구현 |
| 리뷰어(Reviewer) | code-reviewer | 검토 |
| 테스터(Tester) | tdd-guide | 테스트 |
| 문서/배포(Docs) | doc-updater | 문서·PR |

## 파일 영역 소유 (충돌 방지)
- 개발자 → `src/` 만 쓰기
- 테스터 → `tests/` 만 쓰기
- 리뷰어·문서 → `reports/` 만 쓰기
- 그 외 모든 경로는 전원 읽기 전용
- 타 팀원 영역이 필요하면 직접 수정하지 말고 메일박스로 요청

## 완료 기준 (검증 가능해야 함)
- 모호한 기준 금지. 예: "`tests/` 전부 pass", "`reports/review.md`에 pass/fail 명시"

## 수신자 명시
- 완료 시 누구에게 무엇을 보낼지 지정. 예: "완료 시 리뷰어에게 'dev complete' + 변경 파일 목록"

## 온디맨드 소환 + 비용 규칙
- 리드는 과제 분석 후 꼭 필요한 팀원만 소환
- 끝난 팀원은 즉시 종료
- 단순·반복 작업은 팀 대신 단일 세션 subagent로
- 모델 티어: 리드=Opus, 일반=Sonnet, 단순=Haiku
