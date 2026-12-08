import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / 'agent-wiki'


class WikiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def run_script(self, script, *args, success=True):
        result = subprocess.run([sys.executable, str(PLUGIN / script), *map(str, args)],
                                text=True, capture_output=True)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
        return result

    def test_empty_wiki(self):
        self.run_script('scripts/skeleton.py', self.root)
        self.run_script('scripts/validate.py', self.root)
        self.assertEqual(json.loads((self.root / 'registry.json').read_text()), {'domains': {}})
        self.assertTrue((self.root / 'knowledge/_index.md').is_file())

    def dump(self, path, data):
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(json.dumps(data, ensure_ascii=False))
        return path

    def git(self, path, *args):
        result = subprocess.run(['git', '-c', 'user.name=fixture', '-c', 'user.email=test@example.org',
                                 '-c', 'commit.gpgsign=false', '-C', str(path), *args],
                                check=True, capture_output=True, text=True)
        return result.stdout.strip()

    def setup_wiki(self):
        self.wiki = self.root / 'wiki'
        self.wiki.mkdir()
        self.run_script('scripts/skeleton.py', self.wiki)
        self.workspace = self.root / 'services'
        self.registry = self.wiki / 'registry.json'
        self.state = self.wiki / 'state'

    def register(self, name='shop', domain='cms'):
        service = self.root / name
        service.mkdir()
        self.git(service, 'init', '-q', '-b', 'develop')
        self.git(service, 'commit', '-qm', 'initial', '--allow-empty')
        metadata = self.dump(self.root / f'{name}-metadata.json', {
            'stack': ['Python'], 'summary': f'{name} 업무', 'responsibilities': ['조회'], 'hosts': {}})
        self.run_script('skills/register/register.py', self.wiki, self.workspace, service, domain, 'develop',
                        '--description', f'{domain} 업무', '--metadata', metadata)
        return service

    def topic(self, domain, name, description):
        folder = self.wiki / 'knowledge' / domain
        path = folder / (name + '.md')
        path.write_text(f'---\nname: {name}\ndescription: {description}\n---\n# {name}\n')
        with (folder / '_index.md').open('a') as output:
            output.write(f'\n- [{name}]({name}.md) — {description}\n')
        return path

    def test_domains_indexes_and_edges(self):
        self.setup_wiki()
        self.register()
        self.register('display', 'display')
        self.topic('cms', '상품', '판매 중지 기준')
        self.topic('display', '상품', '상세 노출 기준')
        self.dump(self.wiki / 'deps.json', {'edges': [{'from': 'display', 'to': 'shop', 'reason': '판매 상태 조회'}]})
        self.run_script('scripts/validate.py', self.wiki)
        idx = self.wiki / 'knowledge/cms/_index.md'
        text = idx.read_text()
        idx.write_text(text + text)
        self.run_script('scripts/validate.py', self.wiki)
        for bad in (text.replace('판매 중지 기준', '다른 설명'), text.split('- [상품]')[0],
                    text.replace('../_index.md', 'missing.md')):
            idx.write_text(bad)
            self.run_script('scripts/validate.py', self.wiki, success=False)
        idx.write_text(text)
        listing = self.wiki / 'knowledge/_index.md'
        domains = listing.read_text()
        self.assertIn('- [cms](cms/_index.md) — cms 업무\n', domains)
        listing.write_text(domains.replace(' — cms 업무', ''))
        self.assertIn('담당 업무 설명 없음', self.run_script('scripts/validate.py', self.wiki, success=False).stderr)
        listing.write_text(domains)
        self.dump(self.wiki / 'deps.json', {'edges': [{'from': 'unknown', 'to': 'shop', 'reason': '조회'}]})
        self.run_script('scripts/validate.py', self.wiki, success=False)
        self.dump(self.wiki / 'deps.json', {'edges': [{'source': 'display', 'target': 'shop'}]})
        self.assertIn('from·to·reason', self.run_script('scripts/validate.py', self.wiki, success=False).stderr)

    def test_registration_boundary_and_duplicate(self):
        self.setup_wiki()
        service = self.register()
        state = self.state / 'shop.json'
        before = json.loads(state.read_text())
        self.assertEqual(before['baseline'], self.git(service, 'rev-parse', 'HEAD'))
        self.run_script('skills/register/register.py', self.wiki, self.workspace, service, 'cms', 'develop')
        self.assertEqual(before, json.loads(state.read_text()))
        self.run_script('skills/register/register.py', self.wiki, self.workspace, self.root / 'other/shop',
                        'cms', 'develop', success=False)
        self.assertEqual(json.loads((self.wiki / 'deps.json').read_text()), {'edges': []})
        undescribed = self.run_script('skills/register/register.py', self.wiki, self.workspace, self.root / 'mall',
                                      'mall', 'develop', success=False)
        self.assertIn('--description', undescribed.stderr)
        self.assertFalse((self.wiki / 'knowledge/mall').exists() or (self.state / 'mall.json').exists())
        self.run_script('scripts/skeleton.py', self.wiki, success=False)

    def test_domain_registry_consumer_and_reregistration(self):
        self.setup_wiki()
        service = self.register()
        self.register('desk')
        def group():
            return json.loads(self.registry.read_text())['domains']['cms']
        self.assertEqual(set(group()['repos']), {'shop', 'desk'})
        self.assertEqual(group()['description'], 'cms 업무')
        node = group()['repos']['shop']
        self.assertEqual(set(node), {'remote', 'defaultBranch', 'stack', 'summary', 'responsibilities', 'hosts'})
        state = (self.state / 'shop.json').read_bytes()
        self.run_script('skills/register/register.py', self.wiki, self.workspace, service, 'cms', 'develop')
        self.assertEqual(group()['repos']['shop'], node)
        metadata = {k: node[k] for k in ('stack', 'summary', 'responsibilities', 'hosts')}
        metadata['hosts'] = {'qa': 'shop.example'}
        path = self.dump(self.root / 'metadata.json', metadata)
        self.run_script('skills/register/register.py', self.wiki, self.workspace, service, 'cms', 'develop',
                        '--metadata', path)
        self.assertEqual(group()['repos']['shop'], {**node, **metadata})
        self.assertEqual((self.state / 'shop.json').read_bytes(), state)
        self.run_script('scripts/validate.py', self.wiki)
        registry = json.loads(self.registry.read_text())
        registry['domains']['extra'] = {'description': '추가 업무', 'repos': {'shop': node}}
        self.dump(self.registry, registry)
        self.assertIn('같은 레포 ID', self.run_script('scripts/validate.py', self.wiki, success=False).stderr)

    def test_queue_replay_across_hosts_and_retries(self):
        self.setup_wiki()
        self.register()
        self.register('display', 'display')
        registry = json.loads(self.registry.read_text())
        repos = {k: repo for group in registry['domains'].values() for k, repo in group['repos'].items()}
        repos['shop']['remote'] = 'https://bitbucket.example/scm/team/shop.git'
        repos['display']['remote'] = 'https://github.com/team/display.git'
        self.dump(self.registry, registry)
        start = {'cursor': {'at': '2025-02-01T00:00:00Z', 'number': 0}, 'deferred': []}
        for key in repos:
            self.dump(self.state / (key + '.json'), start)

        def pull(key, n, minute):
            return {'at': f'2025-02-01T00:{minute:02}:00Z', 'number': n,
                    'url': repos[key]['remote'] + '/pulls/' + str(n), 'sha': str(n) * 40}
        pages = {k: {'remote': r['remote'], 'branch': 'develop', 'complete': True, 'pulls': []}
                 for k, r in repos.items()}
        pages['shop']['pulls'] = [pull('shop', 4, 4), pull('shop', 2, 1), pull('shop', 1, 1)]
        pages['display']['pulls'] = [pull('display', 1, 2)]
        work = self.root / 'work.json'

        def select(*args):
            snapshot = self.dump(self.root / 'snapshot.json', {'until': '2025-02-01T00:04:00Z', 'repos': pages})
            self.run_script('skills/update/queue.py', 'select', self.wiki, self.workspace, snapshot, work, *args)
            return json.loads(work.read_text())

        def finish(rows, success=True):
            review = self.dump(self.root / 'review.json', rows)
            self.run_script('skills/update/queue.py', 'apply', self.wiki, work, review, success=success)
        items = select('--limit', '2')['items']
        self.assertEqual([(r['repo'], r['number']) for r in items], [('shop', 1), ('shop', 2)])
        finish([{'repo': 'shop', 'number': 1, 'status': 'done'}], success=False)
        self.assertEqual(json.loads((self.state / 'shop.json').read_text()), start)
        reviews = [{'repo': 'shop', 'number': 1, 'status': 'deferred', 'reason': '예외 원문 접근 실패'},
                   {'repo': 'shop', 'number': 2, 'status': 'done'}]
        finish(reviews)
        finish(reviews, success=False)
        self.assertEqual([r['repo'] for r in select('--limit', '1')['items']], ['display'])
        self.assertEqual(len(select()['items']), 2)
        pages['display'] = {'error': 'host offline'}
        work_data = select()
        self.assertEqual(work_data['skipped'], {'display': 'host offline'})
        self.assertEqual([r['number'] for r in work_data['items']], [1])
        finish([{'repo': 'shop', 'number': 1, 'status': 'done'}])
        self.assertEqual(select()['items'], [])
        self.assertEqual(json.loads((self.state / 'display.json').read_text()), start)

    def test_same_second_registration_skips_only_already_landed(self):
        self.setup_wiki()
        service = self.register()
        state = json.loads((self.state / 'shop.json').read_text())
        self.git(service, 'commit', '--allow-empty', '-qm', 'squash')
        head = self.run_script('scripts/revision.py', self.wiki, self.workspace, 'shop').stdout.strip()
        rows = [{'at': state['cursor']['at'], 'number': i, 'url': f'https://host/team/shop/{i}', 'sha': sha}
                for i, sha in [(2, state['baseline']), (1, head)]]
        snapshot = self.dump(self.root / 'snapshot.json', {
            'until': '2099-01-01T00:00:00Z', 'repos': {'shop': {'complete': True, 'remote': str(service),
                                                                 'branch': 'develop', 'pulls': rows}}})
        work = self.root / 'work.json'
        self.run_script('skills/update/queue.py', 'select', self.wiki, self.workspace, snapshot, work)
        self.assertEqual([r['number'] for r in json.loads(work.read_text())['items']], [1])
        review = self.dump(self.root / 'review.json', [{'repo': 'shop', 'number': 1, 'status': 'done'}])
        self.run_script('skills/update/queue.py', 'apply', self.wiki, work, review)
        self.run_script('skills/update/queue.py', 'select', self.wiki, self.workspace, snapshot, work)
        self.assertFalse(json.loads(work.read_text())['items'])

    def test_hook_routes_by_remote_and_fails_open(self):
        import shutil
        self.setup_wiki()
        service = self.register()
        installed = self.root / 'installed plugin'
        shutil.copytree(PLUGIN, installed)
        config = self.dump(installed / 'config.json', {'wiki': {
            'baseRoot': str(self.wiki), 'remote': str(self.root / 'unavailable'), 'baseBranch': 'main'}})

        def hook(project, source='compact'):
            result = subprocess.run([sys.executable, str(installed / 'hooks/session_start.py')],
                                    input=json.dumps({'cwd': str(project), 'source': source}), text=True,
                                    capture_output=True, check=True)
            return json.loads(result.stdout)
        self.topic('cms', '상품', '판매 상태')
        manifest = installed / '.claude-plugin/plugin.json'
        self.dump(manifest, {**json.loads(manifest.read_text()), 'version': '9.8.7'})
        header = '에이전트 위키 v9.8.7'
        result = hook(self.workspace / 'shop')
        self.assertEqual(result['systemMessage'].splitlines(), [
            header, 'cms/shop 프로젝트 위키가 로드되었습니다. (도메인 문서 1건 · 동기화 기록 없음)'])
        registered = result['hookSpecificOutput']['additionalContext']
        self.assertIn('현재 프로젝트(shop)', hook(service)['systemMessage'])
        current = '- **현재 도메인 인덱스**: `knowledge/cms/_index.md`'
        self.assertIn(current, registered.splitlines())
        self.git(service, 'remote', 'add', 'origin', str(self.root / 'other/shop'))
        result = hook(service)
        self.assertEqual(result['systemMessage'].splitlines(), [header,
            '현재 프로젝트(shop)는 위키에 등록되어 있지 않습니다. 전체 도메인 목록이 로드되었습니다. (도메인 1개 · 동기화 기록 없음)',
            '이 레포를 위키에 등록하려면 /agent-wiki:register를 실행하세요.'])
        context = result['hookSpecificOutput']['additionalContext']
        self.assertEqual(context, registered.replace(current + '\n', ''))
        for expected in (f'모든 상대 경로는 `{self.wiki}/` 기준', '- **전체 인덱스**: `knowledge/_index.md`',
                         '- **등록 레포 목록**: `registry.json`', '- **레포 간 의존 관계**: `deps.json`',
                         '질문 전 확인', '동작·정책 교차 검증', '계획 단계 (직접 확인)',
                         '작업 단계 (조사 위임)', '서브에이전트', '결론과 출처'):
            self.assertIn(expected, context)
        outside = hook(self.root)
        self.assertEqual(outside['systemMessage'].splitlines(), [
            header, '전체 도메인 목록이 로드되었습니다. (도메인 1개 · 동기화 기록 없음)'])
        self.assertEqual(context, outside['hookSpecificOutput']['additionalContext'])
        self.git(service, 'remote', 'add', 'upstream', str(service))
        fork = hook(service)
        self.assertEqual(fork['hookSpecificOutput']['additionalContext'], registered)
        self.assertIn('cms/shop 프로젝트 위키', fork['systemMessage'])
        self.git(service, 'remote', 'remove', 'origin')
        self.assertIn('cms/shop 프로젝트 위키', hook(service)['systemMessage'])
        display = self.register('display', 'display')
        self.git(service, 'remote', 'add', 'origin', str(display))
        self.assertIn('display/display 프로젝트 위키', hook(service)['systemMessage'])
        result = hook(service, 'startup')
        self.assertIn('최신 위키를 가져오지 못해 이전 사본을 사용합니다.', result['systemMessage'])
        self.assertIn('hookSpecificOutput', result)
        (self.wiki / 'knowledge/_index.md').unlink()
        missing = hook(service, 'startup')
        self.assertTrue(missing['systemMessage'].startswith(header + '\n위키 로드에 실패했습니다.'))
        self.assertNotIn('hookSpecificOutput', missing)
        config.write_text('{')
        self.assertIn('JSONDecodeError', hook(service)['systemMessage'])

    def test_last_sync_tracks_successful_clone_and_refresh(self):
        import os
        self.setup_wiki()
        self.git(self.wiki, 'init', '-b', 'main')
        self.git(self.wiki, 'add', '.')
        self.git(self.wiki, 'commit', '-qm', 'wiki')
        copy = self.root / 'cache'
        self.run_script('hooks/sync_wiki.py', copy, self.wiki, 'main')
        marker = copy / '.git/agent-wiki-last-sync'
        self.assertTrue(marker.is_file())
        os.utime(marker, (1000, 1000))
        self.run_script('hooks/sync_wiki.py', copy, self.wiki, 'missing', success=False)
        self.assertEqual(marker.stat().st_mtime, 1000)
        self.run_script('hooks/sync_wiki.py', copy, self.wiki, 'main')
        self.assertGreater(marker.stat().st_mtime, 1000)
        moved = self.root / 'moved'
        self.git(self.root, 'init', '-b', 'main', str(moved))
        self.git(moved, 'commit', '-q', '--allow-empty', '-m', 'moved')
        self.run_script('hooks/sync_wiki.py', copy, moved, 'main')
        self.assertEqual(self.git(copy, 'remote', 'get-url', 'origin'), str(moved))
        self.assertEqual(self.git(copy, 'log', '-1', '--format=%s'), 'moved')

    def test_publication_and_concurrent_base(self):
        self.setup_wiki()
        self.register()
        remote = self.root / 'bare'
        self.git(self.root, 'init', '--bare', '-b', 'main', str(remote))
        self.git(self.wiki, 'init', '-b', 'main')
        self.git(self.wiki, 'remote', 'add', 'origin', str(remote))
        self.git(self.wiki, 'add', '.')
        self.git(self.wiki, 'commit', '-qm', 'wiki')
        self.run_script('scripts/publish.py', self.wiki, 'main', 'empty')
        base = self.git(self.wiki, 'rev-parse', 'HEAD')
        stale = self.root / 'concurrent'
        self.git(self.root, 'clone', str(remote), str(stale))
        file = self.root / 'open.json'

        def guard(*args, success=True):
            return self.run_script('skills/update/publication.py', self.wiki, 'main', base, file, *args,
                                   success=success).stdout.strip()
        self.dump(file, {'complete': False, 'pulls': []})
        guard(success=False)
        self.dump(file, {'complete': True, 'pulls': []})
        self.assertEqual(guard(), 'collect')
        self.assertEqual(guard('--ready'), 'unchanged')
        state = self.state / 'shop.json'
        data = json.loads(state.read_text())
        data['cursor']['number'] = 12
        self.dump(state, data)
        self.git(self.wiki, 'commit', '-qam', 'cursor')
        self.assertEqual(guard('--ready'), 'state')
        self.topic('cms', '결제', '결제 수단')
        self.git(self.wiki, 'add', '.')
        self.git(self.wiki, 'commit', '-qm', 'doc')
        self.assertEqual(guard('--ready'), 'pr wiki-update/' + base)
        for _ in range(2):
            self.assertEqual(guard('--reserve'), 'pr wiki-update/' + base)
        self.assertEqual(self.git(remote, 'rev-parse', 'wiki-update/' + base), self.git(self.wiki, 'rev-parse', 'HEAD'))
        self.dump(file, {'complete': True, 'pulls': [{'base': 'main', 'head': 'wiki-update/old',
                                                       'sameRepo': True, 'url': 'existing'}]})
        self.assertEqual(guard(), 'open existing')
        self.assertEqual(self.git(remote, 'rev-parse', 'main'), base)
        self.run_script('scripts/publish.py', self.wiki, 'main', base)
        self.run_script('scripts/publish.py', self.wiki, 'main', base)
        self.git(stale, 'commit', '--allow-empty', '-qm', 'different result')
        self.run_script('scripts/publish.py', stale, 'main', base, success=False)
        self.assertTrue('결제' in self.git(remote, 'show', 'main:knowledge/cms/결제.md'))
        # 위키 PR이 열린 뒤 직접 push가 같은 주제를 수정하면 그 주제만 함께 알린다.
        start = self.git(self.wiki, 'rev-parse', 'HEAD')
        proposal = self.root / 'proposal'
        self.git(self.root, 'clone', str(remote), str(proposal))
        for name in ('결제.md', '_index.md'):
            with (proposal / 'knowledge/cms' / name).open('a') as output:
                output.write('\n제안\n')
        self.git(proposal, 'commit', '-qam', 'proposal')
        heads = ['wiki-update/' + start, f'wiki-update/{start}-after-7']
        self.git(proposal, 'push', '-q', 'origin', *('HEAD:refs/heads/' + head for head in heads))
        with (self.wiki / 'knowledge/cms/결제.md').open('a') as output:
            output.write('\n직접 게시\n')
        self.topic('cms', '환불', '환불 기한')
        self.git(self.wiki, 'add', '.')
        self.git(self.wiki, 'commit', '-qm', 'add')
        self.run_script('scripts/publish.py', self.wiki, 'main', start)
        for head in heads:
            self.dump(file, {'complete': True, 'pulls': [{'base': 'main', 'head': head, 'sameRepo': True,
                                                           'url': 'existing'}]})
            self.assertEqual(guard(), 'open existing\noverlap knowledge/cms/결제.md')

    def test_one_missing_revision_does_not_block_backlog(self):
        self.setup_wiki()
        service = self.register()
        pages = {'shop': {'complete': True, 'branch': 'develop', 'remote': str(service), 'pulls': []}}
        state = {'cursor': {'at': '2025-01-01T00:00:00Z', 'number': 0}, 'deferred': []}
        self.dump(self.state / 'shop.json', state)
        for n in range(1, 14):
            pages['shop']['pulls'].append({'number': n, 'at': '2026-01-01T00:00:00Z',
                                           'url': f'https://host/pull/{n}', 'sha': None if n == 1 else 'a' * 40})
        work = self.root / 'work.json'
        def select():
            snap = self.dump(self.root / 'snapshot.json', {'until': '2026-03-01T00:00:00Z', 'repos': pages})
            self.run_script('skills/update/queue.py', 'select', self.wiki, self.workspace, snap, work)
            return json.loads(work.read_text())['items']
        rows = select()
        self.assertEqual(len(rows), 13)
        result = [{'repo': 'shop', 'number': r['number'], 'status': 'done'} for r in rows]
        review = self.dump(self.root / 'review.json', result)
        self.run_script('skills/update/queue.py', 'apply', self.wiki, work, review, success=False)
        result[0].update(status='deferred', reason='머지 결과 커밋 조회 실패')
        self.dump(review, result)
        self.run_script('skills/update/queue.py', 'apply', self.wiki, work, review)
        pages['shop']['pulls'][0]['sha'] = 'a' * 40
        retried = select()
        self.assertEqual([(r['number'], r['sha']) for r in retried], [(1, 'a' * 40)])
        self.dump(review, [{'repo': 'shop', 'number': 1, 'status': 'done'}])
        self.run_script('skills/update/queue.py', 'apply', self.wiki, work, review)
        self.assertFalse(select())
