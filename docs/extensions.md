# Optional extension candidates

No external package is enabled by the baseline. [Dynamic Workflows](dynamic-workflows.md) is an optional pinned pilot, not a default package. Pi packages execute with the
agent's local privileges; review source, pin a release/commit, and test in a
separate agent directory before approval. Prefer one additional capability at
a time, not a bundle. See [Pi security](https://github.com/earendil-works/pi/blob/v1.11.0/packages/coding-agent/docs/security.md).

| Candidate | Potential benefit | Acceptance before adoption |
| --- | --- | --- |
| [Plannotator](https://github.com/backnotprop/plannotator) | Visual plan sign-off | Plan review works in Pi/Paseo; no implicit execution after preview |
| [pi-lens](https://github.com/apmantza/pi-lens) | LSP navigation and diagnostics | Python, C++, Rust diagnostics match existing tooling; no duplicated context |
| [hashline](https://github.com/quangdang46/hashline) | Anchor edits against exact file contents | Stale edits rejected; same files/tests pass without extra regressions |
| [pi-subagents](https://github.com/nicobailon/pi-subagents) | Independent workers outside Paseo | Explicit dispatch, clean worktree ownership, visible usage and cancellation; avoid alongside Paseo orchestration |
| [pi-rtk-optimizer](https://pi.dev/packages/pi-rtk-optimizer) | Reduce verbose command output | Retains distinct errors, exact exit codes, and proof needed by acceptance |

First pilot: compare native Pi against pi-lens on one real OMH/NMD task with the
same model, effort and commit. Plannotator is the next candidate if visual plan
review is useful. Defer memory, auto-compaction replacements and worker swarms.
