# 환경

이슈·PR·대화 도구처럼 환경마다 다른 것을 한곳에 적는 문서입니다. 스킬과 단계 문서는 도구 이름을 직접 적지 않고 이 문서의 절을 가리킵니다. 다른 환경에서 쓰려면 이 파일만 그 환경의 내용으로 바꾸고, 절의 제목과 번호는 그대로 둡니다.

아래 순서로 따릅니다.

1. 실행자의 지침이나 프로젝트 문서가 같은 항목을 정했으면 그것을 따름
2. 정한 것이 없으면 이 문서를 따름. 받은 이슈나 PR이 이 문서의 호스트가 아닌 다른 호스트의 것이면 그 항목에는 이 문서를 적용하지 않고 3번으로 감
3. 어디에도 없는 항목은 세션에 있는 도구로 할 수 있는 범위에서 진행함. 해당 호스트를 다룰 도구가 없으면 시작하지 않고 그 사실을 알리며, 도구 이름을 추측해 호출하지 않음

이 파일의 값은 GitHub를 쓰는 환경 기준입니다.

## 1. 이슈

- **호스트**: GitHub Issues. 이슈는 번호나 URL로 받음
- **도구**: `gh` CLI

  | 하는 일 | 명령 |
  | --- | --- |
  | 읽기 | `gh issue view {번호} --json title,body,labels,state,comments` |
  | 본문 쓰기 | `gh issue edit {번호} --body-file {파일}` |
  | 댓글 | `gh issue comment {번호} --body-file {파일}` |
  | 검색 | `gh issue list --state open --search "{검색어}"` |
  | 라벨 | `gh issue edit {번호} --add-label auto-flow` |

- **라벨**: 저장소에 `auto-flow` 라벨이 없으면 `gh label create auto-flow`로 만든 뒤 붙임
- **루프가 다루는 이슈**: `auto-flow` 라벨이 붙고 담당자가 자기 자신인 열린 이슈(`gh issue list --label auto-flow --assignee @me --state open`). 누가 다룰 차례인지는 본문 첫 줄의 상태로 가림
- **담당자 확인**: `gh issue view {번호} --json assignees`의 계정에 `gh api user --jq .login`이 있는지 봄
- **본문 서식**: 마크다운. 표의 칸 안에서 줄을 나눌 때는 `<br>`을 씀

## 2. PR

- **호스트**: GitHub
- **도구**: `gh` CLI

  | 하는 일 | 명령 |
  | --- | --- |
  | 조회 | `gh pr view {번호} --json state,mergeCommit,headRefOid,baseRefName,body,comments,reviews` |
  | 코드 줄에 달린 코멘트 | `gh api repos/{owner}/{repo}/pulls/{번호}/comments` |
  | 같은 브랜치의 열린 PR | `gh pr list --head {브랜치} --state open` |
  | 만들기 | `gh pr create --base {베이스} --head {브랜치} --title "{제목}" --body-file {파일}` |
  | 본문 고치기 | `gh pr edit {번호} --body-file {파일}` |
  | 코멘트 | `gh pr comment {번호} --body-file {파일}` |
  | 코드 줄에 코멘트 | `gh api repos/{owner}/{repo}/pulls/{번호}/comments -f body=... -f commit_id={head} -f path={파일} -F line={줄} -f side=RIGHT` |
  | 코드 줄 코멘트에 답글 | `gh api repos/{owner}/{repo}/pulls/{번호}/comments/{코멘트 id}/replies -f body=...` |

- **답글을 달 수 없는 코멘트**: PR 대화에 달린 일반 코멘트에는 답글이 없음. 대상 코멘트의 링크를 첫 줄에 적은 새 코멘트로 답함
- **원본 저장소**: `upstream` 리모트가 있으면 `origin`은 개인 fork이고 PR 대상은 `upstream`임. 없으면 `origin`이 원본임
- **베이스 브랜치**: 프로젝트 문서가 정한 브랜치. 없으면 원본 저장소의 기본 브랜치(`gh repo view --json defaultBranchRef`)

## 3. 대화

- **요청 원문을 읽는 곳**: 없음. 호출할 때 받은 글이나 이슈 본문이 원문임
- **사람에게 알리는 수단**: 없음. 스킬은 미결 사항이나 사용자가 할 일을 알리려고 댓글이나 멘션을 남기지 않음. 알림은 실행자의 지침이 수단을 정했을 때만 그 수단으로 함

## 4. 관계자

"세부 담당자 정보"에 적을 사람을 찾는 곳입니다. 역할은 그 이슈가 무엇을 다루는지로 추정하고, 어느 이슈의 어느 필드에서 봤는지를 근거로 적습니다.

- **이 이슈**: 작성자와 담당자(`gh issue view {번호} --json author,assignees`)
- **요구사항 이슈, 상위 이슈, 관련 이슈**: 요청과 본문에 적힌 이슈 번호와 링크를 따라가 그 이슈의 작성자와 담당자를 봄
- **개발**: 저장소의 `CODEOWNERS`에 전체 경로(`*`)의 소유자가 있으면 그 사람
- **요청이 지목한 사람**: 요청에 역할과 함께 적힌 사람

## 5. 이슈 상태

- 스킬이 바꾸는 것은 본문 첫 줄의 상태임. 이슈를 닫거나 다시 열지 않으며, 이슈를 닫는 일은 사람이 함

## 6. 실행 확인

개발 단계가 use case를 실제로 실행할 때 쓰는 것입니다([개발](stage-resolve.md) 4절의 "use case 검증").

- **use case 검증자**: 구현 맥락을 물려받지 않은 새 컨텍스트. 실행자의 지침이 정한 수단(워커 등)을 쓰고, 정한 것이 없으면 세션의 서브에이전트 도구를 씀. 새 컨텍스트를 만들 수단이 없으면 구현한 컨텍스트가 같은 입력만으로 직접 실행하고, PR 본문의 검증 결과에 구현한 컨텍스트가 실행했다고 적음
- **브라우저 도구**: 브라우저를 띄워 화면을 조작하고 스크린샷을 파일로 남길 수 있는 도구(Playwright MCP 등). 실행자의 지침이 정한 도구를 쓰고, 정한 것이 없으면 세션에 있는 도구를 씀. use case 검증자가 쓸 수 있는 도구가 없으면 `개발(브라우저)` use case는 실행할 수 없는 것으로 다룸
- **스크린샷을 두는 곳**: `gh`에는 PR 본문에 이미지를 올리는 명령이 없음. 실행자의 지침이 정한 곳(첨부를 받는 호스트, 사내 저장소 등)에 올리고 그 링크를 PR 본문에 붙임. 정한 곳이 없으면 PR 본문에는 화면에서 본 결과를 글로 적고, 스크린샷 파일의 위치를 실행 보고에 적음
