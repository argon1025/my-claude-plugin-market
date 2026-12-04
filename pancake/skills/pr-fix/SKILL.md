---
name: pr-fix
description: Address existing pull request feedback as the PR author ("PR 리뷰 반영해줘", "이 코멘트 수정해줘"). Verify fixes, push them to the PR source branch, and reply to the original feedback.
---

PR 작성자로서 리뷰 피드백을 반영합니다. 대상 PR의 최신 소스와 리뷰 본문·코멘트·후속 답글을 함께 읽고, 아직 처리할 요청을 찾습니다. PR 호스트와 소스 브랜치는 [환경](../../references/environment.md)을 따릅니다.

지적한 문제나 개선 이유를 현재 코드와 요구사항에 대조합니다. 근거가 있고 PR 범위에 맞으면 기존 계약을 지키는 방법으로 수정합니다. 이미 해결됐거나 제안이 성립하지 않으면 확인한 근거로 답합니다. 사람이 결정해야 하는 항목만 사용자에게 묻고, 독립적인 수정은 계속합니다.

수정한 동작을 검증하고 커밋을 PR 소스 브랜치에 바로 push한 뒤, 원래 지적에 커밋과 검증 결과를 남깁니다. 다시 호출되면 코드와 대화에서 달라진 내용이나 빠진 답글만 처리합니다. 스레드 종료는 리뷰어에게 맡깁니다.
