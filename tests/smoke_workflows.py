"""Load the pinned extension into Pi's native RPC under a disposable profile."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
pi = shutil.which('pi', path=str(ROOT / 'node_modules' / '.bin') + os.pathsep + os.environ.get('PATH', ''))
extension = ROOT / 'node_modules' / '@quintinshaw' / 'pi-dynamic-workflows' / 'extensions' / 'workflow.ts'
assert pi and extension.is_file(), 'Install pinned test dependencies first'
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    agent = root / 'agent'
    env = {k: v for k, v in os.environ.items() if k.upper() in
           ('PATH', 'SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PATHEXT', 'TEMP', 'TMP', 'TMPDIR', 'LANG', 'LC_ALL')}
    env.update(HOME=str(root), USERPROFILE=str(root), PI_CODING_AGENT_DIR=str(agent), OPENAI_API_KEY='offline-test-only')
    subprocess.run([sys.executable, str(ROOT / 'setup.py'), 'apply', '--workflows', '--agent-dir', str(agent)], check=True, env=env)
    saved = agent / 'workflows' / 'saved'
    saved.mkdir(parents=True)
    for filename in ('review-delivery.json', 'review-delivery.js'):
        shutil.copyfile(ROOT / 'workflows' / filename, saved / filename)
    def check_commands(profile_env, extra=()):
        result = subprocess.run(
            [pi, *extra, '--offline', '--no-approve', '--no-session', '--no-mcp',
             '--mode', 'rpc', '-e', str(extension)],
            input='{"type":"get_commands","id":"commands"}\n',
            text=True, capture_output=True, check=True, env=profile_env,
            cwd=root, timeout=60,
        )
        commands = next(r['data']['commands'] for line in result.stdout.splitlines()
                        if (r := json.loads(line)).get('id') == 'commands' and r.get('success'))
        assert {'workflows', 'workflows-trigger', 'workflows-models', 'review-delivery'}.issubset(
            {c['name'] for c in commands}), commands

    check_commands(env)
    # Pi --agent-dir sets its process environment before extension discovery.
    check_commands({k: v for k, v in env.items() if k != 'PI_CODING_AGENT_DIR'},
                   ('--agent-dir', str(agent)))
    print('Native Pi RPC: saved workflow and extension commands discovered with both profile selectors, without a model request.')
    subprocess.run(['node', str(ROOT / 'tests' / 'test_workflow.mjs')], env=env, cwd=root, check=True, timeout=60)
