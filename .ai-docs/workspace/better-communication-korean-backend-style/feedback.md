# better-communication-korean-backend-style 작업 기록

- `why` better-communication 4.8.0은 응답을 결론과 조치 → 전체 지도 → 선택적 상세의 3단계로 배치하고 한국 백엔드 실무 문체를 규칙으로 둠 — 사용자가 같은 입력 20개에 대한 4.7.0, 수정안 1차, 수정안 2차의 Sonnet 5.5 응답을 읽고 2차를 골랐음
  - source: 사용자 확인 2026-12-02
  - evidence: 같은 폴더 `comparison.md`
- `constraint` 응답 규칙에 `[확인 필요: 항목]`으로 남기라고 쓰면 Sonnet 5.5는 이미 아는 미실행 사실(CI 미실행)에도 태그를 붙임 — 수정안 1차에서 20개 응답 중 9회 나왔고, "태그를 남발하지 않고 실제 동작으로 밝힌다"로 바꾼 2차에서는 0회였음
  - evidence: 같은 폴더 `responses.json`의 after·after2 조건
- `constraint` 같은 종류를 한 문장으로 묶으라는 규칙(병렬 요약)을 "이유는 하위 불릿으로 내린다"와 따로 쓰지 않으면 Sonnet 5.5는 이유까지 같은 줄에 붙임 — 수정안 1차에서 2문장 이상 불릿이 4.7.0의 10개에서 28개로 늘었고, 두 규칙을 나눠 쓴 2차에서는 9개였음
  - evidence: 같은 폴더 `responses.json`의 before·after·after2 조건
