"""Offline package and hook contracts. All mutable repositories live in TemporaryDirectory."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((ROOT / '.agents/plugins/marketplace.json').read_text())
PLUGINS = [ROOT / item['source']['path'] for item in CATALOG['plugins']]
COMMS = next(p for p in PLUGINS if not (p / 'skills').exists())


def run(*args, cwd=None, env=None, input=None):
    return subprocess.run(args, cwd=cwd, env=env, input=input, text=True,
                          capture_output=True, timeout=15, check=True)


class PackageTests(unittest.TestCase):
    def test_catalog_and_manifest_identity(self):
        self.assertEqual(len(PLUGINS), 3)
        self.assertEqual(len({p.name for p in PLUGINS}), 3)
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
        self.assertEqual(len(skills), 10)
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

if __name__ == '__main__':
    unittest.main()
