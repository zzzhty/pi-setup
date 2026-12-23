# Pi Setup

A lean, steering-first Pi configuration for software engineering with
[Oh My Harness (OMH)](https://github.com/zzzhty/oh-my-harness) and optional
[Paseo](https://paseo.sh/docs/providers/pi) orchestration.

## Design

| Layer | Responsibility |
| --- | --- |
| Pi | Native coding tools, models, session tree, context and usage reporting |
| OMH | Shared instructions, engineering skills, SOPs, review and verification |
| Paseo (optional) | Workspaces, agent coordination and remote sessions |
| Project | Actual build/test commands, architecture, specialist skills and acceptance |

The setup ships no copied OMH skills, custom system prompts, model-driven
memory, or third-party extensions by default. An opt-in [Dynamic Workflows profile](docs/dynamic-workflows.md) adds coded orchestration. Add capabilities only when a real task
shows a missing capability. See [workflow](docs/workflow.md) and
[extension shortlist](docs/extensions.md).

## Install

Requires Node.js 22.19+ and Python 3.11+. The baseline is tested against
Pi 1.11.0. Install Pi using your preferred user-level npm installation:

```sh
npm install -g --ignore-scripts @earendil-works/pi-coding-agent@1.11.0
python3 --version
pi --version
```

On Windows use `python` (or `py -3`) instead of `python3`. If your Python is
older than 3.11, check an already installed Python 3.11+ by its absolute path
(for example, `/absolute/path/to/python3.11 --version`). Use that same
executable path for every subsequent Python command. You do not need to
change your system's default Python.

```sh
git clone https://github.com/zzzhty/pi-setup.git
cd pi-setup
python3 setup.py plan
python3 setup.py apply
python3 setup.py check
```

The script uses `PI_CODING_AGENT_DIR` or `~/.pi/agent`. To test in isolation,
pass `--agent-dir /absolute/path/to/test-agent` to every setup command; in Pi
pass `--agent-dir` with that same path. In a fresh profile use OMH's
`--skills-root /absolute/path/to/test-agent/skills` with a separate OMH home
and launcher directory. No host configuration is applied automatically.

`plan` only lists changed field names, `apply` merges those fields into existing
JSON objects, and `check` exits nonzero if the desired fields differ. Existing
unrelated settings and user-installed extensions are left alone. The default
tool list is intentionally replaced. Models, providers, default model, model
scope, and thinking levels remain under the user's control. The setup adds the
official `$schema` to `models.json` for editor validation and completion;
existing provider definitions are preserved, and missing providers are
initialized as an empty object. Authentication files are never read or written.
The MCP built-in is disabled, not user extensions. The script refuses linked
managed config files and malformed or ambiguous JSON (duplicate keys and
non-finite numbers).
Close Pi before applying. Keep private backups of the existing JSON
files (including workflow settings if you opt in) to restore your previous
settings; deleting or restoring them is a manual operation. Each file write is individually atomic, not a single
transaction: rerun `plan` after interruption. No auth, session, skill, shell or
Paseo files are read or written. Existing extensions and trusted project settings
can override these preferences; use a clean profile for a controlled comparison.

## OMH integration

For a current OMH installation containing Pi support, inspect and refresh only
its Pi target (not the other installed harnesses):

```sh
omh plan --operation refresh --harness pi
omh refresh --harness pi
omh status --harness pi
```

If you need a fresh OMH installation or wish to track its main branch, follow
[OMH installation and development-mode instructions](https://github.com/zzzhty/oh-my-harness#managed-updates).
OMH owns the skill directory and adjacent `AGENTS.md`; this setup does not
replace either. Keep project-specific guidance in each project's own files.

## OpenAI API credits

Select OpenAI **API-key authentication**, not ChatGPT/Codex OAuth, and use a
project key from the eligible OpenAI organization. Use Pi's `/login` or pass
`OPENAI_API_KEY` from a private credential environment. Do not put credentials
into this repository or shell history. Stored OpenAI credentials take priority
over environment variables; use a clean profile if the existing login is unclear.
If using OpenAI API credits, confirm the selected model actually uses the eligible
API endpoint rather than a custom gateway. Check the [credit terms](https://developers.openai.com/api/docs/guides/chatgpt-api-credits)
and the organization's usage dashboard for actual credit eligibility and balance.
The Pi session cost is an estimate of billed API use, not the remaining balance.

Choose a provider and model using Pi's `/model` and `/thinking` controls.
For custom providers, configure `models.json` following the
[Pi model configuration](https://github.com/earendil-works/pi/blob/v1.11.0/packages/coding-agent/docs/models-configuration.md).
No model, output cap, or provider is preset by this setup. Automatic compaction
reserves 32,768 tokens. Cache warming is intentionally off (including idle refreshes) until actual usage shows a useful
tradeoff. Pi reports cache misses and compaction costs. Use `/session` and the
built-in footer to inspect token and cost estimates; `/thinking` changes effort.
Changing a cap does not prepay or reserve that many output tokens.

## Work with Paseo

Start `pi` in a trusted repository, or choose Pi in the Paseo agent picker on
a daemon host that can launch it. Ensure the daemon can access the same agent
directory and credential source; terminal environment variables are not
necessarily present in a background daemon. Native sessions retain their
model and effort on resume. No custom RPC wrapper or second orchestration
framework is needed. Pi project trust is **not** a command approval or sandbox;
use an isolated account/container for unfamiliar projects and sensitive systems.

## Validate

From the checkout, use the pinned test dependencies from [CI](.github/workflows/ci.yml):

```sh
python3 -m unittest discover -s tests
npm ci --ignore-scripts
python3 tests/smoke_pi.py
python3 tests/smoke_workflows.py
```

The npm step installs locked test dependencies into the checkout's `node_modules`,
not into a Pi profile. The tests run offline in temporary profiles and never
send a model prompt. `smoke_pi.py` checks preservation of user-selected
models and effort, native skill discovery, and usage commands. See
[workflow acceptance and recovery](docs/dynamic-workflows.md#acceptance-and-recovery)
for what the workflow smoke proves and what still requires a manual check.

## License

[MIT](LICENSE)
