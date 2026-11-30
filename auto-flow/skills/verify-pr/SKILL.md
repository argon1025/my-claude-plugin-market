---
name: verify-pr
description: Use when asked to verify one pull request for defects ("이 PR 검증해줘", "이 PR 코드 리뷰해줘", "수정한 커밋 재검증해줘"), or when a bot is assigned a PR to verify — pins the PR's head commit, reviews the change and the call paths it affects, and registers only proven functional defects or regressions (the input or state, expected and actual behavior, evidence) as PR comments marked with the round, finding number and commit, plus one round summary. On re-verification checks only the open findings and what the fix commits affect, and confirms or keeps each thread. Works from a PR alone; reads a linked issue for acceptance criteria but never edits the issue or changes its status. Does not post naming, style or design suggestions, fix code, approve or merge. Must run in a context that did not write the change. NOT for fixing comments (fix-pr).
---

PR 하나를 검증해 입증된 결함만 PR 코멘트로 남기고 멈춥니다. 요청받았을 때만 수행합니다. 이 세션이 그 변경을 구현했거나 고쳤다면 검증하지 않고, 다른 실행자가 검증해야 한다고 알린 뒤 멈춥니다.

1. [공통 절차](../../references/common.md)의 2절(PR에서 일하는 스킬)과 5절(PR에 적는 것)을 읽습니다. PR은 URL이나 저장소와 번호로 받습니다. 이슈 키는 없어도 되며, 1절의 담당자 확인과 차례 확인은 하지 않습니다.
2. [검증](../../references/stage-verify.md)을 수행합니다. PR이 열려 있지 않거나, 받은 대상 커밋이 PR의 head와 다르면 검증하지 않고 그 사실을 알린 뒤 멈춥니다.
3. 지적은 "이 변경 때문에 어떤 조건에서 어떤 동작이 잘못되는가"를 입증한 것만 남깁니다. 명명, 중복, 구조, 관례, 성능 제안은 코멘트로도 요약의 지적으로도 남기지 않습니다.
4. 이슈 본문과 코드는 고치지 않고, PR을 승인하거나 머지하지 않습니다.
