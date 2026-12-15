# pancake

GitHub 이슈 검토부터 PR 리뷰 반영까지 필요한 단계만 골라 실행할 수 있습니다.

| 스킬 | 작업 |
| --- | --- |
| [pre-review](skills/pre-review/SKILL.md) | 요구사항과 담당자에게 물어볼 내용을 정리해 [이슈 본문](references/issue-template.md)을 다시 씁니다. |
| [recipe](skills/recipe/SKILL.md) | 구현 순서와 테스트 계획을 승인받고 저장소별로 [plan.md](references/plan-template.md)를 작성합니다. |
| [cook](skills/cook/SKILL.md) | 계획이나 요청에 따라 구현하고 테스트한 뒤 로컬에 커밋합니다. |
| [pr-create](skills/pr-create/SKILL.md) | 작업 브랜치를 push해 [PR](references/pr-template.md)을 열거나, 이미 열린 PR의 링크를 안내합니다. |
| [pr-review](skills/pr-review/SKILL.md) | 변경으로 새로 생기거나 악화된 버그를 [리뷰 코멘트](references/review-comment.md)로 남깁니다. |
| [pr-fix](skills/pr-fix/SKILL.md) | 리뷰를 반영해 검증한 커밋을 push하고 해당 코멘트에 답합니다. |

## 설계 원칙

- 스킬을 다시 실행하면 최신 코드와 요청을 기준으로 남은 작업을 확인합니다.
- 구현 계획을 세울 때는 코드와 테스트로 판단하기 어려운 사항만 하나씩 묻습니다.
- 이슈·PR 관리 도구와 계획 파일 경로는 [환경 설정](references/environment.md)에서 지정합니다.

## 모의 PR 테스트

- [PR 리뷰](../tests/pr_review_eval/results.md) — PR 4건에서 재구매 차단, 내보내기 필터 누락, 배정량 오류를 찾았습니다.
- **리뷰 반영** — 리뷰 9건을 처리한 뒤 재실행해도 커밋과 답글이 중복되지 않았습니다.
