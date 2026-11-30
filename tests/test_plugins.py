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


def run(*args, cwd=None, env=None, input=None):
    return subprocess.run(args, cwd=cwd, env=env, input=input, text=True,
                          capture_output=True, timeout=15, check=True)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False))


class PackageTests(unittest.TestCase):
    def test_catalog_and_manifest_identity(self):
        self.assertEqual(len(PLUGINS), 5)
        self.assertEqual(len({p.name for p in PLUGINS}), 5)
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
        self.assertEqual(len(skills), 13)
        self.assertEqual({s.parent.name for s in skills if s.parents[2].name == 'auto-flow'},
                         {'plan-issue', 'resolve-issue', 'verify-pr', 'fix-pr'})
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
        sections = ['요청', '완료 조건', '미결 사항', '진행', '할 일', '확인 방법과 근거', '세부 담당자 정보',
                    '관련 자료']
        self.assertEqual([line[3:] for line in lines if line.startswith('## ')], sections)
        # The request is one line; desired outcomes and exclusions are rows of the acceptance table,
        # and what still needs an answer lives in its own table right below it.
        request = lines[lines.index('## 요청') + 1:lines.index('## 완료 조건')]
        self.assertEqual(len([line for line in request if line.strip()]), 1)
        # Fixed-value columns list their values in the header, so a cell holds one of them and nothing else.
        headers = [lines[index - 1] for index, line in enumerate(lines) if line.startswith('| --- |')]
        self.assertEqual(headers, [
            '| 번호 | 상태(확정, 통과) | 내용 |',
            '| 번호 | 내용 | 권장안 | 답변 | 선택 이유 |',
            '| 번호 | 대상 | 할 일 | 시작 조건 | 상태(대기, 진행 중, PR 올림, 머지됨, 완료) | PR |',
            '| 번호 | 확인 방법 | 기록 |',
            '| 역할 | 이름 | 근거 |',
        ])
        for header, rule in zip(headers, (line for line in lines if line.startswith('| --- |'))):
            self.assertEqual(header.count('|'), rule.count('|'))
        # The status line and every section are explained below the skeleton.
        guide = record.split('## 절마다 적는 것', 1)[1].split('## 템플릿이 없는 이슈', 1)[0]
        guide = re.sub(r'```.*?```', '', guide, flags=re.S)
        self.assertEqual(re.findall(r'^### (.+)$', guide, re.M), ['상태 줄'] + sections)
        # A task's plan stops at its interfaces: ordered units, what crosses each boundary, and the facts relied on.
        for header in ('| 순서 | 하는 일 | 완료 조건 | 정한 것과 이유 |',
                       '| 부르는 쪽 | 받는 쪽 | 주고받는 것 | 구분(신규, 변경, 유지) |',
                       '| 내용 | 근거 |'):
            self.assertIn(header, record)

    def test_auto_flow_confirmations_are_use_cases_with_a_method(self):
        # Each acceptance row is checked by use cases a verifier without the implementation can run:
        # a method, a condition and the expected result. Only the plan may settle a test-only check
        # for a behavior it could not run, and it records why.
        template = (ROOT / 'auto-flow/references/issue-template.md').read_text()
        self.assertIn('`개발({방식}): {조건} → {기대 결과}`', template)
        for method in ('호출', '브라우저', '테스트'):
            self.assertIn(f'    | {method} | ', template)
        self.assertIn('| `실행 불가:` |', template)
        plan = (ROOT / 'auto-flow/references/stage-plan.md').read_text()
        self.assertIn('**실제로 실행할 수 없는 확인**', plan)
        done = plan.split('## 5. 끝내는 조건')[1].split('### 위키 반영')[0]
        self.assertIn('구현을 모르는 검증자가 그 줄만 읽고 실행하고 판정할 수 있음', done)
        self.assertIn('`실행 불가:`', done)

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
        # Verification findings and fix replies are told apart by their prefix, not by the author.
        for path in ('references/common.md', 'references/stage-verify.md', 'references/stage-pr-fix.md'):
            with self.subTest(path=path):
                text = (ROOT / 'auto-flow' / path).read_text()
                self.assertIn('[auto-flow 검증]', text)
                self.assertIn('[auto-flow 수정]', text)

    def test_auto_flow_plan_ends_at_the_pr(self):
        # Development ends when the PR is up. A deploy or a check after deploy has no owner and leaves
        # no record, so it is a person's use case and never a row the issue waits on.
        plan = (ROOT / 'auto-flow/references/stage-plan.md').read_text()
        template = (ROOT / 'auto-flow/references/issue-template.md').read_text()
        resolve = (ROOT / 'auto-flow/references/stage-resolve.md').read_text()
        common = (ROOT / 'auto-flow/references/common.md').read_text()
        for text in (plan, template):
            self.assertIn('(배포 뒤)', text)
        # A start condition names only what a bot can check: a row's merge or completion.
        for form in ('`N번 머지`', '`N번 완료`', '`{이슈 키} N번 머지`', '`{이슈 키} N번 완료`'):
            self.assertIn(form, plan)
            self.assertIn(form, template)
        # User steps no repository row waits on are reported when development completes, not awaited.
        for text in (template, resolve):
            self.assertIn('후속 사용자 행', text)
        self.assertIn('후속 사용자 행은 기다리지 않음', common)

    def test_auto_flow_does_not_ask_again_what_a_person_decided(self):
        # A person's explicit decision outranks specs and the safety line, an answer that picks the
        # recommendation covers the whole row, and a fact the plan cannot confirm is narrowed first.
        plan = (ROOT / 'auto-flow/references/stage-plan.md').read_text()
        common = (ROOT / 'auto-flow/references/common.md').read_text()
        self.assertIn('**사람이 정한 것**', plan)
        self.assertIn('**확인하지 못한 사실**', plan)
        self.assertIn('**권장안을 고른 답**', common)

    def test_auto_flow_a_persons_own_words_outrank_every_rule_in_every_stage(self):
        # Only a person's own words are a decision, and within what they decided they outrank specs, wiki, the
        # safety line and the skill's own rules. A relayed constraint the person never said was recorded as their
        # answer next to their later answer, and development asked the same topic again (DEVCENTER-1377 Q-8).
        plan = (ROOT / 'auto-flow/references/stage-plan.md').read_text()
        common = (ROOT / 'auto-flow/references/common.md').read_text()
        template = (ROOT / 'auto-flow/references/issue-template.md').read_text()
        resolve = (ROOT / 'auto-flow/references/stage-resolve.md').read_text()
        verify = (ROOT / 'auto-flow/references/stage-verify.md').read_text()
        answer = common.split('- **답으로 보는 것**')[1].split('\n')[0]
        self.assertIn('결정으로 보는 것은 사람이 직접 쓴 말뿐임', answer)
        self.assertIn('옮긴 실행자가 덧붙인 설명·요약·조건은 결정으로 보지 않음', answer)
        content = template.split('- **내용**')[1].split('\n')[0]
        self.assertIn('하나만 둠', content)
        self.assertIn('주어를 적고', content)
        ask = plan.split('## 4. 사람에게 물을 것과 에이전트가 정할 것')[1].split('## 5. 끝내는 조건')[0]
        decided = ask.split('- **사람이 정한 것**')[1].split('\n')[0]
        self.assertIn('이 스킬의 다른 규칙보다 먼저 따름', decided)
        self.assertIn('사람의 답끼리 부딪히면 나중 답을 따르고', decided)
        self.assertIn('결정이 다른 규칙이나 기준과 부딪히는 것은 들지 않음', decided)
        self.assertIn('개발 단계가 올린 미결 사항도 이미 받은 답으로 정해지면', decided)
        self.assertNotIn('사람이 정한 것으로도 바꾸지 않음', plan)
        done = plan.split('## 5. 끝내는 조건')[1].split('### 위키 반영')[0]
        self.assertIn('동시에 지킬 수 없는 것이 없고', done)
        mismatch = resolve.split('## 3. 어긋났을 때')[1].split('## 4. 레포 행')[0]
        self.assertIn('**사람의 답이 먼저**', mismatch)
        self.assertIn('- **사람이 정한 것**', verify.split('## 3. 코드 리뷰')[1])

    def test_auto_flow_plan_stage_reflects_policy_changes_to_the_wiki(self):
        # Policies a plan changes or newly sets reach the wiki before the issue moves to 검토완료.
        # The shared procedure points at that step and the template names the record line it leaves.
        plan = (ROOT / 'auto-flow/references/stage-plan.md').read_text()
        self.assertLess(plan.index('## 5. 끝내는 조건'), plan.index('### 위키 반영'))
        self.assertLess(plan.index('### 위키 반영'), plan.index('## 6. 검토중으로 돌아온 이슈'))
        common = (ROOT / 'auto-flow/references/common.md').read_text()
        self.assertIn('[검토](stage-plan.md) 5절', common.split('## 7. 위키')[1])
        self.assertIn('`위키 반영:`', (ROOT / 'auto-flow/references/issue-template.md').read_text())

    def test_auto_flow_plan_keeps_wiki_policies_as_acceptance_criteria(self):
        # Verification reads only the acceptance criteria, so a wiki policy the change could break becomes
        # a criterion even when the request does not mention it. Such rows are not reflected back to the wiki.
        plan = (ROOT / 'auto-flow/references/stage-plan.md').read_text()
        template = (ROOT / 'auto-flow/references/issue-template.md').read_text()
        keep = "`계획 근거: 위키 '{문서}'를 지킴`"
        writing = plan.split('### 계획 쓰기')[1].split('## 3. 할 일별 계획')[0]
        self.assertIn('**바뀌는 정책과 지킬 위키 정책**', writing)
        self.assertIn(keep, writing)
        self.assertIn(keep, template)
        self.assertIn('지킬 위키 정책', template)
        self.assertIn(keep, plan.split('### 위키 반영')[1].split('## 6.')[0])

    def test_auto_flow_user_requests_before_the_pr_are_separate_rows(self):
        # A repository row that stops inside to wait for a person stays 진행 중, so the wait never shows
        # in the progress table. Anything a person must do before the PR is its own user row ahead of that PR.
        plan = (ROOT / 'auto-flow/references/stage-plan.md').read_text()
        template = (ROOT / 'auto-flow/references/issue-template.md').read_text()
        resolve = (ROOT / 'auto-flow/references/stage-resolve.md').read_text()
        self.assertIn('**PR 전 사람의 일**', template)
        self.assertIn('PR 게시보다 앞에 둠', template)
        scope = plan.split('### 계획의 범위')[1].split('### 요청에 적힌 질문')[0]
        self.assertIn('"PR 전 사람의 일"', scope)
        done = plan.split('## 5. 끝내는 조건')[1].split('### 위키 반영')[0]
        self.assertIn('사람의 회신을 기다리며 멈추는 단계가 없고', done)
        branch = resolve.split('1. **브랜치**')[1].split('\n')[0]
        self.assertIn('앞 행이 PR 없이 완료한 작업 브랜치', branch)

    def test_auto_flow_decisions_need_evidence_and_changes_are_run_before_the_pr(self):
        # A plan does not settle how a value reaches its runtime from general practice alone, and it keeps
        # what can be run before the PR out of later rows. The development stage then runs the change itself.
        plan = (ROOT / 'auto-flow/references/stage-plan.md').read_text()
        ask = plan.split('## 4. 사람에게 물을 것과 에이전트가 정할 것')[1].split('## 5. 끝내는 조건')[0]
        self.assertIn('**근거 없는 결정**', ask)
        self.assertIn('사용자 행에서 사람이 넣는 값·설정이 기대는 경우', ask)
        self.assertIn('**설정과 시크릿이 실행 환경에 들어가는 경로**', plan)
        done = plan.split('## 5. 끝내는 조건')[1].split('### 위키 반영')[0]
        self.assertIn('일반 관행이나 추측에 기대지 않음', done)
        self.assertIn('직접 실행해 볼 수 있는 확인이 뒤 행이나 사용자 확인으로 미뤄져 있지 않고', done)
        resolve = (ROOT / 'auto-flow/references/stage-resolve.md').read_text()
        rows = resolve.split('## 4. 레포 행')[1].split('## 5. 사용자 행')[0]
        steps = re.findall(r'^(\d+)\. \*\*(.+?)\*\*', rows, re.M)
        names = [name for _, name in steps]
        self.assertEqual([int(number) for number, _ in steps], list(range(1, len(steps) + 1)))
        self.assertLess(names.index('검증'), names.index('실제로 실행해 보기'))
        self.assertLess(names.index('실제로 실행해 보기'), names.index('게시'))
        self.assertIn('**실제로 실행해 볼 수 없으면**', rows)
        # Use cases are run and judged by a fresh context that sees the requirements, not the implementation.
        blind = rows.split('### use case 검증')[1]
        for row in ('| 넘기는 것 |', '| 넘기지 않는 것 |', '| 돌려받는 것 |'):
            self.assertIn(row, blind)
        self.assertIn('[환경](environment.md) 6절', blind)
        common = (ROOT / 'auto-flow/references/common.md').read_text()
        # The PR body follows one form: its headings in order, the issue link always under 연결,
        # and one verification line per use case.
        form = common.split('### PR 양식')[1].split('## 6. 멈춤과 알림')[0]
        self.assertIn('`[{이슈 키}] {사실 요약}`', form)
        body = form.split('```markdown\n', 1)[1].split('\n```', 1)[0]
        self.assertEqual(re.findall(r'^## (.+)$', body, re.M), ['개요', '작업 내역', '영향도', '검증 결과', '연결'])
        self.assertIn('- **이슈**: {이슈 링크}', body)
        self.assertIn('- **{완료 조건 번호} {use case}({방식})**:', body)
        self.assertIn('5절의 PR 양식', rows)

    def test_auto_flow_stage_documents_resolve_and_are_entered_by_skills(self):
        references = ROOT / 'auto-flow/references'
        for document in references.rglob('*.md'):
            for ref in re.findall(r'\]\(([^)]+)\)', document.read_text()):
                if ref.startswith(('http:', 'https:', '#')):
                    continue
                with self.subTest(document=str(document.relative_to(ROOT)), ref=ref):
                    self.assertTrue((document.parent / ref.split('#')[0]).exists())
        # Each skill reads the shared procedure and only its own stage document.
        # The two PR skills work from a PR alone and never enter the planning or development stage.
        entries = {'plan-issue': {'common.md', 'stage-plan.md'},
                   'resolve-issue': {'common.md', 'stage-resolve.md'},
                   'verify-pr': {'common.md', 'stage-verify.md'},
                   'fix-pr': {'common.md', 'stage-pr-fix.md'}}
        for name, expected in entries.items():
            with self.subTest(skill=name):
                text = (ROOT / 'auto-flow/skills' / name / 'SKILL.md').read_text()
                self.assertEqual({Path(ref).name for ref in re.findall(r'\]\(([^)]+)\)', text)}, expected)

    def test_auto_flow_environment_sections_are_the_replaceable_contract(self):
        text = (ROOT / 'auto-flow/references/environment.md').read_text()
        # Other distributions replace only this file, and the documents cite it by section number.
        self.assertEqual(re.findall(r'^## (.+)$', text, re.M),
                         ['1. 이슈', '2. PR', '3. 대화', '4. 관계자', '5. 이슈 상태', '6. 실행 확인'])
        cited = set()
        for document in (ROOT / 'auto-flow').rglob('*.md'):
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
