# pancake-pre-review-run-review 작업 기록

- `constraint` pancake의 스킬 문서와 템플릿에는 본문 내용의 종류마다(옛 질문 행, 확인 절차, 검토 기준 아래의 서술 등) 처리 규칙을 두지 않고, `pancake/README.md`의 설계 원칙에서 나오는 판단 기준으로 적음. 종류별 세부 기준은 유지할 수 없다는 것이 사용자의 판단이며, 실행 결과의 어긋남을 고칠 때도 종류별 규칙을 더하기 전에 원칙 하나로 묶이는지를 먼저 봄
  - source: 사용자 확인 2026-12-02
- `why` pancake의 사전검토는 기존 본문과 댓글에 남은 사람의 결정 가운데 요구를 정한 것만 가져오고, 설정 값을 둘 위치처럼 개발 세부를 정한 것은 옮기지 않음. 설계 원칙의 "단계의 범위"에 따라 개발 세부는 개발 단계에서 다시 정하며, 이미 답한 것을 다시 묻지 않으려고 사람의 결정을 모두 가져오는 안은 버림
  - source: 사용자 확인 2026-12-02
- `constraint` 개인 마켓의 `main` 체크아웃에는 다른 세션의 커밋 전 변경이 있을 수 있어, 이 저장소의 작업은 `my-claude-plugin-market-{이름}` 형태의 별도 작업 트리에서 진행함. 사내 마켓도 `onestore-devcenter-claude-plugin-marketplace-{이름}` 작업 트리를 씀
  - evidence: `git worktree list`, 2026-12-02 `main` 작업 트리의 `pancake/README.md` 커밋 전 변경
