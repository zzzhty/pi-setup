"""Exercise Pi's native RPC configuration without invoking any model."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
pi = shutil.which('pi', path=str(ROOT / 'node_modules' / '.bin') + os.pathsep + os.environ.get('PATH', ''))
if not pi:
    raise SystemExit('Pi 1.11.0 is required on PATH')

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    agent = root / 'agent'
    # Fresh home isolates globally discovered resources and credentials.
    env = {k: v for k, v in os.environ.items() if k.upper() in
           ('PATH', 'SYSTEMROOT', 'WINDIR', 'COMSPEC', 'PATHEXT', 'TEMP', 'TMP', 'TMPDIR', 'LANG', 'LC_ALL')}
    env.update(HOME=str(root), USERPROFILE=str(root))
    agent.mkdir()
    # User-owned synthetic configuration, deliberately not from setup templates.
    models = {"providers": {"fixture": {
        "baseUrl": "http://127.0.0.1:9/v1", "api": "openai-completions",
        "apiKey": "offline-test-only",
        "models": [
            {"id": "first", "reasoning": True, "contextWindow": 64000, "maxTokens": 4096},
            {"id": "second", "reasoning": True, "contextWindow": 128000, "maxTokens": 8192},
        ],
    }}}
    model_file = agent / 'models.json'
    model_file.write_text(json.dumps(models), encoding='utf-8')
    (agent / 'settings.json').write_text(json.dumps({
        "defaultProvider": "fixture", "defaultModel": "first",
        "defaultThinkingLevel": "low", "enabledModels": ["fixture/first", "fixture/second"],
        "modelThinkingLevels": {"fixture/first": "low", "fixture/second": "high"},
    }), encoding='utf-8')
    subprocess.run([sys.executable, str(ROOT / 'setup.py'), 'apply', '--agent-dir', str(agent)], check=True, env=env)
    assert json.loads(model_file.read_text(encoding='utf-8')) == {**models, '$schema': 'https://pi.dev/schemas/models.schema.json'}
    skill = agent / 'skills' / 'fixture'
    skill.mkdir(parents=True)
    (skill / 'SKILL.md').write_text('---\nname: fixture\ndescription: Offline discovery fixture.\n---\nCheck discovery only.\n', encoding='utf-8')
    calls = [{'id': 'state', 'type': 'get_state'},
             {'id': 'stats', 'type': 'get_session_stats'},
             {'id': 'commands', 'type': 'get_commands'}]
    run = subprocess.run([pi, '--agent-dir', str(agent), '--offline', '--no-approve', '--no-session', '--mode', 'rpc'], cwd=root, env=env, text=True, input='\n'.join(map(json.dumps, calls))+'\n', capture_output=True, timeout=45)
    if run.returncode:
        raise SystemExit(run.stderr)
    results = {r['id']: r for line in run.stdout.splitlines() if (r := json.loads(line)).get('id')}
    assert all(results[c['id']]['success'] for c in calls), results
    commands = {c['name'] for c in results['commands']['data']['commands']}
    assert 'skill:fixture' in commands, commands
    state = results['state']['data']
    assert state['model']['id'] == 'first', state
    assert state['model']['provider'] == 'fixture' and state['model']['api'] == 'openai-completions', state
    assert state['model']['baseUrl'] == 'http://127.0.0.1:9/v1', state
    assert state['model']['maxTokens'] == 4096 and state['thinkingLevel'] == 'low', state
    assert state['steeringMode'] == state['followUpMode'] == 'one-at-a-time', state
    assert state['autoCompactionEnabled'] and state['messageCount'] == 0, state
    run = subprocess.run([pi, '--agent-dir', str(agent), '--offline', '--no-approve', '--no-session', '--model', 'fixture/second', '--mode', 'rpc'], cwd=root, env=env, text=True, input=json.dumps(calls[0])+'\n', capture_output=True, check=True, timeout=45)
    selected = next(r['data'] for line in run.stdout.splitlines() if (r := json.loads(line)).get('id') == 'state' and r.get('success'))
    assert selected['model']['id'] == 'second' and selected['model']['maxTokens'] == 8192, selected
    assert selected['thinkingLevel'] == 'high', selected
    print('Native RPC: preserved user model, cap, effort, steering, compaction usage and skill discovery checks passed (no model request).')
