# 머지 PR 수집

먼저 `python3 skills/update/collect.py <초안> <실행 시작 UTC> <수집.json>`을 실행한다. GitHub.com은 gh, Bitbucket Data Center의 HTTPS clone 주소는 REST와 기존 Git 인증을 사용한다. 오류가 난 레포나 다른 호스트는 그 레포의 인증된 CLI/API 또는 커넥터로 해당 항목을 보완한다. GitHub는 대상 브랜치의 닫힌 PR 목록에서 `merged_at`이 있는 항목을, Bitbucket은 대상 브랜치의 MERGED PR과 머지 활동을 읽는다. PR의 실제 머지 시각·번호·머지 결과 커밋을 확인한다. 수정 시각이나 Git 커밋 제목으로 추측하지 않는다. squash·rebase 머지도 PR 단위다.

목록을 페이지 끝까지 읽거나 **모든 미처리 항목을 포함하는 정렬 경계**까지 읽는다. 커서와 같은 시각도 포함한다. 독립적으로 원문에 접근할 수 없는 PR은 보류하고, 목록 자체가 불완전하면 해당 레포의 오류를 기록한다. 각 레포 사본에 추적 브랜치를 fetch한다. 등록 경계의 판본이 누락된 레포는 조회 오류로 남긴다.

다음 형식으로 임시 작업 파일을 만든다. `until`은 최초 기록한 시작 시각이고, `at`은 호스트의 머지 시각이다. 레포별 `remote`와 `branch`는 실제 조회 대상을 쓴다. 실패한 레포는 같은 ID에 `{"error":"이유"}`를 쓴다.

```json
{"until":"2026-06-01T00:00:00Z","repos":{"shop":{"remote":"https://host/team/shop.git","branch":"develop","complete":true,"pulls":[{"at":"2026-05-31T18:00:00Z","number":42,"url":"https://host/team/shop/pull/42","sha":"머지 결과 SHA"}]}}}
```

```sh
python3 skills/update/queue.py select <초안> <workspace.root> <수집.json> <선택.json> [--limit N]
python3 skills/update/queue.py apply <초안> <선택.json> <검증결과.json>
```

첫 명령의 `items`가 이번 검토 대상이다. 머지 SHA를 확인할 수 없으면 그 PR만 보류한다. 재조회에서 `alreadyIncluded`로 확인된 PR은 등록 전에 반영된 항목이므로 문서 변경 없이 완료한다. 두 번째 명령에는 각 항목당 `{"repo":"shop","number":42,"status":"done"}` 하나를 담은 배열을 준다. 일부만 확인됐으면 `status: deferred`와 남은 규칙·원문·사유를 `reason`에 쓴다. 보류는 다음 회차에도 원래 PR로 다시 검토한다.

# 위키 PR 게시

위키 **자체의 호스트**에서 기준 브랜치를 대상으로 소스 이름이 `wiki-update/`로 시작하는 열린 PR을 모든 페이지에서 찾는다. 호스트 응답을 `{"complete":true,"pulls":[{"base":"main","head":"소스 브랜치","sameRepo":true,"url":"PR 주소"}]}`로 전달한다. 조회한 위키와 소스 레포가 같을 때만 `sameRepo`가 참이다.

```sh
python3 skills/update/publication.py <초안> <기준 브랜치> <시작 SHA> <열린PR.json> [--ready]
```

수집 전과 게시 직전에 새 목록으로 실행한다. `open`은 표시된 링크를 반환한다. `--ready` 결과가 `unchanged`면 종료하고, `state`면 상태만 직접 게시하고, `pr`이면 표시된 브랜치로 제안한다.

같은 소스·대상의 PR 이력을 확인한다. 이미 열린 PR이나 종료한 동일 제안은 그 링크를 반환한다. 새 제안은 최신 열린 목록으로 위 명령의 `--reserve`를 실행한다. 미병합 종료된 제안과 트리가 다른 경우에만 `--after <종료 PR 번호>`를 추가한다. 반환한 소스 브랜치와 [주제별 본문](wiki-pr.md)으로 위키 호스트에 PR 한 건을 연다. 응답을 잃으면 동일 PR을 조회한다. 문서·지도·처리 상태는 머지된 뒤 함께 보인다.
