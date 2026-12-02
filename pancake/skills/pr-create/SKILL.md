---
name: pr-create
description: Publish a pull request for a work branch when asked ("PR 올려줘", "PR 생성"), or return the matching open PR. Uses the committed diff and available verification results. Works without a plan or issue.
---

요청받은 변경을 PR로 올리고 링크를 돌려줍니다. 리뷰어가 이 대화를 보지 않고도 변경 이유와 영향을 판단할 수 있도록 [PR 템플릿](../../references/pr-template.md)에 맞춰 씁니다. 이슈를 조회하고 PR을 게시할 곳은 [환경](../../references/environment.md)을 따릅니다.

## 게시 대상

- 병합 대상은 원본 저장소입니다. 베이스는 사용자 지정, 프로젝트 규칙, 원본의 `develop`, 원본의 기본 브랜치 순으로 정합니다.
- 같은 소스 저장소·브랜치에서 같은 대상으로 열린 PR이 있으면 그 링크를 안내합니다.
- 새 PR을 올릴 때 작업 폴더에 미커밋 변경이 있으면 새 파일을 포함한 목록을 보여주고, 현재 커밋만으로 진행할지 묻습니다. 게시 범위가 정해지면 소스 브랜치를 push하고 별도 초안 승인 없이 PR을 게시합니다.

## 작성 근거

- **배경**은 요청과 대화에서 찾고, 필요하면 계획이나 이슈 키로 찾은 본문·댓글을 참고합니다. 이유를 확인할 수 없으면 실제 변경을 짚어 왜 바꿨는지 묻고 답을 받아 게시합니다.
- **작업 내역과 영향도**는 원격 베이스에 비해 소스 브랜치의 커밋이 바꾸는 내용을 diff에서 확인해 씁니다.
- **검증 결과**는 구현 중 확인했거나 전달받은 실행 결과로 씁니다. PR 작성을 위해 테스트를 실행하거나 검증 기록을 요청하지 않습니다.
