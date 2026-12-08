# 머지된 PR 수집

`python3 skills/update/collect.py <위키 작업 폴더> <실행 시작 UTC> <수집.json>`으로 모든 등록 레포의 머지된 PR을 수집한다. 오류가 출력된 레포는 함께 출력된 형식과 범위대로 그 레포의 인증된 CLI/API나 커넥터로 같은 파일의 해당 항목을 보완한다. 보완하지 못한 레포는 PR 수집 실패로 기록하고 나머지를 진행한다. 각 로컬 서비스 레포에서 PR 대상 브랜치를 fetch한다.

```sh
python3 skills/update/queue.py select <위키 작업 폴더> <workspace.root> <수집.json> <선택.json> [--limit N]
python3 skills/update/queue.py apply <위키 작업 폴더> <선택.json> <검증결과.json>
```

첫 명령의 `items`가 이번 검토 대상이고, `skipped`에는 PR 수집에 실패한 레포와 사유가 들어간다. 이 레포의 PR 처리 위치(`cursor`, 머지 시각·PR 번호)는 유지한다. PR 머지 결과 커밋의 SHA를 확인할 수 없거나 원문에 접근할 수 없으면 그 PR만 보류한다. `alreadyIncluded`가 붙은 PR은 레포 등록 당시 커밋에 이미 들어 있던 보류 PR이므로 문서 변경 없이 완료한다. 두 번째 명령에는 각 항목당 `{"repo":"shop","number":42,"status":"done"}` 하나를 담은 배열을 준다. 일부만 확인됐으면 `status: deferred`와 남은 규칙·원문·사유를 `reason`에 쓴다. 보류한 PR은 다음 실행 때 다시 검토한다.

# 위키 PR 생성

위키 **자체의 호스트**에서 위키 기준 브랜치를 대상으로 소스 브랜치명이 `wiki-update/`로 시작하는 열린 PR을 모든 페이지에서 찾는다. 호스트 응답을 `{"complete":true,"pulls":[{"base":"main","head":"소스 브랜치","sameRepo":true,"url":"PR 주소"}]}`로 전달한다. 조회한 위키와 소스 레포가 같을 때만 `sameRepo`가 참이다.

```sh
python3 skills/update/publication.py <위키 작업 폴더> <위키 기준 브랜치> <위키 작업 시작 커밋 SHA> <열린PR.json> [--ready]
```

수집 전과 게시 직전에 최신 열린 위키 PR 목록으로 실행한다. `open`은 표시된 링크를 반환한다. 그 아래 `overlap` 줄은 위키 PR과 기준 브랜치에서 모두 수정한 문서 경로다. 링크와 함께 알리고, 그 PR을 닫은 뒤 다시 실행하면 최신 커밋에서 재검토한다고 안내한다. `--ready` 결과가 `unchanged`면 종료하고, `state`면 처리 상태만 위키 기준 브랜치에 직접 push하고, `pr`이면 아래 절차로 표시된 브랜치의 위키 PR을 만든다.

같은 소스·대상의 PR 이력을 확인한다. 이미 열린 PR이나 같은 내용으로 닫힌 PR은 그 링크를 반환한다. 새 위키 PR은 최신 열린 위키 PR 목록으로 위 명령의 `--reserve`를 실행한다. 머지 없이 닫힌 PR과 파일 내용이 다른 경우에만 `--after <닫힌 PR 번호>`를 추가한다. 반환한 소스 브랜치와 [주제별 본문](wiki-pr.md)으로 위키 호스트에 PR 한 건을 연다. PR 생성 응답을 받지 못하면 같은 PR을 조회한다. 문서·의존 관계·처리 상태는 머지된 뒤 함께 보인다.
