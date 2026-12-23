# Daily workflow

1. Open the repository or a dedicated worktree. Confirm the current branch and
   intended acceptance before editing.
2. Choose a model and effort suitable for the task; use stronger reasoning
   when difficult architecture or independent review warrants it. Use OMH's
   `sharpen` or `reframe` when refining a task, then explicitly decide whether
   to execute the preview.
3. Use the project's own verification entry points, OMH `minimality` and
   `prune-checks` to avoid redundant acceptance; keep distinct gates.
4. For substantial changes, use OMH `long-running-task` and
   `orchestrate-subagents` when delegation is requested. With Paseo, assign
   bounded worktrees, verify each result at its exact commit, and integrate
   only after review and checks. No automatic worker swarm or merge loop.
5. Keep current rules in SOP/ADR, project-specific skills in the project, and
   reusable lessons only when they change future behavior. Use Git or existing
   evidence records for history; do not inject run logs into every session.
6. Review the final diff and test results. Commit with the configured human
   identity and English Conventional Commit message, without automatic AI
   attribution. Follow the repository's PR and authorization requirements.

## Native controls

- `/model`, `/thinking`, `/scoped-models`: select models and effort.
- Enter steers an active agent; Alt+Enter queues a follow-up. Both queues are
  delivered one item at a time in this profile.
- `/tree`, `/compact`, `/session`: inspect session branches, compact explicitly
  if needed, and see usage. Continue with `pi --continue` or choose a session
  with `pi --resume`.
- For a separate read-only model review, start a fresh session in the target
  worktree using native read/search/list tools:

  ```sh
  pi --model "$REVIEW_MODEL" --no-extensions --no-mcp --no-approve --tools read,grep,find,ls
  ```

  Set `REVIEW_MODEL` to your chosen full provider/model reference before running.
  This reduces the exposed tool surface, but is not operating-system isolation.
  Supply the diff or exact paths and acceptance criteria rather than the
  implementer's verdict. Do not use a review session to execute a repair.

## API efficiency

Prefer stable instructions, one focused change at a time, and native session
continuation. Avoid loading giant logs and entire historical repositories into
the prompt. Use the native tool output and context estimates before adopting a
compression extension. Cache hits depend on actual provider requests and cache
lifetime, not merely on resuming the same session. Compare accepted tasks using
input, cached input, reasoning/output, tool failures, time and actual API cost.
