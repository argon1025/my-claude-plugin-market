# agent-wiki

팀의 업무 규칙과 출처를 Git 위키에 정리하고, 질문에 맞는 문서를 찾습니다.

세션이 시작되면 위키를 동기화합니다.
등록된 저장소에서는 해당 도메인의 목차를, 그 외에는 전체 목차를 안내합니다.

## 위키 관리

| 스킬 | 작업 |
| --- | --- |
| [register](skills/register/SKILL.md) | 저장소와 의존 관계를 등록하고 PR 추적을 시작합니다. |
| [init](skills/init/SKILL.md) | 문서·이슈·과거 PR로 주제별 문서와 목차를 만듭니다. |
| [add](skills/add/SKILL.md) | 전달받은 자료나 합의한 내용을 출처와 함께 기록합니다. |
| [update](skills/update/SKILL.md) | 머지된 PR을 검토해 업무 규칙과 저장소 간 의존 관계를 갱신합니다. |

`update`로 문서나 의존 관계가 바뀌면 위키 PR 하나로 올립니다.
그 외 변경은 위키 기준 브랜치에 바로 push합니다.

## 설정

- [config.json](config.json)에서 위키 주소(`wiki.remote`)와 기준 브랜치(`wiki.baseBranch`)를 설정합니다.
- 위키 수정에는 쓰기 권한이 필요합니다. `update`는 PR 조회·생성 권한도 필요합니다.
- 조회 전용 폴더 `~/.agent-wiki`에서 직접 수정한 내용은 동기화할 때 사라질 수 있습니다.

## 테스트

- [Python 테스트](../tests/agent-wiki/README.md)에서 PR 수집과 재처리, 동시 push 시 덮어쓰기 방지를 확인했습니다.
- [모델 회귀 테스트](../tests/agent-wiki/regression/검증-기록.md)에서 문서 분리·재사용과 예외 조건·출처 유지를 확인했습니다.
