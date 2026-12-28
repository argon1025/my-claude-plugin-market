# my-claude-plugin-market

## 플러그인 목록

| 플러그인 | 기능 | 필요한 도구 |
| --- | --- | --- |
| [align](align/skills/requirements/SKILL.md) | 새 요청과 변경 사항을 정리하고 해결 방법과 범위를 합의 · [회귀 테스트](align/skills/requirements/regression.md) | Python 3 |
| [agent-wiki](agent-wiki/README.md) | 업무 규칙과 출처 조회, 문서와 PR로 위키 갱신 | Git, Python 3 |
| [pancake](pancake/README.md) | 이슈 검토, 구현·테스트, PR 작성과 코드 리뷰 | Git, GitHub CLI |

## Codex 설치

터미널에서 첫 줄로 마켓을 등록한 뒤 필요한 플러그인만 설치하세요.

```sh
codex plugin marketplace add argon1025/my-claude-plugin-market
codex plugin add align@my-claude-plugin-market
codex plugin add agent-wiki@my-claude-plugin-market
codex plugin add pancake@my-claude-plugin-market
```

`align`이나 `agent-wiki`를 설치했다면 새 세션에서 훅을 검토하고 허용하세요.
CLI에서는 `/hooks`, 데스크톱 앱에서는 설정의 `Hooks` 메뉴를 사용합니다.

## Claude Code 설치

대화창에서 마켓 등록 명령과 필요한 플러그인의 설치 명령을 한 줄씩 실행하세요.

```text
/plugin marketplace add argon1025/my-claude-plugin-market
/plugin install align@my-claude-plugin-market
/plugin install agent-wiki@my-claude-plugin-market
/plugin install pancake@my-claude-plugin-market
```
