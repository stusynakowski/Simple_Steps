# Dummy LLM — resources

A *resource* is an object steps use that isn't data: a database connection, a model. Every resource here is a deterministic dummy, so every answer is exact; `local-llm` uses a real model, served by Ollama.

```bash
simple-steps run examples/dummy_llm/app.py   # serve it; open a workflow and press Run Workflow
python examples/runme.py                    # check every example through the UI's routes
```

| workflow | what it shows |
|---|---|
| `resources` | resources given to tools as arguments, tools bound to named instances, a ready-made resource (`house_llm`) with a saved override |
| `local-llm` | a real model: the ready-made `res["local_llm"]`, offered only when Ollama runs with the model (`ollama pull llama3.2:3b`, or set `OLLAMA_MODEL`) |

The workflows, tools and resources are core's, imported, not copied: their
source, with each tool's docstring, is `simple_steps_core/examples/dummy_llm/` in simple-steps-core
(`pip show simple-steps-core` says where it's installed). The app writes the
workflows to `~/.simple-steps/examples/dummy_llm/` when it starts, in core
2.0's syntax.
