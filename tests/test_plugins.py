"""Offline package and hook contracts. All mutable repositories live in TemporaryDirectory."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((ROOT / '.agents/plugins/marketplace.json').read_text())
PLUGINS = [ROOT / item['source']['path'] for item in CATALOG['plugins']]
FLOW = next(p for p in PLUGINS if (p / 'skills/planning').exists())
COMMS = next(p for p in PLUGINS if not (p / 'skills').exists())
WIKI = next(p for p in PLUGINS if (p / 'scripts/sync_wiki.py').exists())


def auto_flow_documents():
    """The documents the plugin ships. A working note left in the folder is not one of them."""
    base = ROOT / 'auto-flow'
    return [base / 'README.md', *sorted((base / 'references').rglob('*.md')), *sorted((base / 'skills').rglob('*.md'))]


def run(*args, cwd=None, env=None, input=None):
    return subprocess.run(args, cwd=cwd, env=env, input=input, text=True,
                          capture_output=True, timeout=15, check=True)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False))


class PackageTests(unittest.TestCase):
    def test_catalog_and_manifest_identity(self):
        self.assertEqual(len(PLUGINS), 6)
        self.assertEqual(len({p.name for p in PLUGINS}), 6)
        claude = json.loads((ROOT / '.claude-plugin/marketplace.json').read_text())
        self.assertEqual(CATALOG['name'], claude['name'])
        for item, plugin in zip(CATALOG['plugins'], PLUGINS):
            with self.subTest(plugin=plugin.name):
                portable = json.loads((plugin / '.codex-plugin/plugin.json').read_text())
                legacy = json.loads((plugin / '.claude-plugin/plugin.json').read_text())
                self.assertEqual(portable['name'], item['name'])
                for key in ('name', 'version', 'description', 'author'):
                    self.assertEqual(portable[key], legacy[key])
                self.assertEqual(item['policy']['installation'], 'AVAILABLE')
                self.assertTrue(plugin.resolve().is_relative_to(ROOT.resolve()))
                entry = next(e for e in claude['plugins'] if e['name'] == item['name'])
                if 'version' in entry:
                    self.assertEqual(entry['version'], portable['version'])

    def test_packaged_references_and_invocation_policy(self):
        skills = [s for p in PLUGINS for s in p.glob('skills/*/SKILL.md')]
        self.assertIn(ROOT / 'pancake/skills/cook/SKILL.md', skills)
        self.assertIn(ROOT / 'pancake/skills/pr-fix/SKILL.md', skills)
        self.assertEqual(len(skills), 17)
        self.assertEqual({s.parent.name for s in skills if s.parents[2].name == 'auto-flow'},
                         {'plan-issue', 'resolve-issue'})
        for skill in skills:
            with self.subTest(skill=str(skill.relative_to(ROOT))):
                text = skill.read_text()
                self.assertRegex(text, r'^---\nname: [a-z][a-z-]*\ndescription: .+')
                self.assertNotIn('${CLAUDE_PLUGIN_ROOT}', text)
                for ref in re.findall(r'\]\(([^)]+)\)', text):
                    if ref.startswith(('http:', 'https:', '#')):
                        continue
                    self.assertTrue((skill.parent / ref.split('#')[0]).exists(), ref)
                metadata = skill.parent / 'agents/openai.yaml'
                explicit_only = 'disable-model-invocation: true' in text.split('---')[1]
                self.assertEqual(metadata.exists(), explicit_only)
                if explicit_only:
                    self.assertEqual(metadata.read_text(), 'policy:\n  allow_implicit_invocation: false\n')

    def test_hook_commands_resolve_inside_package_and_are_executable(self):
        for plugin in PLUGINS:
            for config in plugin.glob('hooks/*.json'):
                hooks = json.loads(config.read_text())['hooks']
                for groups in hooks.values():
                    for group in groups:
                        for hook in group['hooks']:
                            match = re.search(r'\$\{(?:CLAUDE_)?PLUGIN_ROOT\}(/[^" ]+)', hook['command'])
                            self.assertIsNotNone(match, hook['command'])
                            script = plugin / match[1].lstrip('/')
                            self.assertTrue(script.is_file())
                            if script.suffix == '.sh':
                                self.assertTrue(os.access(script, os.X_OK))
                                run('bash', '-n', str(script))

    def test_auto_flow_issue_template_sections_and_tables(self):
        record = (ROOT / 'auto-flow/references/issue-template.md').read_text()
        template = record.split('```markdown\n', 1)[1].split('\n```', 1)[0]
        lines = template.splitlines()
        # Skills find whose turn it is in the first line of the body.
        self.assertEqual(lines[0], '상태(검토중, 검토완료, 개발완료): 검토중')
        sections = ['요청', '완료 조건', '미결 사항', '진행', '확인한 사실', '재검토', '세부 담당자 정보', '관련 자료']
        self.assertEqual([line[3:] for line in lines if line.startswith('## ')], sections)
        # The request is one line; desired outcomes and exclusions are rows of the acceptance table.
        request = lines[lines.index('## 요청') + 1:lines.index('## 완료 조건')]
        self.assertEqual(len([line for line in request if line.strip()]), 1)
        # An acceptance row holds the requirement and where it came from. A task names the criteria it fills
        # and what it waits on, and a re-plan leaves its reason in its own table instead of history rows.
        headers = [lines[index - 1] for index, line in enumerate(lines) if line.startswith('| --- |')]
        self.assertEqual(headers, [
            '| ID | 완료 조건 | 근거 |',
            '| 번호 | 내용 | 권장안 | 답변 | 선택 이유 |',
            '| 번호 | 대상 | 할 일 | AC | 선행조건 | 상태(대기, 진행 중, PR 올림, 머지됨, 완료) | PR |',
            '| 내용 | 근거 |',
            '| 번호 | 사유와 근거 | 영향받는 작업 | 결과 |',
            '| 역할 | 이름 | 근거 |',
        ])
        # The status line and every section are explained below the skeleton.
        guide = record.split('## 절별 작성 규칙', 1)[1].split('## 템플릿 미적용 이슈', 1)[0]
        self.assertEqual(re.findall(r'^### (.+)$', re.sub(r'```.*?```', '', guide, flags=re.S), re.M),
                         ['상태 줄'] + sections)
        # Every example table keeps as many cells in each row as in its header.
        for block in re.findall(r'```markdown\n(.*?)\n```', record, re.S):
            width = None
            for line in block.splitlines():
                width = (width or line.count('|')) if line.startswith('|') else None
                if width:
                    self.assertEqual(line.count('|'), width, line)

    def test_auto_flow_acceptance_rows_keep_their_source_and_not_their_checks(self):
        # Jira keeps the requirement and its source; what was actually verified is written in the PR.
        # So the body has no per-criterion status, no pre-written check methods and no stage documents.
        template = (ROOT / 'auto-flow/references/issue-template.md').read_text()
        for prefix in ('요청:', '{이름} 답(Q-n):', '위키:', '기존:', '위키 반영:', '이미 충족:'):
            self.assertIn(f'| `{prefix}` |', template)
        self.assertIn('**작업이 없는 행**', template)
        for document in auto_flow_documents():
            text = document.read_text()
            for gone in ('확인 방법과 근거', '상태(확정, 통과)', '실행 불가:', 'use case', 'stage-plan', 'stage-resolve'):
                with self.subTest(document=str(document.relative_to(ROOT)), gone=gone):
                    self.assertNotIn(gone, text)

    def test_auto_flow_each_status_is_owned_by_one_skill(self):
        # The status line decides whose turn it is: each owning skill names its status,
        # and the shared procedure lists the same owner for it.
        owners = {'plan-issue': '검토중', 'resolve-issue': '검토완료'}
        common = (ROOT / 'auto-flow/references/common.md').read_text()
        for name, status in owners.items():
            with self.subTest(skill=name):
                text = (ROOT / 'auto-flow/skills' / name / 'SKILL.md').read_text()
                self.assertIn(f'상태가 {status}', text)
                self.assertIn(f'| {status} | `{name}` |', common)
        # 개발완료 is the last value of the status line; no skill edits the body after it.
        self.assertIn('| 개발완료 | 없음 |', common)
        # An issue still in 검토중 is never started, even when its open questions look empty.
        resolve = (ROOT / 'auto-flow/skills/resolve-issue/SKILL.md').read_text()
        self.assertIn('검토중인 이슈의 계획을 대신 확정하지 않고', resolve)
        # The plugin stops at the PR: reviewing a PR and fixing its comments are not this plugin's skills.
        for removed in ('verify-pr', 'fix-pr', '[auto-flow 검증]', '[auto-flow 수정]'):
            for document in auto_flow_documents():
                with self.subTest(removed=removed, document=str(document.relative_to(ROOT))):
                    self.assertNotIn(removed, document.read_text())

    def test_auto_flow_skills_stand_alone_and_their_documents_resolve(self):
        base = ROOT / 'auto-flow'
        for document in auto_flow_documents():
            for ref in re.findall(r'\]\(([^)]+)\)', document.read_text()):
                if ref.startswith(('http:', 'https:', '#')):
                    continue
                with self.subTest(document=str(document.relative_to(ROOT)), ref=ref):
                    self.assertTrue((document.parent / ref.split('#')[0]).exists())
        # The judgment of each role lives in its own skill; references hold only what both share or what
        # is read on demand (formats, environment, checklists).
        self.assertEqual(sorted(path.name for path in (base / 'references').glob('*.md')),
                         ['common.md', 'environment.md', 'issue-template.md', 'pr-template.md'])
        reads = {'plan-issue': {'common.md', 'issue-template.md'},
                 'resolve-issue': {'common.md', 'issue-template.md', 'pr-template.md'}}
        for name, expected in reads.items():
            with self.subTest(skill=name):
                text = (base / 'skills' / name / 'SKILL.md').read_text()
                self.assertLessEqual(expected, {Path(ref).name for ref in re.findall(r'\]\(([^)]+)\)', text)})
                # A description only says which requests pick this skill and how it differs from its neighbor.
                description = re.search(r'^description: (.+)$', text, re.M)[1]
                self.assertLess(len(description), 400)
                self.assertIn('NOT for', description)
                self.assertIn(next(other for other in reads if other != name), description)

    def test_auto_flow_people_decide_requirements_and_agents_decide_the_rest(self):
        # People decide requirements, external contracts and what a user has to do. Internal design,
        # how to implement and how to verify are the agent's, so the plan does not write them down.
        common = (ROOT / 'auto-flow/references/common.md').read_text()
        plan = (ROOT / 'auto-flow/skills/plan-issue/SKILL.md').read_text()
        resolve = (ROOT / 'auto-flow/skills/resolve-issue/SKILL.md').read_text()
        principles = common.split('## 1. 원칙')[1].split('## 2. 상태와 인계')[0]
        for label in ('**결정권**', '**외부 계약**', '**사용자 대기 시점**'):
            self.assertIn(label, principles)
        self.assertIn('이미 저장된 데이터의 상태 코드가 뜻하는 것은 계약이고', principles)
        self.assertIn('**계획 제외 항목**', plan.split('## 2. 완료 조건과 외부 계약')[1].split('## 3. 진행 표')[0])
        self.assertIn('| 계획에서 제외 |', plan)
        done = plan.split('## 5. 확정 조건')[1].split('### 위키 반영')[0]
        self.assertIn('내부 설계와, 완료 조건을 무엇으로 확인할지가 적혀 있지 않음', done)
        self.assertIn('**설계 자체 결정**', resolve)
        self.assertIn('**검증 방법 자체 선택**', resolve)

    def test_auto_flow_a_persons_own_words_outrank_every_rule(self):
        # Only a person's own words are a decision, and within what they decided they outrank specs, wiki and the
        # skill's own rules. A relayed constraint the person never said was recorded as their answer next to
        # their later answer, and development asked the same topic again (DEVCENTER-1377 Q-8).
        common = (ROOT / 'auto-flow/references/common.md').read_text()
        plan = (ROOT / 'auto-flow/skills/plan-issue/SKILL.md').read_text()
        resolve = (ROOT / 'auto-flow/skills/resolve-issue/SKILL.md').read_text()
        template = (ROOT / 'auto-flow/references/issue-template.md').read_text()
        answers = common.split('## 4. 사용자 답변')[1].split('## 5. 본문 수정')[0]
        answer = answers.split('- **답변 인정 기준**')[1].split('\n')[0]
        self.assertIn('결정으로 인정하는 것은 사용자가 직접 쓴 말뿐임', answer)
        self.assertIn('전달한 에이전트가 덧붙인 설명·요약·조건은 결정으로 인정하지 않음', answer)
        self.assertIn('**권장안 선택 시**', answers)
        self.assertIn('**질문 없이 받은 결정**', answers)
        decided = answers.split('- **사용자 결정 우선**')[1].split('\n')[0]
        self.assertIn('이 스킬의 다른 규칙보다 먼저 따름', decided)
        self.assertIn('사용자 답변끼리 충돌하면 나중 답변을 따름', decided)
        self.assertIn('결정이 다른 규칙이나 기준과 충돌하는 것은 해당하지 않음', decided)
        # Closing a question also rewrites the rows that still carried the old instruction.
        self.assertIn('질문만 지우고 옛 지시를 남기지 않음', answers)
        done = plan.split('## 5. 확정 조건')[1].split('### 위키 반영')[0]
        self.assertIn('동시에 지킬 수 없는 것이 없고', done)
        content = template.split('- **완료 조건**')[1].split('\n')[0]
        self.assertIn('요구사항을 하나만 두고', content)
        self.assertIn('주어를 적음', content)
        mismatch = resolve.split('## 3. 계획과 다를 때')[1].split('## 4. 구현')[0]
        self.assertIn('**사용자 답변 우선**', mismatch)
        self.assertIn('**확정 사항 재논의 금지**', mismatch)

    def test_auto_flow_plan_checks_facts_before_asking_or_assuming(self):
        # A plan asks only what a person has to choose: it confirms what code and documents can answer,
        # narrows a fact it cannot confirm before asking, and asks independent questions in one round.
        plan = (ROOT / 'auto-flow/skills/plan-issue/SKILL.md').read_text()
        self.assertIn('서로 독립인 질문은 이번에 모두 질문하고', plan.split('## 1. 순서')[1].split('## 2.')[0])
        facts = plan.split('### 코드 확인 항목')[1].split('## 3. 진행 표')[0]
        for label in ('**문서 내용 검증**', '**영향 범위**', '**설정값 주입 경로**'):
            self.assertIn(label, facts)
        ask = plan.split('## 4. 사용자에게 질문할 것과 직접 결정할 것')[1].split('## 5. 확정 조건')[0]
        self.assertIn('**미확인 사실**', ask)
        self.assertIn('데이터베이스를 직접 조회해 달라고 사용자에게 요청하지 않음', ask)
        self.assertIn('**미정 정책·값**', ask)
        self.assertIn('근거가 일반 관행이나 추측뿐이면 결정하지 않고 질문함', ask)
        # Development re-checks those facts against the code it actually finds.
        resolve = (ROOT / 'auto-flow/skills/resolve-issue/SKILL.md').read_text()
        self.assertIn('계획 기준 커밋', resolve.split('## 2. 계획 유효성 확인')[1].split('## 3.')[0])

    def test_auto_flow_work_starts_when_its_prerequisites_are_met(self):
        # Rows are not an order. A task waits only on what it really needs, written as an event a bot can
        # check, and a waiting task does not hold back the tasks that can start.
        template = (ROOT / 'auto-flow/references/issue-template.md').read_text()
        plan = (ROOT / 'auto-flow/skills/plan-issue/SKILL.md').read_text()
        resolve = (ROOT / 'auto-flow/skills/resolve-issue/SKILL.md').read_text()
        condition = template.split('- **선행조건**')[1].split('\n')[0]
        for form in ('`N번 PR 올림`', '`N번 머지`', '`N번 완료`', '`{이슈 키} N번 머지`'):
            self.assertIn(form, condition)
        self.assertIn('어디에도 기록되지 않는 이벤트는 선행조건으로 쓰지 않음', condition)
        self.assertIn('실행 순서가 아님', template)
        progress = plan.split('## 3. 진행 표')[1].split('## 4.')[0]
        self.assertIn('**실제 의존성만 선행조건에 포함**', progress)
        self.assertIn('**기록 대상 이벤트**', progress)
        order = resolve.split('## 1. 순서')[1].split('## 2.')[0]
        self.assertIn('시작할 수 있는 다른 작업을 멈추지 않음', order)
        # Parallel work is one resolver handing independent tasks to subagents; only it saves the body.
        self.assertIn('**병렬 진행**', order)
        self.assertIn('이슈 본문은 이 스킬을 실행하는 에이전트 하나만 저장함', order)
        # A dependency the plan missed is filled in by development; a decision is sent back.
        mismatch = resolve.split('## 3. 계획과 다를 때')[1].split('## 4. 구현')[0]
        self.assertIn('"진행" 표를 직접 보완하고 그 근거를 "확인한 사실"에 추가함', mismatch)
        self.assertIn('임의로 결정해 구현하지 않고', mismatch)

    def test_auto_flow_verifies_what_it_can_and_hands_over_the_rest(self):
        # Development verifies as far as it can without asking for permission, records only what it saw,
        # and leaves the rest as unverified in the PR and the final report. The issue ends when the PRs are up.
        plan = (ROOT / 'auto-flow/skills/plan-issue/SKILL.md').read_text()
        resolve = (ROOT / 'auto-flow/skills/resolve-issue/SKILL.md').read_text()
        common = (ROOT / 'auto-flow/references/common.md').read_text()
        template = (ROOT / 'auto-flow/references/issue-template.md').read_text()
        verify = resolve.split('## 5. 검증')[1].split('## 6. PR 생성 및 기록')[0]
        permission = verify.split('- **실행 승인 불필요**')[1].split('\n')[0]
        self.assertIn('발송·결제·발행을 일으키는 실행도 같음', permission)
        self.assertIn('운영 환경(상용)에서는 실행하지 않음', permission)
        self.assertIn('**변경 경로 실제 실행**', verify)
        unverified = verify.split('- **미확인 항목**')[1].split('\n')[0]
        self.assertIn('PR에 미확인으로 이유와 함께 남김', unverified)
        self.assertIn('사용자의 확인을 작업으로 만들거나, 계획을 되돌리지 않음', unverified)
        self.assertIn('**실행한 결과만 기록**', verify)
        self.assertIn('**검증 실행 승인은 질문 제외**', plan)
        # A check that needs a deploy is not a row of the issue either.
        self.assertIn('검증 환경의 배포와 배포 뒤 확인 행', template)
        # The PR body follows one form, and it tells what was run apart from what was not.
        form = (ROOT / 'auto-flow/references/pr-template.md').read_text()
        self.assertIn('`[{이슈 키}] {사실 요약}`', form)
        body = form.split('```markdown\n', 1)[1].split('\n```', 1)[0]
        self.assertEqual(re.findall(r'^## (.+)$', body, re.M), ['개요', '작업 내역', '영향도', '검증 결과', '연결'])
        self.assertIn('- **{AC ID} {확인한 것}({방식})**:', body)
        self.assertIn('- **{AC ID} 미확인**:', body)
        self.assertIn('- **이슈**: {이슈 링크}', body)
        self.assertIn('모의 응답이나 테스트 전용 값으로 확인한 것을 실제 시스템에 연결해 확인한 것으로 적지 않음', form)
        report = common.split('## 6. 종료와 실행 보고')[1].split('## 7. 위키')[0]
        self.assertIn('PR별로 한 줄씩 적음', report.split('- **미확인**')[1].split('\n')[0])
        end = resolve.split('## 8. 종료')[1]
        self.assertIn('PR의 리뷰와 머지, 배포는 기다리지 않습니다', end)
        self.assertIn('**후속 사용자 작업**', end)

    def test_auto_flow_replanning_touches_only_what_changed(self):
        # A re-plan sends back only the tasks whose plan changed and keeps their PR cell. Whether to go on
        # in the old branch and PR or to start over is the resolver's call, and no skill closes a PR.
        plan = (ROOT / 'auto-flow/skills/plan-issue/SKILL.md').read_text()
        resolve = (ROOT / 'auto-flow/skills/resolve-issue/SKILL.md').read_text()
        common = (ROOT / 'auto-flow/references/common.md').read_text()
        template = (ROOT / 'auto-flow/references/issue-template.md').read_text()
        replan = plan.split('## 6. 재검토')[1]
        for label in ('**계획 변경 요청**', '**사용자 결정 필요 여부 확인**', '**변경된 작업만 대기 전환**',
                      '**PR 컬럼 유지**', '**머지된 작업**'):
            self.assertIn(label, replan)
        self.assertIn('그 행은 그대로 두고 새 작업 행을 추가함', replan)
        back = resolve.split('### 재검토 요청')[1].split('## 4. 구현')[0]
        self.assertIn('PR 컬럼은 지우지 않고', back)
        self.assertIn('상태 줄을 검토중으로 바꾸고 종료함', back)
        build = resolve.split('## 4. 구현')[1].split('## 5. 검증')[0]
        self.assertIn('어느 쪽이든 됨', build.split('- **기존 브랜치 재사용 여부**')[1].split('\n')[0])
        publish = resolve.split('## 6. PR 생성 및 기록')[1].split('## 7. 사용자 작업')[0]
        replaced = publish.split('**PR 교체 시**')[1].split('\n')[0]
        self.assertIn('이전 PR을 닫을 PR로 실행 보고에 적음', replaced)
        self.assertIn('PR은 닫지 않음', replaced)
        self.assertIn('- **닫을 PR**', common)
        self.assertIn('스킬은 PR을 승인하거나 머지하거나 닫지 않습니다', common)
        review = template.split('### 재검토')[1].split('### 세부 담당자 정보')[0]
        self.assertIn('**결과가 `-`인 행이 있으면 검토중**', review)
        self.assertIn('**행 삭제 금지**', review)

    def test_auto_flow_already_met_criteria_end_only_after_a_person_agrees(self):
        # A criterion the code already meets gets its evidence next to its source and no task. When every
        # criterion is met, the issue ends without a PR only after a person says so, since nothing is left to review.
        plan = (ROOT / 'auto-flow/skills/plan-issue/SKILL.md').read_text()
        common = (ROOT / 'auto-flow/references/common.md').read_text()
        criteria = plan.split('## 2. 완료 조건과 외부 계약')[1].split('### 코드 확인 항목')[0]
        met = criteria.split('- **이미 충족된 요구사항**')[1].split('\n')[0]
        self.assertIn('`이미 충족:`', met)
        self.assertIn('확인하지 못한 조건을 충족된 것으로 처리하지 않음', met)
        every = criteria.split('- **모든 요구사항이 이미 충족된 경우**')[1].split('\n')[0]
        self.assertIn('"변경 없이 종료할지"를 질문함', every)
        self.assertIn('질문 없이 종료하지 않음', every)
        self.assertIn('사용자가 변경 없이 종료하라고 답변하면 개발완료로', common)

    def test_auto_flow_plan_keeps_wiki_policies_and_reflects_new_ones(self):
        # A wiki policy the change could break becomes a criterion even when the request does not mention it,
        # and policies a plan changes or newly sets reach the wiki before the issue moves to 검토완료.
        plan = (ROOT / 'auto-flow/skills/plan-issue/SKILL.md').read_text()
        common = (ROOT / 'auto-flow/references/common.md').read_text()
        criteria = plan.split('## 2. 완료 조건과 외부 계약')[1].split('### 코드 확인 항목')[0]
        self.assertIn('`위키:`', criteria.split('- **준수할 위키 정책**')[1].split('\n')[0])
        self.assertIn('`기존:`', criteria.split('- **정책 변경**')[1].split('\n')[0])
        self.assertLess(plan.index('## 5. 확정 조건'), plan.index('### 위키 반영'))
        self.assertLess(plan.index('### 위키 반영'), plan.index('## 6. 재검토'))
        reflect = plan.split('### 위키 반영')[1].split('## 6. 재검토')[0]
        self.assertIn('`위키 반영: {문서}`', reflect)
        # Rows that only keep an existing policy are not written back to the wiki.
        self.assertIn('위키 정책을 지키는 행(근거가 `위키:`인 행)', reflect)
        self.assertIn('`plan-issue`가 상태를 검토완료로 바꾸기 직전에', common.split('## 7. 위키')[1])

    def test_auto_flow_documents_cover_one_issue_and_not_how_they_are_run(self):
        # A person or a bot may run the skills, on one issue or on several. The skill documents only say how
        # one issue is handled; who runs them, when and on which issues is the caller's and lives in the README.
        base = ROOT / 'auto-flow'
        common = (base / 'references/common.md').read_text()
        intro = common.split('## 1. 원칙')[0]
        self.assertIn('이슈 하나를 기준으로 쓴 절차이며', intro)
        self.assertIn('그 이슈의 작업을 끝낸다는 뜻', intro)
        for document in [*sorted((base / 'references').glob('*.md')), *sorted((base / 'skills').rglob('*.md'))]:
            text = document.read_text()
            for outside in ('봇', '루프', 'a bot', '호출하는 쪽', '알림을 맡은'):
                with self.subTest(document=str(document.relative_to(ROOT)), outside=outside):
                    self.assertNotIn(outside, text)
        # Which issues a loop picks is the caller's rule, so it is written where bots are set up.
        self.assertIn('auto-flow 라벨이 붙고 담당자가 자기 자신인 열린 이슈를 찾는다', (base / 'README.md').read_text())

    def test_auto_flow_questions_are_asked_where_the_person_is(self):
        # With a person in the conversation a question is asked there and the work goes on with the answer.
        # Otherwise, or when that cannot be told, it becomes a row of the open-questions table, so nothing
        # unanswered is left only in a conversation. A bot's instructions say that no one is there.
        base = ROOT / 'auto-flow'
        common = (base / 'references/common.md').read_text()
        answers = common.split('## 4. 사용자 답변')[1].split('## 5. 본문 수정')[0]
        where = answers.split('- **질문 위치**')[1].split('\n')[0]
        self.assertIn('답변할 사용자가 이 대화에 있으면 대화에서 바로 질문하고', where)
        self.assertIn('대화에 없거나 알 수 없으면 "미결 사항" 표에 적고 종료함', where)
        self.assertIn('대화에서 답변을 받지 못한 질문은 종료하기 전에 표에 적음', where)
        self.assertIn('대화에서 받은 답변은 번호 대신 받은 곳을 적음', answers)
        self.assertIn('이 대화에는 답변할 사용자가 없으므로', (base / 'README.md').read_text())

    def test_auto_flow_environment_sections_are_the_replaceable_contract(self):
        text = (ROOT / 'auto-flow/references/environment.md').read_text()
        # Other distributions replace only this file, and the documents cite it by section number.
        self.assertEqual(re.findall(r'^## (.+)$', text, re.M),
                         ['1. 이슈', '2. PR', '3. 대화', '4. 관계자', '5. 이슈 상태', '6. 실행 확인'])
        cited = set()
        for document in auto_flow_documents():
            for sections in re.findall(r'\]\([^)]*environment\.md\) ((?:\d·)*\d)절', document.read_text()):
                cited |= {int(number) for number in sections.split('·')}
        self.assertTrue(cited)
        self.assertLessEqual(cited, {1, 2, 3, 4, 5, 6})

    def test_plan_codex_events_do_not_misidentify_approval(self):
        manifest = json.loads((FLOW / '.codex-plugin/plugin.json').read_text())
        hooks = json.loads((FLOW / manifest['hooks']).read_text())['hooks']
        self.assertEqual(set(hooks), {'SessionStart'})
        # Approval is the planning skill's question, so neither client registers a plan-mode hook.
        claude = json.loads((FLOW / 'hooks/hooks.json').read_text())['hooks']
        self.assertEqual(set(claude), {'SessionStart'})


class HookFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='agent-plugin-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / 'project with spaces'
        self.project.mkdir()
        run('git', 'init', '-q', '-b', 'feature/demo', str(self.project))
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ('CLAUDE_PROJECT_DIR', 'CLAUDE_PLUGIN_ROOT', 'PLUGIN_ROOT')}

    def invoke(self, plugin, script='session_start.sh', event=None, cwd=None, env=None):
        command = ['python3' if script.endswith('.py') else 'bash', str(plugin / 'hooks' / script)]
        result = run(*command, cwd=cwd or self.root, env=env or self.env,
                     input=json.dumps(event if event is not None else {'cwd': str(self.project), 'source': 'compact'}))
        return json.loads(result.stdout) if result.stdout.strip() else {}


class HookTests(HookFixture):
    def test_communication_context_and_prompt_reminder(self):
        # The installed package may contain spaces and need no plugin-root env var.
        plugin = self.root / 'installed plugin'
        shutil.copytree(COMMS, plugin)
        for source in ('startup', 'resume', 'clear', 'compact', 'fork'):
            result = self.invoke(plugin, event={'source': source})
            self.assertEqual(result['hookSpecificOutput']['additionalContext'],
                             (plugin / 'rules' / 'agent-guide.md').read_text().strip())
        reminder = self.invoke(plugin, script='user_prompt_submit.sh')['hookSpecificOutput']
        self.assertEqual(reminder['hookEventName'], 'UserPromptSubmit')
        self.assertIn('COMMUNICATION RULES ACTIVE', reminder['additionalContext'])

    def checkout(self, branch):
        run('git', 'symbolic-ref', 'HEAD', f'refs/heads/{branch}', cwd=self.project)

    def workspace(self, folder):
        config = json.loads((FLOW / 'config.json').read_text())
        path = self.project / config['workspace']['root'] / folder
        path.mkdir(parents=True)
        return path

    def test_plan_payload_cwd_and_nested_project(self):
        self.checkout('feature/PROJ-12-demo')
        nested = self.project / 'src/deep'
        nested.mkdir(parents=True)
        workspace = self.workspace('PROJ-12')
        (workspace / 'plan.md').write_text('# Approved plan\n')
        (workspace / 'feedback.md').write_text('# 기록\n- `constraint` PAYLOAD_ROOT_MARKER\n')
        result = self.invoke(FLOW, event={'cwd': str(nested), 'source': 'startup'})
        context = result['hookSpecificOutput']['additionalContext']
        self.assertIn('이슈 키**: `PROJ-12`', context)
        self.assertIn('/PROJ-12/` — `plan.md`·`feedback.md` 있음', context)
        self.assertIn('**읽기**', context)
        # Record bodies are read on demand, never injected.
        self.assertNotIn('PAYLOAD_ROOT_MARKER', context)

    def test_plan_claude_env_fallback_and_non_git(self):
        self.checkout('feature/PROJ-12-demo')
        env = {**self.env, 'CLAUDE_PROJECT_DIR': str(self.project)}
        result = self.invoke(FLOW, event={}, env=env)
        context = result['hookSpecificOutput']['additionalContext']
        self.assertIn('/PROJ-12/` — 아직 없으며', context)
        self.assertNotIn('**읽기**', context)
        self.assertEqual(self.invoke(FLOW, event={'cwd': str(self.root)}), {})

    def test_plan_branch_without_key_and_bad_input(self):
        # Lowercase tokens such as utf-8 are not issue keys.
        for branch in ('main', 'feature/demo', 'fix/utf-8-encoding'):
            with self.subTest(branch=branch):
                self.checkout(branch)
                context = self.invoke(FLOW)['hookSpecificOutput']['additionalContext']
                self.assertIn('이슈 키**: 브랜치명에 없음', context)
        result = self.invoke(FLOW, event=[], cwd=self.project)
        self.assertIn('이슈 키**: 브랜치명에 없음', result['hookSpecificOutput']['additionalContext'])

    def test_plan_key_matches_existing_folders_only_as_whole_key(self):
        self.checkout('feature/PROJ-12-demo')
        (self.workspace('feature-proj-12-demo') / 'feedback.md').write_text('# 기록\n')
        self.workspace('PROJ-12-split')
        (self.workspace('PROJ-123') / 'plan.md').write_text('# Other issue\n')
        context = self.invoke(FLOW)['hookSpecificOutput']['additionalContext']
        self.assertIn('/feature-proj-12-demo/` — `feedback.md` 있음', context)
        self.assertIn('/PROJ-12-split/` — 기록 파일 없음', context)
        self.assertNotIn('PROJ-123', context)


class WikiHookTests(HookFixture):
    def setUp(self):
        super().setUp()
        self.plugin = self.root / 'wiki plugin'
        shutil.copytree(WIKI, self.plugin)
        self.wiki = self.root / 'wiki'
        self.wiki.mkdir()
        self.config = {'wiki': {'baseRoot': str(self.wiki), 'remote': str(self.root / 'missing-remote'), 'baseBranch': 'main'},
                       'workspace': {'root': str(self.root / 'workspace')}}
        write_json(self.plugin / 'config.json', self.config)
        self.registry = {'domains': {'sample': {'description': '샘플 서비스', 'repos': {
            'demo': {'summary': 'DEMO_SUMMARY', 'responsibilities': ['DEMO_RESPONSIBILITY']}}}}}
        write_json(self.wiki / 'registry.json', self.registry)
        write_json(self.wiki / 'deps.json', {'deps': {}})
        docs = self.wiki / 'knowledge/sample/demo'
        docs.mkdir(parents=True)
        (docs / 'contract.md').write_text('---\ndescription: DEMO_DOCUMENT\n---\n# Contract\n')

    def wiki_hook(self, **kwargs):
        return self.invoke(self.plugin, script='session_start.py', **kwargs)

    def test_registered_repo_context_and_index(self):
        run('git', 'remote', 'add', 'origin', 'https://example.invalid/demo.git', cwd=self.project)
        result = self.wiki_hook()
        self.assertIn('sample/demo', result['systemMessage'])
        context = result['hookSpecificOutput']['additionalContext']
        self.assertIn('DEMO_SUMMARY', context)
        # Document names and descriptions live in the index file; the context carries only its path and counts.
        docs_index = self.wiki / '.local/index/sample/demo.md'
        repos_index = self.wiki / '.local/index/sample/demo.repos.md'
        self.assertNotIn('DEMO_DOCUMENT', context)
        self.assertNotIn('contract', context)
        self.assertIn(str(docs_index), context)
        self.assertIn(str(repos_index), context)
        self.assertIn('demo 전용 문서 1건', context)
        self.assertIn('contract — DEMO_DOCUMENT', docs_index.read_text())
        self.assertNotIn('DEMO_RESPONSIBILITY', docs_index.read_text())
        self.assertIn('DEMO_RESPONSIBILITY', repos_index.read_text())

    def test_unregistered_and_non_git_context(self):
        run('git', 'remote', 'add', 'origin', 'https://example.invalid/other.git', cwd=self.project)
        result = self.wiki_hook()
        self.assertIn('대상 외 프로젝트(other)', result['hookSpecificOutput']['additionalContext'])
        self.assertIn('register', result['systemMessage'])
        result = self.wiki_hook(event={'cwd': str(self.root), 'source': 'compact'})
        self.assertIn('대상 외 프로젝트', result['hookSpecificOutput']['additionalContext'])
        self.assertNotIn('register', result['systemMessage'])

    def test_missing_wiki_and_malformed_config_fail_open(self):
        (self.wiki / 'registry.json').unlink()
        result = self.wiki_hook()
        self.assertIn('init', result['systemMessage'])
        self.assertNotIn('hookSpecificOutput', result)
        (self.plugin / 'config.json').write_text('{broken')
        result = self.wiki_hook()
        self.assertIn('JSONDecodeError', result['systemMessage'])

    def test_sync_failure_still_loads_previous_copy(self):
        run('git', 'init', '-q', str(self.wiki))
        run('git', 'remote', 'add', 'origin', self.config['wiki']['remote'], cwd=self.wiki)
        result = self.wiki_hook(event={'cwd': str(self.project), 'source': 'startup'})
        self.assertIn('최신화 실패', result['systemMessage'])
        self.assertIn('sample', result['hookSpecificOutput']['additionalContext'])
        # Compaction must not sync or repeat the network failure.
        self.assertNotIn('최신화 실패', self.wiki_hook()['systemMessage'])

    def test_sync_timeout_reports_stale_copy(self):
        spec = importlib.util.spec_from_file_location('wiki_hook', self.plugin / 'hooks/session_start.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch.object(module.subprocess, 'Popen') as popen:
            popen.return_value.communicate.side_effect = subprocess.TimeoutExpired('fixture', 3)
            self.assertIn('이전 사본', module.sync_wiki(self.wiki, self.config['wiki']))


class WikiAddPublishTests(unittest.TestCase):
    """add lands its commits on the base branch; the documented commands run against a local remote."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='wiki-add-publish-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        identity = {f'GIT_{role}_{key}': value for role in ('AUTHOR', 'COMMITTER')
                    for key, value in (('NAME', 'fixture'), ('EMAIL', 'fixture@example.invalid'))}
        self.env = {**os.environ, **identity, 'GIT_TERMINAL_PROMPT': '0'}
        self.remote = self.root / 'remote.git'
        run('git', 'init', '-q', '--bare', '-b', 'main', str(self.remote))
        seed = self.root / 'seed'
        run('git', 'init', '-q', '-b', 'main', str(seed))
        self.commit(seed, 'policy.md', '환불 3일\n')
        self.git(seed, 'push', '-q', str(self.remote), 'main')
        self.tmp, self.other = self.root / 'tmp', self.root / 'other'
        for clone in (self.tmp, self.other):
            run('git', 'clone', '-q', '-b', 'main', str(self.remote), str(clone))
        section = (WIKI / 'references/publish.md').read_text().split('\n## 3. add의 바로 반영\n', 1)[1]
        self.push, self.incoming, self.replay, self.landed = re.findall(
            r'```sh\n(.*?)```', section.split('\n## ', 1)[0], re.S)

    def git(self, cwd, *args):
        return subprocess.run(['git', '-C', str(cwd), *args], env=self.env, text=True,
                              capture_output=True, timeout=15, check=True).stdout

    def commit(self, clone, name, text):
        (clone / name).write_text(text)
        self.git(clone, 'add', name)
        self.git(clone, 'commit', '-qm', name)

    def land_elsewhere(self, name, text):
        self.git(self.other, 'pull', '-q', '--ff-only', 'origin', 'main')
        self.commit(self.other, name, text)
        self.git(self.other, 'push', '-q', 'origin', 'main')

    def step(self, block, base):
        command = block.replace('{tmp}', str(self.tmp)).replace('{baseBranch}', 'main').replace('{base}', base)
        return subprocess.run(['bash', '-c', command], env=self.env, text=True, capture_output=True, timeout=15)

    def test_skill_pushes_without_a_pull_request(self):
        skill = (WIKI / 'skills/add/SKILL.md').read_text()
        self.assertIn('`publish.md` 3장', skill)
        for removed in ('wiki-add/', 'switch -c', 'PR 링크'):
            self.assertNotIn(removed, skill)

    def test_replays_on_a_moved_remote_and_confirms_the_landing(self):
        base = self.git(self.tmp, 'rev-parse', 'HEAD').strip()
        self.land_elsewhere('shipping.md', '배송 2일\n')
        self.commit(self.tmp, 'policy.md', '환불 8일\n')
        self.assertNotEqual(self.step(self.push, base).returncode, 0)
        self.assertEqual(self.step(self.incoming, base).stdout.split(), ['shipping.md'])
        self.assertEqual(self.step(self.replay, base).returncode, 0)
        self.assertEqual(self.step(self.push, base).returncode, 0)
        self.assertEqual(self.step(self.landed, base).returncode, 0)
        self.assertEqual(self.git(self.remote, 'show', 'main:policy.md'), '환불 8일\n')
        self.assertEqual(self.git(self.remote, 'show', 'main:shipping.md'), '배송 2일\n')

    def test_conflicting_document_is_not_pushed(self):
        base = self.git(self.tmp, 'rev-parse', 'HEAD').strip()
        self.land_elsewhere('policy.md', '환불 5일\n')
        self.commit(self.tmp, 'policy.md', '환불 10일\n')
        self.assertNotEqual(self.step(self.push, base).returncode, 0)
        # The incoming change touches the document this run edited, so its facts must be applied again.
        self.assertEqual(self.step(self.incoming, base).stdout.split(), ['policy.md'])
        self.assertNotEqual(self.step(self.replay, base).returncode, 0)
        self.git(self.tmp, 'rebase', '--abort')
        self.assertNotEqual(self.step(self.landed, base).returncode, 0)
        self.assertEqual(self.git(self.remote, 'show', 'main:policy.md'), '환불 5일\n')


if __name__ == '__main__':
    unittest.main()
