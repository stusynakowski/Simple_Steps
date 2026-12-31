# Simple Steps Agent

*The copilot for [Simple Steps](https://github.com/stusynakowski/Simple_Steps):
it proposes steps, and people decide.*

Simple Steps turns a team's Python tools into an app where anyone can build a
**workflow**: an ordered list of **steps**, each one a single line like
`measure[mod.map()](wf["images"])`, each with a table of results you can
inspect. This repo is the agent that helps build those workflows.

It works like a code copilot, with one difference: **it cannot write code.**
All it can produce is a step, made only from the tools and resources the
developer registered and the maintainer enabled. The user reads every
proposed step as one line, then accepts or rejects it.

## What it does

The agent works with the user one turn at a time, in three phases:

| Phase | What happens |
|---|---|
| **plan** | It reads the goal, the **catalog** (the tools and resources available) and the current workflow. Then it asks up to three clarifying questions, or proposes a plan: the resources and steps needed, and a few small **milestones**, each with a check that says when it is done. The plan is checked against the catalog before the user sees it. |
| **build** | Each turn works on the first unfinished milestone. It proposes the missing steps, or waits for the user to run them, or checks the output of steps that have run against the milestone's check. If a check fails, it proposes a fix. |
| **done** | Every milestone has passed. Further requests are answered with proposals. |

Each turn does one thing and stops. Every turn is recorded in the session's
**trace**, so anyone can see where the work stands and how it got there.

## What it can and can't do

| It can | It can't |
|---|---|
| Read the tools, resources, the workflow and samples of its data | Write or run Python |
| Ask questions and propose a plan | Call anything that isn't a registered tool or resource |
| Propose adding, changing, removing or reordering steps | Apply a change without the user accepting it |
| Check step output against a milestone | Run steps (for now) |
| | See tools the user can't use, or any API key |

That is why it is secure by construction: a step can only call what the
developer registered and the maintainer enabled, and the user can read every
step and correct it.

## Any model

The agent needs one thing from a model: messages in, text out. It finds the
JSON in the answer itself and checks it, so models without structured output
work too. An unusable answer is sent back once with the reason.

- **OpenAI-compatible servers:** OpenAI, Ollama, LM Studio, vLLM, llama.cpp,
  Groq, Together, OpenRouter, Mistral, DeepSeek, Gemini's OpenAI endpoint.
- **Anthropic.**
- **Any Python function** `generate(messages) -> str`, for anything else.

With no setting, it uses a local Ollama model if one is running.

## Setting it up

The **maintainer** chooses the model in their `app.py`. Users can see which
model is in use, but can't change it or the prompt.

```python
from SIMPLE_STEPS import App, Agent   # the import path may change as the agent moves to this repo

app = App(
    tools=[...],
    agent=Agent(model="qwen2.5:7b"),                # a local model through Ollama
    # agent=Agent(api="anthropic", model="claude-sonnet-5-5",
    #             api_key_env="ANTHROPIC_API_KEY"),
    # agent=False,                                   # no agent
)
```

Without a setting in `app.py`, the model can also be chosen in the app's
settings panel. That setting is saved per user in `~/.simple_steps/agent.json`,
outside every workspace, readable only by that user. Keys are write-only:
they are never shown, never sent to the browser, and never part of what the
model is told.

Test the connection:

```bash
simple-steps agent test
```

## Where sessions live

One session per workflow, saved as JSON in the workspace:
`<workspace>/.simple_steps/agent_sessions/<workflow id>.json`. It holds the
goal, notes, templates, the plan, the messages and the trace, and it survives
a reload. Starting over deletes the session; the workflow is untouched.

## Status

Early. The agent is moving here from the main Simple Steps repo
(`src/SIMPLE_STEPS/agent/`), where its specs are `docs/spec/016` (the model)
and `docs/spec/018` (sessions). Install steps and the import path will settle
as the move completes.

The app runs on simple-steps-core 2.0.0a6. That version of core can run
steps in the background, report progress as cells fill, and cancel a run
while keeping the cells already done. Letting the agent run steps would build
on that. The app doesn't use it yet, so for now the user runs every step.

## Related repos

- [Simple Steps](https://github.com/stusynakowski/Simple_Steps): the app,
  server and grid UI
- [simple-steps-core](https://github.com/stusynakowski/simple-steps-core):
  the engine; what a step means and how it runs
- [simple-steps-playground](https://github.com/stusynakowski/simple-steps-playground):
  use cases to try
