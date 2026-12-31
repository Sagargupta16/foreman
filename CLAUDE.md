# CLAUDE.md

> Stacks on the workspace root `CLAUDE.md`, which loads by itself. Only what the code does not show.

Public Claude Code plugin `foreman`: splits a task into subtasks, routes each to an agent type and model, runs them in dependency waves and verifies once. A second skill writes and lints agents. The repo is its own plugin marketplace.

## Run and check

```
pip install -r requirements-dev.txt
python scripts/check.py
python -m pytest -q
ruff check .
ruff format --check .
python skills/dispatch/scripts/plan.py check examples/feature-plan.json
npx -y @sagargupta1610/skillcheck@0.2.5 lint skills
claude plugin validate .
claude plugin eval . --scaffold --allow-tools Bash Write Edit   # real models, costs tokens, only when asked
```

To run a compiled Workflow offline against mock agents:

```
python skills/dispatch/scripts/plan.py workflow examples/feature-plan.json --out .scratch/feature.js
node tests/workflow_harness.mjs .scratch/feature.js build-api   # build-api fails once
```

`claude plugin validate .` passes with two expected warnings (this CLAUDE.md is not plugin context, and the plugin has no icon), so `--strict` fails.

## Not visible in the code

- `skills/dispatch/routing.json` is the one source of truth for kind, agent, model, effort and tool profile. An agent file must match it (`check.py` FC009), so change both together.
- `rates` in `routing.json` are Anthropic list prices read on `rates.read`; re-read the pricing page before changing them. A run on a model with no rate key logs tokens but no cost, and says so.
- The README figure (`docs/how-it-works/*.svg`) is drawn from data written into `scripts/how_it_works_svg.py`. A change to `routing.json`, the agent roster or `examples/feature-plan.json` needs the same change there and a rerun; never hand-edit the SVGs.
- The install picture (`docs/readme/install-*.svg`) is drawn by `scripts/install_svg.py`, which reads the manifests, agents, skills, routing and example plan and stops when they no longer fit; rerun it after a change to any of them, never hand-edit the SVGs.
- Every PR adds a `CHANGELOG.md` entry under a concrete version; a release also bumps the version in both manifests.

## Gotchas

- Plugin agents ignore `permissionMode`, `hooks`, `mcpServers` and `initialPrompt`. `claude plugin validate` does not warn; `scaffold.py lint` does (FA005).
- The Agent tool's per-call `model` beats the agent file's `model`; dispatch routes each subtask through that.
- dispatch sets `model: sonnet` in its frontmatter, which holds for one turn. Subagents start in the background unless the call asks to wait: `claude -p` and the Agent SDK have `run_in_background`, which dispatch sets to `false`; interactive sessions have no such parameter unless `CLAUDE_CODE_FORK_SUBAGENT=0`, so later turns there run on the session's model (sub-agents docs, 2026-11-11).
- The capture hook reads two things that are not documented: one transcript line per content block repeats `message.id` and `usage` (count once per id), and the subtask id comes from `agent-<id>.meta.json`, with the brief's `id:` line as fallback.
- Replay a saved hook payload with `CLAUDE_PLUGIN_OPTION_CAPTURE_RUNS=true FOREMAN_CAPTURE_LOG=<file> python hooks/capture.py < payload.json`. In a `claude -p --plugin-dir .` run, turn the option on with `--settings` holding `{"pluginConfigs": {"foreman@inline": {"options": {"capture_runs": true}}}}`.
- A live test run needs its demo repo outside this folder, because every agent edit under a loaded plugin directory is denied in `-p` mode. With foreman also installed at user scope, pass `--settings` with `{"enabledPlugins": {"foreman@foreman": false}}`. From the Desktop app, `claude -p` has to run in a terminal tab.
- Templates under `skills/new-agent/assets/` use `string.Template`, so a literal `$` is `$$`.
- The Workflow template is a Python string (`WORKFLOW_JS` in `plan.py`): `\\n` there becomes `\n` in JS. Workflow scripts may not call `Date.now()`, `Math.random()` or `new Date()` without arguments.

## Rules here

- Written for public release: skill and agent bodies say "the user", with no personal names and no home paths (author and owner fields excepted).
- Skill frontmatter: `name` equals the folder, `description` is a `>-` block with "Use when" triggers and no unquoted `: `.
