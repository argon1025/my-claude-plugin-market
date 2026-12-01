---
name: resolve-issue
description: Use when asked to implement an already planned issue ("이 이슈 구현해줘", "이 이슈 개발 진행해줘"), or when a bot owns development — works only on issues whose status line is 검토완료, checks whether the approved plan can be implemented against current code and preceding work, then takes the next row of the progress table in order (one row at a time, across repos), implements it, runs its tests, has a subagent with no implementation context run the row's use cases against the running app or server, opens the PR without asking once they pass and records the row's status. Asks the user to run steps only a person can do. Sends the issue back to 검토중 with a new open question when the plan no longer fits, and moves it to 개발완료 once every repository row has its PR and no repository row waits on a person — trailing user steps are reported, not awaited. NOT for planning (plan-issue), verifying a PR (verify-pr) or handling PR comments (fix-pr).
---

상태가 검토완료인 이슈 하나를 "진행" 표의 순서대로 개발하고 멈춥니다. 여러 레포에 걸친 이슈도 이 스킬 하나가 차례로 맡습니다.

1. [공통 절차](../../references/common.md)를 읽고 1절(시작)을 수행합니다. 상태가 검토완료가 아니면 아무것도 고치지 않고 알린 뒤 멈춥니다.
2. [개발](../../references/stage-resolve.md)을 수행합니다. 이번에 진행할 행을 고르고, 현재 코드와 선행 작업 결과에서 확정된 요구를 충족할 수 있는지 확인한 뒤 구현합니다. 테스트와, 구현 맥락이 없는 서브에이전트가 요구사항만 보고 실행하는 use case 검증을 통과해야 PR을 올립니다. 한 행이 끝나면 다음 행으로 이어 갑니다.
3. 계획을 바꿔야 풀리는 문제를 만나면 스스로 계획을 고치지 않고, 미결 사항에 행을 더해 상태를 검토중으로 바꾼 뒤 멈춥니다.
4. 시작 조건이나 사용자의 실행을 기다려야 하면 기다리는 것을 알리고 멈춥니다. 레포 행이 모두 끝나고 그보다 앞의 사용자 행이 끝나면 상태를 개발완료로 바꾸고, 남은 후속 사용자 행은 실행 보고에 적습니다. PR의 검증과 코멘트 반영은 하지 않습니다.
