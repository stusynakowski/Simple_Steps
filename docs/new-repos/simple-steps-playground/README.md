# Simple Steps Playground

*Real use cases you can open, run and change in
[Simple Steps](https://github.com/stusynakowski/Simple_Steps).*

> Anything a computer does can be broken into simple steps anyone can
> understand.

Each folder here is a complete, small Simple Steps app: tools, sample data
and one or more ready-made **workflows**. Open one, watch every step fill in
its table, click any cell to see how it was made, then change a step and see
what happens.

No Python to write. If you can use a spreadsheet, you can use these.

## Get started

You need **Python 3.13**.

```bash
git clone https://github.com/stusynakowski/simple-steps-playground.git
cd simple-steps-playground
pip install "git+https://github.com/stusynakowski/Simple_Steps.git"

simple-steps run <use-case>/app.py
```

The app opens in your browser, with that use case's folder as its
**workspace**: its workflows and data are right there.

## The use cases

| Use case | What it shows | Tools it uses |
|---|---|---|
| *coming soon* | | |

Each use case's own README says what the goal is, what each step does, and
what to try changing.

## How to read a workflow

A workflow is a list of **steps**, read from top to bottom. Each step is one
line:

```python
files   = list_files("data/images")
images  = load_image[mod.map()](wf["files"])
metrics = measure[mod.map()](wf["images"])
```

- **`list_files`, `load_image`, `measure`** are **tools**: functions someone
  wrote and made available.
- **`[mod.map()]`** is a **modifier**: it says *how* to apply the tool.
  `map` means "once for every row". Modifiers can be combined:
  `measure[mod.map(), mod.timeout(seconds=5)]` also stops any call that
  takes longer than 5 seconds.
- **`wf["files"]`** is a **pick**: the data from an earlier step.

Every step produces a table. Rows are the things you're working on (a file,
an image, a document); columns are what you know about them. A cell can hold
a number, some text, an image or a chart.

## Things to try

- **Click a cell** to see the tool, the arguments and the earlier cells that
  produced it.
- **Edit a step's formula.** The steps after it show that they are out of
  date; run them again.
- **Give a slow step a time limit** by adding `mod.timeout(seconds=5)` to
  its modifiers. A call that runs too long is stopped and its cell is marked
  failed with the reason. The other cells keep their results.
- **Ask the assistant** for a step. It can only suggest steps built from the
  tools in this use case, and you accept or reject each one.
- **Save the workflow** and reopen it later; it comes back with its data.

## Add a use case

Each use case is a folder:

```
my-use-case/
├── README.md       # the goal, the steps, what to try
├── app.py          # boots Simple Steps with this use case's tools
├── tools.py        # functions marked with @simple_step_tool
├── data/           # small sample data (keep it small)
└── workflows/      # one or more ready-made workflows
```

A tool is an ordinary Python function with a decorator. Its signature and
docstring are what users see, so write an `Args:` section:

```python
from SIMPLE_STEPS import simple_step_tool

@simple_step_tool
def word_count(text: str) -> int:
    """Count the words in a piece of text.

    Args:
        text: the text to count.
    """
    return len(text.split())
```

Before opening a pull request, run your use case from a fresh clone and make
sure every step in every workflow runs.

## Related repos

- [Simple Steps](https://github.com/stusynakowski/Simple_Steps): the app
- [simple-steps-core](https://github.com/stusynakowski/simple-steps-core):
  the engine
- [simple-steps-agent](https://github.com/stusynakowski/simple-steps-agent):
  the assistant that proposes steps
