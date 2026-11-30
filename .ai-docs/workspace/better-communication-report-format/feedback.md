# better-communication-report-format 작업 기록

- `constraint` better-communication 응답 평가(`claude -p`)는 Opus 5.5로만 실행함 — 사용자가 평가 도중 "페이블로 돌리는건 금지 opus 로만"이라고 지시했고, 그 전에 실행한 Fable 5.2 46건은 이 폴더의 `responses.json`에 넣지 않음
  - source: 사용자 확인 2026-11-30
- `constraint` better-communication의 긴 보고 전환 기준을 "섹션이 3개 이상 필요할 때"로만 두면 Opus 5.5가 변경 1건짜리 보고에도 `###` 5개를 붙임 — 그래서 4.5.0은 기준에 "변경이 5건 이상이거나 여러 저장소·PR"을 넣고 "변경이 1~2건이면 설명할 내용이 많아도 긴 보고 형식을 쓰지 않는다"를 따로 적었으며, 그 뒤 같은 입력 6회에서는 소제목이 나오지 않음
  - evidence: 같은 폴더 `responses.json`의 after-v6·after-v7·after 조건 decision_report
- `constraint` better-communication의 짧은 보고 규칙에 `직접 할 일` 불릿을 조건 없이 두면 Opus 5.5가 입력에 없는 사용자 할 일을 만들어 냄("변경 내용을 확인한 뒤 커밋해 주세요") — 4.5.0은 "사용자만 할 수 있는 일이 실제로 있을 때만"으로 좁혔지만, 중단 보고에서 다음 단계를 사용자 할 일로 적거나 입력에 없는 확인 요청을 덧붙이는 경우가 남음
  - evidence: 같은 폴더 `responses.json`의 after-v4 completion, after 조건 blocked_build·decision_report
- `constraint` better-communication 4.5.0에서도 Opus 5.5의 긴 보고에는 3문장짜리 불릿이 보고서마다 0~3개 남고, 한 문장 불릿 안에 절이 2~3개 이어지는 경우가 있음 — "2문장을 넘기지 않는다"와 "할 일 한 문장, 이유 한 문장"을 적은 뒤의 결과임
  - evidence: 같은 폴더 `responses.json`의 after 조건 long_multi_repo_report
- `constraint` better-communication 4.5.0의 응답 검증은 입력마다 1~3회 실행한 결과(Opus 5.5, 가상 기록, 도구 없음, `--plugin-dir` 로드)이며, 긴 실제 세션에서의 준수와 Fable 5.2·Codex에서의 응답은 확인하지 못함 — 새 형식은 훑어보기 쉬워졌지만 글자 수는 줄지 않았고(decision_report 530자 → 573~646자, 긴 보고 1,505자 → 1,753~1,762자), 인라인 코드와 소제목이 늘어난 몫이 포함됨
  - evidence: 같은 폴더 `responses.json`의 before·after 조건
- `why` better-communication 4.5.0은 긴 완료 보고 예시(약 830자)를 규칙에 남김 — 예시를 뺀 판도 Opus 5.5 2건에서 같은 네 섹션과 최상단 `확인·조치 필요`가 나왔지만, 지침이 묻히기 쉬운 긴 세션에서의 효과를 확인하지 못해 에이전트가 유지하기로 정했고 사용자 확인 전이며, 규칙 본문은 2,773자에서 5,382자가 됨
  - evidence: 같은 폴더 `responses.json`의 after-v2·after-v2-noex 조건
- `why` better-communication의 인라인 코드 규칙은 PR 호스트(GitHub·GitLab·Bitbucket 등)에 올리는 PR 본문과 코멘트의 PR·이슈 번호를 예외로 둠(4.5.0은 GitHub·GitLab만 적었고 4.5.1에서 넓힘) — 코드로 감싼 `#123`은 자동 링크와 `Closes #123` 같은 닫기 키워드가 동작하지 않기 때문이며, 사용자 요청에는 없던 예외를 에이전트가 더했고 사용자 확인 전임
  - evidence: better-communication/rules/agent-guide.md의 `인라인 코드` 항목
- `constraint` 개인판 better-communication과 사내판 devcenter-comms를 한 세션에서 함께 켜면 응답 규칙이 두 벌 주입되고, 사내판이 구버전이면 "고정 보고 목차나 모든 불릿의 굵은 라벨을 만들지 않습니다"가 4.5.0의 긴 보고 형식과 엇갈림 — 이 저장소의 `.claude/settings.json`은 개인판을, 사용자 설정은 `devcenter-comms@onestore-devcenter`를 켜 두어 이 저장소 세션에 두 벌이 주입됨
  - evidence: .claude/settings.json, ~/.claude/settings.json의 enabledPlugins, 2026-11-30 세션의 SessionStart 훅 출력
