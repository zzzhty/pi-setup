import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.agent = Path(self.temp.name) / 'agent'
        self.addCleanup(self.temp.cleanup)

    def run_setup(self, operation, expected=0, extra=()):
        proc = subprocess.run([sys.executable, str(ROOT / 'setup.py'), operation,
                               '--agent-dir', str(self.agent), *extra], capture_output=True, text=True)
        self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
        return proc

    def write(self, name, content):
        self.agent.mkdir(exist_ok=True)
        (self.agent / name).write_text(json.dumps(content), encoding='utf-8')

    def test_fresh_and_idempotent(self):
        self.run_setup('plan')
        self.assertFalse(self.agent.exists())
        self.run_setup('check', 1)
        self.run_setup('apply')
        self.run_setup('check')
        models = json.loads((self.agent / 'models.json').read_text())
        self.assertEqual(models, {'$schema': 'https://pi.dev/schemas/models.schema.json',
                                  'providers': {}})
        settings = json.loads((self.agent / 'settings.json').read_text())
        self.assertTrue({'defaultProvider', 'defaultModel', 'defaultThinkingLevel',
                         'enabledModels', 'modelThinkingLevels'}.isdisjoint(settings))
        snapshot = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.agent.iterdir()}
        self.run_setup('apply')
        self.assertEqual(snapshot, {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.agent.iterdir()})

    def test_preserve_unrelated_data(self):
        self.write('settings.json', {'custom': {'x': 1}, 'extensions': ['local.ts'],
                                     'compaction': {'keepRecentTokens': 12345},
                                     'defaultProvider': 'fixture', 'defaultModel': 'my-model',
                                     'defaultThinkingLevel': 'high',
                                     'enabledModels': ['fixture/my-model'],
                                     'modelThinkingLevels': {'fixture/my-model': 'high'}})
        model_config = {'providers': {'openai': {'baseUrl': 'https://example.invalid',
                         'apiKey': '!fixture-key', 'modelOverrides': {'custom': {'maxTokens': 99}}},
                         'other': {'apiKey': '$FIXTURE_KEY'}}, 'extra': {'preserve': True}}
        self.write('models.json', model_config)
        self.write('auth.json', {'example': 'not-a-real-secret'})
        self.write('trust.json', {'example': 'preserve'})
        (self.agent / 'skills').mkdir()
        (self.agent / 'AGENTS.md').write_text('OMH managed', encoding='utf-8')
        original = {p.name: p.read_bytes() for p in self.agent.iterdir() if p.name not in ('settings.json', 'models.json', 'skills')}
        plan = self.run_setup('plan')
        self.assertNotIn('not-a-real-secret', plan.stdout)
        self.run_setup('apply')
        self.run_setup('check')
        settings = json.loads((self.agent / 'settings.json').read_text())
        self.assertEqual(settings['custom'], {'x': 1})
        self.assertEqual(settings['extensions'], ['local.ts', '-builtin:mcp'])
        self.assertEqual(settings['compaction']['keepRecentTokens'], 12345)
        self.assertEqual(settings['defaultProvider'], 'fixture')
        self.assertEqual(settings['defaultModel'], 'my-model')
        self.assertEqual(settings['defaultThinkingLevel'], 'high')
        self.assertEqual(settings['enabledModels'], ['fixture/my-model'])
        self.assertEqual(settings['modelThinkingLevels'], {'fixture/my-model': 'high'})
        self.assertEqual(original, {key: (self.agent / key).read_bytes() for key in original})
        models = json.loads((self.agent / 'models.json').read_text())
        self.assertEqual(models, {**model_config, '$schema': 'https://pi.dev/schemas/models.schema.json'})

    def test_workflows_opt_in_and_preserve(self):
        self.run_setup('apply')
        target = self.agent / 'workflows' / 'settings.json'
        self.assertFalse(target.exists())
        self.run_setup('plan', extra=('--workflows',))
        self.assertFalse(target.exists())
        target.parent.mkdir()
        target.write_text('{"custom":true}', encoding='utf-8')
        self.run_setup('apply', extra=('--workflows',))
        self.run_setup('check', extra=('--workflows',))
        settings = json.loads(target.read_text())
        self.assertTrue(settings['custom'])
        self.assertFalse(settings['keywordTriggerEnabled'])
        self.assertEqual(settings['defaultConcurrency'], 2)
        self.assertEqual(settings['defaultEffort'], 'off')

    def test_workflows_bad_config_blocks_all_writes(self):
        target = self.agent / 'workflows' / 'settings.json'
        target.parent.mkdir(parents=True)
        target.write_text('{', encoding='utf-8')
        self.run_setup('apply', 1, extra=('--workflows',))
        self.assertFalse((self.agent / 'settings.json').exists())

    def test_workflow_paths_and_diagnostics(self):
        profiles = (
            ('default', None, (), '.pi/agent', '.pi/workflows'),
            ('environment', '~/custom', (), 'custom', 'custom/workflows'),
            ('flag', '~/ignored', ('--agent-dir', '.pi/agent'), '.pi/agent', '.pi/agent/workflows'),
        )
        for profile, env_dir, extra, agent_dir, workflow_dir in profiles:
            with self.subTest(profile=profile), tempfile.TemporaryDirectory(dir=self.temp.name) as tmp:
                home = Path(tmp)
                env = {**os.environ, 'HOME': str(home), 'USERPROFILE': str(home)}
                env.pop('PI_CODING_AGENT_DIR', None)
                if env_dir is not None:
                    env['PI_CODING_AGENT_DIR'] = env_dir

                def run(operation, expected=0):
                    proc = subprocess.run(
                        [sys.executable, str(ROOT / 'setup.py'), operation, '--workflows', *extra],
                        cwd=home, env=env, capture_output=True, text=True,
                    )
                    self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
                    return proc

                target = home / workflow_dir / 'settings.json'
                target.parent.mkdir(parents=True)
                target.write_text('{"defaultEffort":"private-fixture-value"}', encoding='utf-8')
                def workflow_fields(proc):
                    # A relative CLI path is expanded from the subprocess's
                    # physical cwd. On macOS /var may be reported as /private/var.
                    # Compare file identity, not merely path spelling.
                    matches = []
                    for line in proc.stdout.splitlines():
                        label, separator, fields = line.partition(': ')
                        path = Path(label)
                        if separator and path.is_absolute() and path.is_file() and path.samefile(target):
                            matches.append(fields)
                    self.assertEqual(len(matches), 1, proc.stdout)
                    return matches[0]

                for operation, expected in (('plan', 0), ('check', 1)):
                    proc = run(operation, expected)
                    self.assertIn('defaultEffort', workflow_fields(proc).split(', '), proc.stdout)
                    self.assertNotIn('private-fixture-value', proc.stdout + proc.stderr)
                self.assertEqual(json.loads(target.read_text(encoding='utf-8'))['defaultEffort'],
                                 'private-fixture-value')
                self.assertFalse((home / agent_dir / 'settings.json').exists())

                run('apply')
                self.assertTrue((home / agent_dir / 'settings.json').is_file())
                self.assertEqual(workflow_fields(run('check')), 'unchanged')

    def test_existing_model_schema_is_idempotent(self):
        self.agent.mkdir()
        model_file = self.agent / 'models.json'
        model_file.write_bytes(b'{"$schema":"https://pi.dev/schemas/models.schema.json","providers":{"custom":{"apiKey":"!fixture-key"}}}')
        snapshot = (model_file.read_bytes(), model_file.stat().st_mtime_ns)
        self.run_setup('apply')
        self.run_setup('check')
        self.assertEqual(snapshot, (model_file.read_bytes(), model_file.stat().st_mtime_ns))

    def test_invalid_models_block_all_writes(self):
        self.agent.mkdir()
        model_file = self.agent / 'models.json'
        for invalid in (b'{', b'{"providers":null}', b'[]'):
            with self.subTest(invalid=invalid):
                model_file.write_bytes(invalid)
                self.run_setup('apply', 1, extra=('--workflows',))
                self.assertEqual(model_file.read_bytes(), invalid)
                self.assertFalse((self.agent / 'settings.json').exists())
                self.assertFalse((self.agent / 'workflows').exists())

    def test_reject_ambiguous_and_nonfinite_json_before_writes(self):
        fixtures = (b'{"providers":{"a":{}},"providers":{"b":{}}}',
                    b'{"providers":{"a":{"apiKey":"fixture","apiKey":"other"}}}',
                    b'{"extra":NaN}', b'{"extra":Infinity}',
                    b'{"extra":-Infinity}', b'{"extra":1e999}')
        self.agent.mkdir()
        path = self.agent / 'models.json'
        for invalid in fixtures:
            with self.subTest(invalid=invalid):
                path.write_bytes(invalid)
                for operation in ('plan', 'check', 'apply'):
                    result = self.run_setup(operation, 1, extra=('--workflows',))
                    self.assertNotIn('fixture', result.stdout + result.stderr)
                    self.assertEqual(path.read_bytes(), invalid)
                    self.assertFalse((self.agent / 'settings.json').exists())
                    self.assertFalse((self.agent / 'workflows').exists())

    def test_refuse_malformed_before_writes(self):
        self.agent.mkdir()
        (self.agent / 'settings.json').write_text('{', encoding='utf-8')
        self.run_setup('apply', 1, extra=('--workflows',))
        self.assertFalse((self.agent / 'workflows').exists())

    def test_refuse_symlink(self):
        self.agent.mkdir()
        external = self.agent.parent / 'external.json'
        external.write_text('{}', encoding='utf-8')
        try:
            (self.agent / 'settings.json').symlink_to(external)
        except OSError:
            self.skipTest('symlinks unavailable')
        self.run_setup('apply', 1)
        self.assertEqual(external.read_text(), '{}')
        (self.agent / 'settings.json').unlink()
        (self.agent / 'models.json').symlink_to(external)
        self.run_setup('apply', 1)
        self.assertFalse((self.agent / 'settings.json').exists())
        self.assertEqual(external.read_text(), '{}')


if __name__ == '__main__':
    unittest.main()
