# foreman

A Claude Code plugin that splits a task into subtasks, gives each one to an
agent that fits it, and picks Haiku, Sonnet, Opus or Fable for each by the kind
of work. The agents run in waves, and the result is checked once at the end. A
second skill writes and checks new agents in the same format.

<p>
<picture>
  <source media="(max-width: 1011px) and (prefers-color-scheme: dark)" srcset="docs/readme/install-dark-phone.svg">
  <source media="(max-width: 1011px)" srcset="docs/readme/install-light-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/install-dark.svg">
  <img src="docs/readme/install-light.svg" width="880" alt="Left, a terminal: claude plugin install foreman --marketplace Sagargupta16/foreman adds the marketplace and installs the plugin. Now there are 2 skills, dispatch and new-agent, and 10 agents: scout and mechanic on Haiku; researcher, builder, writer, reviewer and verifier on Sonnet; architect and debugger on Opus; specialist on Fable. Right, Claude Code: someone types /foreman:dispatch Add CSV export to the users API and a download button on the users page. The skill loads and prints its plan: 6 subtasks in 3 waves. Wave 1 is map, for the scout on Haiku. Wave 2 is build-api and build-ui, for two builders on Sonnet. Wave 3 is docs for the mechanic on Haiku, review for the reviewer and verify for the verifier, both on Sonnet. The result is ok, before any agent starts.">
</picture>
</p>

```bash
claude plugin install foreman --marketplace Sagargupta16/foreman
```

Start a new session and give `/foreman:dispatch` a task. The plan comes first:
which agent does what, on which model, in which wave. A small task that is one
unit of work gets no agents and is done inline, because delegation costs tokens.

**[How a task runs](#how-a-task-runs)** | **[The agents](#agents)** | **[Install, update, remove](#install)** | **[Use](#use)** | **[Run log](#run-log-and-tune-hints)** | **[Make your own agents](#make-your-own-agents)**

## How a task runs

<p>
<picture>
  <source media="(max-width: 1011px) and (prefers-color-scheme: dark)" srcset="docs/how-it-works/how-it-works-dark-mobile.svg">
  <source media="(max-width: 1011px)" srcset="docs/how-it-works/how-it-works-light-mobile.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works/how-it-works-dark.svg">
  <img src="docs/how-it-works/how-it-works-light.svg" width="880" alt="One foreman run of the example feature plan, step by step: request, plan, check, waves, verify, log. The feature template splits the request into 6 subtasks, and plan.py check passes it with 3 waves before any agent starts. Wave 1 runs the scout on Haiku. Wave 2 runs two builders on Sonnet in parallel; build-ui stops short and reruns once on Sonnet at higher effort, while a subtask that is wrong after a real try would go one tier up to Opus. Wave 3 runs docs on Haiku and review and verify on Sonnet. Opus and Fable are not needed in this plan. The foreman checks file ownership, runs the tests once, reads the full diff, and writes each outcome to the run log for tune hints.">
</picture>
</p>

1. **The plan comes from a template.** Each subtask gets a goal, the files it
   may write, what it waits for and the one check that proves it.
2. **A script checks the plan before any agent starts.** Two agents in one wave
   that own the same file, a missing check or a model changed without a reason
   stop it.
3. **Each wave runs in parallel**, and its results feed the next one. A subtask
   that fell short gets one more try, with more effort or on a larger model.
4. **The foreman checks the result once**: the project's own test command, the
   full diff, and which files each agent changed.

The picture plays the plan from the first picture,
[examples/feature-plan.json](examples/feature-plan.json), as `plan.py check`
routes it. The build-ui rerun is staged to show what happens after a failure.

<details>
<summary><b>All eight steps</b></summary>

1. **Qualify.** One file, a handful of tool calls, or parts that each need the
   previous part's full context: no agents.
2. **Template.** Pick the closest of seven task templates.
3. **Plan.** Fill subtasks: goal, the files each may write (`owns`), what it
   waits for (`after`), the one check that proves it (`verify`).
4. **Route.** Each kind of work has a default agent, model and effort. A
   change of agent or model needs a written reason, and the checker warns
   past two subtasks on the top tier.
5. **Check.** `plan.py check` rejects overlapping file ownership inside a
   wave, read-only agents that own files, writers that own nothing, cycles,
   missing checks and silent model changes, then prints the waves.
6. **Run.** Each wave goes out as parallel Agent calls with `model` and
   `effort` set per subtask; results feed the next wave. A subtask that
   stopped short reruns once at higher effort; one that tried and was wrong
   reruns once a tier up.
7. **Verify once.** The project's own check runs one time, the foreman reads
   the full diff, and the report says how each result was checked.
8. **Log.** Each subtask's outcome goes to the run log, which `plan.py stats`
   turns into a success table and tune hints.

</details>

<details>
<summary><b>Which model runs the foreman itself</b></summary>

When you type `/foreman:dispatch`, that turn runs on Sonnet (`model: sonnet`
in the skill): following a written procedure is Sonnet work by foreman's own
rule, and the judgement calls go to the architect and debugger on Opus. In the
v0.1 demo run, an Opus coordinator was 98% of the cost (0.90 of 0.92 USD) while
the Haiku agents did the edits.

When Claude loads the skill by itself, the session keeps its own model, and the
same can happen in plan mode and auto mode
([skills docs](https://code.claude.com/docs/en/skills#frontmatter-reference),
read 2026-12-31).

The skill's model holds only for that one turn, so where the agents' reports
come back decides which model integrates them:

| session | agents run | integration runs on |
| --- | --- | --- |
| `claude -p`, Agent SDK | in the background unless the call asks to wait; dispatch asks (`run_in_background: false`), so the turn waits | Sonnet |
| interactive terminal, VS Code, desktop app | in the background; reports arrive in later turns | the session's model |

Agents start in the background everywhere. In `claude -p` and the Agent SDK
the coordinator can wait for them, and since 0.3.1 dispatch asks it to. A
0.3.0 run in `claude -p` (Claude Code 2.1.322) did not ask: all three agents
started in the background and the turns after the wave ran on Opus. A 0.3.1
run on the same version kept both of its waves in the foreground and every
turn on Sonnet (four Sonnet subtasks, 0.61 USD in total).

For an interactive run on Sonnet end to end, switch the session with
`/model sonnet` first, or set `CLAUDE_CODE_FORK_SUBAGENT=0` so the turn can
wait for its agents ([sub-agents docs](https://code.claude.com/docs/en/sub-agents.md#run-subagents-in-foreground-or-background),
read 2026-12-31).

</details>

## Agents

| agent | model | effort | job |
| --- | --- | --- | --- |
| [`foreman:scout`](agents/scout.md) | haiku | low | find files, call sites, counts (read-only) |
| [`foreman:mechanic`](agents/mechanic.md) | haiku | low | exact edits and commands the brief spells out |
| [`foreman:researcher`](agents/researcher.md) | sonnet | medium | primary-source research with cited rows (read-only) |
| [`foreman:builder`](agents/builder.md) | sonnet | medium | a specified code change in the files it owns |
| [`foreman:writer`](agents/writer.md) | sonnet | medium | docs and changelogs checked against the code |
| [`foreman:reviewer`](agents/reviewer.md) | sonnet | high | findings with file:line and a trigger (read-only) |
| [`foreman:verifier`](agents/verifier.md) | sonnet | medium | reproduce claims with its own commands (read-only) |
| [`foreman:architect`](agents/architect.md) | opus | high | approach, tradeoffs, lanes with disjoint files (read-only) |
| [`foreman:debugger`](agents/debugger.md) | opus | high | reproduce, root cause, the fix and its files (read-only) |
| [`foreman:specialist`](agents/specialist.md) | fable | high | one tangled unit end to end: investigate, decide, change, prove |

"Read-only" means no Edit or Write tool. Those agents still have Bash, so it
is an instruction backed by your permission settings, not a sandbox (see
[SECURITY.md](SECURITY.md)).

The rule behind the tiers: Haiku when the brief can spell out the exact
steps, Sonnet when the goal is clear and the agent picks the steps, Opus when
the agent has to work out what the goal means, Fable when one long chain of
hard reasoning has to stay in one head. A subtask moves up a tier for
ambiguity, high stakes or a failed attempt, and down when it repeats a proven
recipe. Every agent ends with the same return block (`id`, `status`,
`changed`, `result`, `verified`, `open`), so integration is mechanical.

### Where Fable fits

<details>
<summary><b>The exception in a plan: three ways a subtask gets there</b></summary>

Fable reaches a subtask three ways: a `solve` subtask (a unit that cannot be
split, such as a parser rewrite or a concurrency fix, goes to the specialist
whole), the failure ladder (a `design` or `debug` that was still wrong on Opus
reruns on Fable), or a route change with a written reason. The plan checker
warns past two Fable subtasks. It is never the coordinator: Anthropic measured
Fable as an orchestrator at 19% more cost than Opus for about the same score,
and advises starting with Opus and keeping Fable for demanding reasoning and
long-horizon work ([cost and intelligence guide](https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence),
read 2026-12-31).

</details>

## Templates

| template | steps (`*` fans out, `?` skippable) |
| --- | --- |
| feature | map > design? > build* > docs? > review > verify |
| bugfix | map? > diagnose > fix > verify |
| refactor | map > design? > apply* > verify |
| migration | map > pilot > batch* > verify |
| research | lane* > verify |
| review | map > lens* > verify |
| docs | map > write* > verify |

[examples/feature-plan.json](examples/feature-plan.json) is a filled plan;
`python skills/dispatch/scripts/plan.py check examples/feature-plan.json`
prints its three waves.

## Install

<details open>
<summary><b>Claude Code, one line</b></summary>

```bash
claude plugin install foreman --marketplace Sagargupta16/foreman
```

This needs Claude Code 2.1.292 or later. It ends with `1 userConfig option not
yet set`. That is the recorder below: it is optional and off by default. Start
a new session, or run `/reload-plugins` in one that is already open.

The plan checker needs Python 3.12 or later. Without Python, dispatch checks
the same rules by hand and says so.

</details>

<details>
<summary><b>Inside a session, or on an older version</b></summary>

```text
/plugin marketplace add Sagargupta16/foreman
/plugin install foreman@foreman
```

</details>

<details>
<summary><b>Turn on the recorder (optional)</b></summary>

`capture_runs` writes one line per finished foreman agent, so the run log knows
tokens and cost. [Record agent runs automatically](#record-agent-runs-automatically)
says what it stores. In a session:

```text
/plugin configure foreman@foreman
```

Or set it while you install:

```bash
claude plugin install foreman --marketplace Sagargupta16/foreman --config capture_runs=true
```

</details>

<details>
<summary><b>Try it from a clone, without installing</b></summary>

```bash
git clone https://github.com/Sagargupta16/foreman
claude --plugin-dir ./foreman
```

</details>

<details>
<summary><b>Update</b></summary>

```bash
claude plugin update foreman@foreman
```

Then start a new session or run `/reload-plugins`. Claude Code does not update
plugins from a marketplace like this one by itself, unless you turn that on
under `/plugin`, **Marketplaces**
([docs](https://code.claude.com/docs/en/plugins/install#keep-plugins-updated)).

</details>

<details>
<summary><b>Remove</b></summary>

```bash
claude plugin uninstall foreman@foreman
claude plugin marketplace remove foreman
```

Your run log stays in `~/.claude/foreman/`. Delete that folder if you do not
want it.

</details>

<details>
<summary><b>Codex, Grok Build (formerly Cursor), GitHub Copilot or another agent</b></summary>

foreman works in Claude Code only. `npx skills add Sagargupta16/foreman` would
copy the two skills, but not the ten agents that `dispatch` launches, and the
plan names Claude models for Claude Code's Agent tool. So there is no install
command for other agents here.

What does work anywhere is the plan checker: `plan.py` is one Python script
that reads a plan as JSON and tells you what is wrong with it.

</details>

## Use

```text
/foreman:dispatch add CSV export to the users API and a download button on the users page
/foreman:new-agent agent migration-auditor
```

Both skills also load on their own when a request matches: "split this up",
"use subagents", "which model should do which part" for `dispatch`; "create
an agent", "make an agent plugin", "why is my agent ignored" for `new-agent`.

To see the plan before anything runs, say so in the request: dispatch then stops
after the check and waits for your go.

## Run log and tune hints

After each run the foreman appends one line per subtask to
`~/.claude/foreman/runs.jsonl` (or `$FOREMAN_LOG`), and `plan.py stats` reads
it back:

```bash
python skills/dispatch/scripts/plan.py stats            # this project
python skills/dispatch/scripts/plan.py stats --all      # every project
python skills/dispatch/scripts/plan.py stats --days 30  # the last 30 days
```

The path is from a clone of this repo. "This project" is the folder you run it
in; `plan.py --project <folder> stats` names another one.

<details>
<summary><b>What a line holds, and when a hint appears</b></summary>

Each line has the kind, agent, model, the route's model, status, attempts,
final model, whether it was verified, tokens, and one line on why a subtask did
not finish. The log keeps its newest 5,000 lines.

`stats` groups them by kind and model, names the kinds with no logged run,
flags a pairing whose done rate over the last 7 days moved 10 points or more
from its 30 day rate, and lists the latest failure reasons. Once a pairing has
five or more subtasks it prints hints: raise a kind's effort when over 30%
finished only after a rerun at higher effort, raise it a tier when under 70%
finish on its route's model or over 30% escalate, lower it when 90% or more
finish verified one tier below. Hints are suggestions; applying one is your call
(`scaffold.py register`, or `.claude/foreman/routing.json`).

</details>

### Record agent runs automatically

Turn on the plugin option **Record foreman agent runs** (`capture_runs`) and a
hook writes one line per finished foreman agent. It stores no prompt and no
result text. Set it with `/plugin configure foreman@foreman`, in `/config`, or
while you install.

<details>
<summary><b>What it records and how the cost is estimated</b></summary>

A `SubagentStop` hook writes to `~/.claude/foreman/agents.jsonl`: the model
that ran, duration, tool calls and token counts, read from the agent's own
transcript. `plan.py log` matches those lines to subtasks by the Agent call's
description, which dispatch sets to the subtask id, and fills usage, whether
the call waited and an estimated cost for each, so the log no longer depends on
what the coordinator remembered to write down, and `stats` gains a cost per
verified result. The estimate uses the list prices under `rates` in
[`routing.json`](skills/dispatch/routing.json) (read 2026-12-29); your provider
or plan may bill differently. The hook is off by default, needs Python 3 on
PATH and a POSIX shell (Git Bash on Windows), and does nothing without them.

</details>

## Big plans as Workflows

```bash
python skills/dispatch/scripts/plan.py workflow plan.json --out /tmp/foreman-feature.js
```

A checked plan compiles into a Claude Code Workflow script. dispatch offers this
for plans over 20 subtasks or when you ask for a workflow, and runs it only on
your yes.

<details>
<summary><b>What the script does</b></summary>

Waves run in order, each wave's subtasks in parallel through `agent()` with the
plan's agent type, model and effort, and a JSON schema for the return block. The
failure ladder is in code: a subtask that stopped short reruns once at high
effort, a failed one once a tier up, a blocked one waits for you. Dependents of
an unfinished subtask are marked skipped.

</details>

## Extend it per project

- `.claude/foreman/routing.json` routes a kind to your own agent or adds a
  kind (`scaffold.py register` writes it).
- `.claude/foreman/templates/*.json` adds task templates; a name that matches
  a built-in one replaces it.

## Make your own agents

`/foreman:new-agent` writes an agent file (project, user or plugin scope) or a
plugin skeleton: manifest, marketplace entry, agents, an optional skill that
launches them, README, changelog and license. Its linter reports what Claude
Code drops without a warning. Measured on Claude Code 2.1.312 and again on
2.1.358: `claude plugin validate` passed an agent file with a `:` in its name,
`model: gpt-5`, `effort: extreme`, `color: magenta`, an `allowed-tools` key
and `permissionMode` in a plugin agent. `scaffold.py lint` reports each one.

## Notes

- **Cost.** Anthropic measured multi-agent systems at about [15 times the
  tokens of a chat](https://www.anthropic.com/engineering/multi-agent-research-system).
  foreman spends them on the parts that need them: scouts and mechanics run
  below Opus, so does the turn you start with `/foreman:dispatch`, and the
  report shows the model mix.

<details>
<summary><b>Providers, Fable, effort and one forced model</b></summary>

- **Provider aliases.** The Agent tool takes `haiku`, `sonnet`, `opus` and
  `fable`. On Amazon Bedrock, Google Cloud's Agent Platform and Microsoft
  Foundry, `haiku` still resolves to Haiku 4.5 instead of Haiku 5.5 unless
  `ANTHROPIC_DEFAULT_HAIKU_MODEL` is set. `sonnet` is Sonnet 5.6 there since
  Claude Code 2.1.354; some regions keep an older one, and
  `ANTHROPIC_DEFAULT_SONNET_MODEL` picks it
  ([model docs](https://code.claude.com/docs/en/model-config#model-aliases),
  read 2026-12-31).
- **Fable.** List price is $8 / $40 per million tokens against $4 / $20 for
  Opus 5.6 ([pricing](https://platform.claude.com/docs/en/about-claude/pricing),
  read 2026-12-31). Depending on the plan it bills to usage credits, and
  `claude -p` bills it without asking. A request its safety classifiers flag
  (mostly cybersecurity and biology) reruns on an older Opus model, as it does
  from Opus 5.6, so a larger model does not get past a refusal. No Fable on
  your provider or plan: set `"ladder": ["haiku", "sonnet", "opus"]` and route
  `solve` to opus in `.claude/foreman/routing.json`.
- **Effort.** A subagent on a different model from the session does not
  inherit the session's effort, so every agent file sets `effort`. The
  Agent tool also takes `effort` per call (Claude Code 2.1.292 and later),
  which is how a rerun at higher effort is launched.
- **Forced model.** With `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1`, one model runs
  every subagent and foreman's routing has no effect.

</details>

## Layout

<details>
<summary><b>Show the files</b></summary>

```text
.claude-plugin/        plugin.json and marketplace.json (versions must match)
agents/                the ten agent types
skills/dispatch/       SKILL.md, routing.json, templates/, references/, scripts/plan.py
skills/new-agent/      SKILL.md, assets/ (agent and plugin skeletons), references/, scripts/scaffold.py
examples/              a filled plan the checker passes
tests/                 pytest suite, plus a Node harness that runs compiled Workflows against mocks
evals/                 claude plugin eval cases for dispatch and new-agent
hooks/                 hooks.json and capture.py, the optional run capture hook
docs/readme/           the animated install picture, dark and light, desktop and phone
docs/how-it-works/     the animated picture of one run, dark and light, desktop and phone
scripts/check.py       repo gate: dashes, secrets, links, manifests, agents vs routing, templates
scripts/install_svg.py       draws docs/readme/ from the manifests, agents, routing and example plan
scripts/how_it_works_svg.py  draws docs/how-it-works/ (standard library, deterministic)
```

</details>

## Develop

```bash
python scripts/check.py
python -m pytest -q
ruff check .
ruff format --check .
npx -y @sagargupta1610/skillcheck@0.2.5 lint skills
claude plugin validate .
```

`python scripts/install_svg.py` and `python scripts/how_it_works_svg.py` redraw
the two pictures.

The eval suite runs real models and costs tokens, so it runs on request:
`claude plugin eval . --scaffold --allow-tools Bash Write Edit`. Its Bash
graders need Linux, macOS or WSL2.

Python 3.12+ standard library only. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. See [LICENSE](LICENSE).
