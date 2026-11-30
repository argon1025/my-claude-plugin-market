# better-communication-unified-format 작업 기록

- `why` better-communication 4.6.0은 응답 규칙과 질문 규칙을 `rules/agent-guide.md` 한 파일로 합치고, 단순 Q&A를 포함한 모든 출력을 "두괄식 1줄 + 1불릿 1문장 + 하위 불릿"으로 씀 — 사용자가 같은 입력 17개에 대한 4.5.1, 통합안 1차(단순 Q&A는 문단, 묶음이 2개 이상일 때만 소제목), 통합안 2차의 응답을 읽고 2차를 골랐음
  - source: 사용자 확인 2026-11-30
  - evidence: 같은 폴더 `comparison.md`
- `constraint` better-communication 4.6.0 규칙에서 Opus 5.5 응답은 4.5.1보다 길어짐 — 같은 입력 17개를 한 번씩 실행한 글자 수 합계가 11,065자에서 14,702자가 되었고, 단순 Q&A에도 규칙대로 불릿이 붙음(`uncertainty` 0개 → 7개). Fable 5.2·Codex와 긴 실제 세션에서는 확인하지 못함
  - evidence: 같은 폴더 `responses.json`의 before·unified-v2 조건
