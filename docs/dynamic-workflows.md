# Dynamic Workflows (opt-in)

Use [QuintinShaw Dynamic Workflows 3.18.0](https://github.com/QuintinShaw/pi-dynamic-workflows/releases/tag/v3.18.0) with Pi 1.11.0. OMH remains the source of engineering rules and Paseo manages remote sessions. Do not install a second subagent orchestrator for the same job.

## Install

From the checkout, run `python3 --version` and `pi --version` first. Follow the
[interpreter guidance](../README.md#install) for all Python commands below.
Close Pi before applying and review the package before installing it.
Prefer an isolated account or container for untrusted code.

Choose one profile and use the same selector for setup, Pi package commands,
and Pi launches (including Paseo). `plan --workflows` and `check --workflows`
are read-only: they show the absolute workflow settings path and changed field
names, not values. Confirm the path before applying. Setup only merges
preferences; `pi install` installs the pinned extension and its skills.

### Default profile

With `PI_CODING_AGENT_DIR` unset and no `--agent-dir` flag, Dynamic Workflows
reads `~/.pi/workflows/settings.json`.

```sh
unset PI_CODING_AGENT_DIR
python3 setup.py plan --workflows
python3 setup.py apply --workflows
python3 setup.py check --workflows
pi install npm:@quintinshaw/pi-dynamic-workflows@3.18.0
```

### Trial in a separate profile

Choose a fresh absolute directory. With `PI_CODING_AGENT_DIR` set or
`--agent-dir` passed, Dynamic Workflows reads `<agent-dir>/workflows/settings.json`.
Explicitly selecting `~/.pi/agent` therefore uses
`~/.pi/agent/workflows/settings.json`, **not** the default workflow settings path.

```sh
export PI_CODING_AGENT_DIR="/absolute/path/to/test-agent"
python3 setup.py plan --workflows
python3 setup.py apply --workflows
python3 setup.py check --workflows
pi install npm:@quintinshaw/pi-dynamic-workflows@3.18.0
```

In PowerShell, set `$env:PI_CODING_AGENT_DIR = 'C:\path\to\test-agent'` or,
for the default profile, clear it with
`Remove-Item Env:PI_CODING_AGENT_DIR -ErrorAction SilentlyContinue`.
To use the flag instead of the environment variable, pass `--agent-dir <dir>`
to every `setup.py` command and immediately after `pi` in every Pi command
(for example, `pi --agent-dir <dir> install ...`). Pi 1.11.0 sets
`PI_CODING_AGENT_DIR` internally when given the flag.

## Verify in Pi

In the same shell and with the same profile selector as above:

```sh
pi list
pi --offline
```

`pi list` shows the package entry; it does not prove the running session loaded
it. Restart Pi as above, or use `/reload` in a session already using that
profile. Confirm `/workflows` and `/workflows-trigger` appear in slash-command
completion. `/workflows` should open the workflow navigator, and
`/workflows-trigger status` should report `Workflows keyword trigger is off`.
If the commands are missing, check for extension load errors. If the trigger
is on, compare the launch selector with the path shown by
`python3 setup.py check --workflows` and check for project overrides. Do not
supply a real API key for offline checks: `--offline` suppresses automatic
network activity but does not prevent provider requests from model prompts.

The pilot disables keyword activation and standing orchestration effort,
sets concurrency to two, no automatic recoverable retries, a five-minute
per-child timeout and a soft 120,000-token budget. Explicitly cap total children
per run (e.g. four); the extension's own default is much larger. The budget is
not an API billing limit. Use explicit full provider/model IDs for workers;
implicit inheritance can fall back to a different configured model. Child host
extensions and full transcript persistence are off by default. Workflow and
agent tool restrictions are not an OS sandbox.

## A bounded review example

Copy `agents/delivery-readonly.md` into the profile's `agents/` directory and
both `workflows/review-delivery.json` and `workflows/review-delivery.js` into
the active workflow home's `saved/` directory
(`~/.pi/workflows/saved/` or `<agent-dir>/workflows/saved/`). Create those
directories if needed, and do not overwrite existing files. The JSON manifest
loads the sibling script; a bare script is not a saved workflow. Restart Pi
(or reload it) and check that `/review-delivery` is discoverable. A project-local
saved workflow with the same name takes precedence: check the source before
running. Check that a trusted project's `.pi/agents` does not shadow the read-only role. Missing or
shadowed role definitions must be corrected before launch: the extension can
otherwise fall back to default tools. The lead verifies the exact Git HEAD and
supplies the acceptance criteria. Explicitly request:

> Run the saved review-delivery workflow using the workflow tool by name, with
> args.head set to the exact commit, args.criteria set to the full acceptance
> criteria, args.inspectModel and args.reviewModel set to my chosen full
> provider/model references, maxAgents 4, concurrency 2, and agentRetries 0.

The saved slash command is discoverable, but use the workflow tool for this
example: it accepts the complete criteria string and explicit run limits
rather than the slash command's whitespace-separated arguments.

The workflow requires the caller to supply both worker model references
(with optional thinking suffixes, such as `:high`). It does not select or
configure a default model or provider. Missing, mismatched, or rejected
evidence never becomes PASS.
Even PASS is advisory: the lead verifies actual test/CI results at the current
candidate SHA. No worker commits, pushes, merges, deploys or releases. Use OMH
`long-running-task`/`orchestrate-subagents` for staged implementation and
integration, not a second automatic merge loop. Do not use a model verdict as
a test gate. If files or HEAD change, begin a fresh run rather than replaying
judgments; the extension's positional journal does not hash external inputs.
Any human approval checkpoint in a future workflow must fail closed in headless
mode (`headless: "abort"`); do not use the default consent behavior.

## Acceptance and recovery

### Offline tests

Run the [pinned CI dependency install and smoke commands](../README.md#validate)
from the checkout. `tests/smoke_workflows.py` uses the checkout's `node_modules`;
`pi install` only installs into a Pi profile and does not satisfy this requirement.

The smoke test loads the extension and saved example into native Pi RPC and
checks command discovery. It exercises the SDK with synthetic workers for
concurrency, bounded retries, model selection intent, role tools, replay and
evidence refusal. It never sends a model prompt or checks your active profile.

### Manual checks

A synthetic PASS is not real code review. Verify actual provider/model routing,
billing, interruption recovery, and Paseo progress separately. Use one harmless
worker, confirm the actual provider/model and fee attribution, then pause/resume
with a saved candidate and verify stale evidence is rejected. Only one workflow
engine should dispatch children. In Paseo, check workflow progress and child
status after reconnecting; native Pi RPC registration is not proof of adapter
presentation. See the upstream [RPC progress contract](https://github.com/QuintinShaw/pi-dynamic-workflows/blob/v3.18.0/docs/workflow-progress.md).

To opt out, use `pi remove npm:@quintinshaw/pi-dynamic-workflows@3.18.0` with the
same profile; the ordinary setup does not load this extension. Preserve existing
workflow state if you want to resume later; remove only your example files if
not needed. No global shell, OMH or Paseo configuration is changed by the pilot.
