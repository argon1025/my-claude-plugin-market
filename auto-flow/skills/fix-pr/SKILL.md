---
name: fix-pr
description: Use when asked to handle specific comments on one pull request ("이 지적들 수정해줘", "이 PR의 리뷰어 코멘트 반영해줘" with the comments named), or when a bot is assigned comments to fix — handles only the comments it was given (verification findings or a person's review comments), reconstructs why the PR was built that way from the PR body and the linked issue, judges each comment against the code, then fixes it on the PR's source branch or declines with a reason, and replies in each thread. Checks the remote head before pushing and never force-pushes. When a comment needs the plan, the acceptance criteria or a value exchanged between repos to change, it does not fix the code or edit the issue and reports instead. Does not pick up other comments, re-verify, approve or merge. NOT for finding defects (verify-pr).
---

PR 하나에서 지정받은 코멘트만 검토해 고치거나, 고치지 않는 이유를 답하고 멈춥니다.

1. [공통 절차](../../references/common.md)의 2절(PR에서 일하는 스킬)과 5절(PR에 적는 것)을 읽습니다. PR과 처리할 코멘트를 받아야 시작합니다. 코멘트를 지정받지 않았으면 PR의 코멘트를 스스로 고르지 않고 어느 코멘트인지 묻습니다. 이슈 키는 없어도 되며, 1절의 담당자 확인과 차례 확인은 하지 않습니다.
2. [PR 수정](../../references/stage-pr-fix.md)을 수행합니다. 의견을 그대로 따르지 않습니다. PR 본문과 이슈에서 이전 맥락을 파악하고, 코드로 확인해 받아들일지 정한 뒤 그 코멘트에 답합니다.
3. 고친 것은 같은 소스 브랜치에 push합니다. push하기 전에 원격의 head가 시작할 때와 같은지 확인하고, 달라졌으면 push하지 않고 알린 뒤 멈춥니다.
4. 이슈 본문과 상태는 고치지 않습니다. 계획이나 레포 사이에 주고받는 값을 바꿔야 풀리는 코멘트는 고치지 않고 그 스레드와 실행 보고에 알립니다. PR을 승인하거나 머지하지 않습니다.
