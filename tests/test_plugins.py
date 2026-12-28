"""Offline package and hook contracts."""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((ROOT / '.agents/plugins/marketplace.json').read_text())
PLUGINS = [ROOT / item['source']['path'] for item in CATALOG['plugins']]


class PackageTests(unittest.TestCase):
    def test_catalog_and_manifest_identity(self):
        expected = ['align', 'agent-wiki', 'pancake']
        self.assertCountEqual([p.name for p in PLUGINS], expected)
        claude = json.loads((ROOT / '.claude-plugin/marketplace.json').read_text())
        self.assertEqual(CATALOG['name'], claude['name'])
        self.assertCountEqual([p['name'] for p in claude['plugins']], expected)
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
                self.assertEqual(entry['source'], item['source']['path'])
                if 'version' in entry:
                    self.assertEqual(entry['version'], portable['version'])

    def test_packaged_references_and_invocation_policy(self):
        skills = [s for p in PLUGINS for s in p.glob('skills/*/SKILL.md')]
        self.assertIn(ROOT / 'pancake/skills/cook/SKILL.md', skills)
        self.assertIn(ROOT / 'pancake/skills/pr-fix/SKILL.md', skills)
        self.assertIn(ROOT / 'align/skills/requirements/SKILL.md', skills)
        self.assertEqual(len(skills), 11)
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
                                subprocess.run(['bash', '-n', str(script)], timeout=15, check=True)

    def test_align_injects_only_the_current_skill_body_at_session_start(self):
        with tempfile.TemporaryDirectory() as directory:
            plugin = Path(directory) / 'installed plugin'
            shutil.copytree(ROOT / 'align', plugin)
            hooks = json.loads((plugin / 'hooks/hooks.json').read_text())['hooks']
            self.assertEqual(set(hooks), {'SessionStart'})
            group, = hooks['SessionStart']
            self.assertNotIn('matcher', group)
            hook, = group['hooks']
            args = [arg.replace('${CLAUDE_PLUGIN_ROOT}', str(plugin))
                    for arg in shlex.split(hook['command'])]
            folder = plugin / 'skills/requirements'
            self.assertTrue((folder / 'regression.md').is_file())
            skill = folder / 'SKILL.md'
            text = skill.read_text()
            header, body = text.split('\n---\n', 1)
            self.assertTrue(body.strip())
            for source in ('startup', 'resume', 'clear', 'compact', 'fork'):
                with self.subTest(source=source):
                    # A changed skill must take effect without updating a second prompt.
                    if source == 'compact':
                        body = '수정한 원칙을 반영한다.'
                        skill.write_text(header + '\n---\n' + body)
                    event = json.dumps({'hook_event_name': 'SessionStart', 'source': source})
                    result = subprocess.run(args, cwd=directory, input=event, text=True,
                                            capture_output=True, timeout=15, check=True)
                    self.assertEqual(json.loads(result.stdout), {'hookSpecificOutput': {
                        'hookEventName': 'SessionStart', 'additionalContext': body.strip()}})


if __name__ == '__main__':
    unittest.main()
