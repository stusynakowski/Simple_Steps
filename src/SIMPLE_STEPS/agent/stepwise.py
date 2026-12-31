"""
stepwise.py — a milestone built one formula at a time (spec 018, REQ-COPILOT-060 on).

The method is the ``simple_steps_agent`` package's, on the design of Pithy
Agents: for each step a small prompt (the step, the few tools closest to it, a
line for each earlier step) and one formula back, checked before the next step
is asked for. This module gives it the platform's side: the tool cards, the
steps' outputs and the checker.

The package is optional. Without it, or with ``Agent(stepwise=False)``, a
milestone is asked for whole (``proposals.propose``) and every tool is shown.
"""

from __future__ import annotations

import ast
import inspect
import re
from typing import Any, Callable, Dict, List, Mapping, Optional

from .model import Agent, complete, embedder

try:
    import simple_steps_agent as method
except ImportError:                       # not installed: the copilot works as it did
    method = None

#: Tools shown in full to a free-form request; the rest are named.
PROPOSE_TOOLS = 12
#: Longest tool card, and longest line for an earlier step (characters).
CARD_TEXT = 700
STEP_TEXT = 400
EXAMPLES = 2

_RES_TOOL = re.compile(r"""^res\[["']([^"']+)["']\]\.(\w+)""")
_REF = re.compile(r"""\bwf\[["']([^"']+)["']\]""")
_BUILT_INS = ("Built in: identity (applies no tool: for select, drop, rename, sort, slice, distinct, "
              "widen), count, gather, total, first, last, join, stack, zip_")


#: How the built-in tools are written, for a step planned with one.
_BUILT_IN_USAGE = {
    "identity": '=identity[mod.sort(by="col", ascending=False)](wf["step"]), or with mod.select, drop, '
                'distinct, rename, slice or widen in place of sort',
    "zip_": '=zip_(wf["step"], wf["step2"])', "stack": '=stack(wf["step"], wf["step2"])',
    "join": '=join(wf["step"], wf["step2"], on="col", how="left")',
    **{t: f'={t}[mod.collapse(by="col"), mod.name("new_col")](wf["step"])'
       for t in ("count", "total", "first", "last", "gather")},
}


def enabled(agent: Agent) -> bool:
    return method is not None and agent.stepwise


# ── Tools ────────────────────────────────────────────────────────────────────

def _function_cards() -> Dict[str, str]:
    from ..catalog import catalog
    from .scope import _signature, tool_ids
    functions = catalog().functions
    return {i: f"{i}{_signature(functions[i])}\nUse as: {_usage(i, functions[i])}\n"
               f"{inspect.getdoc(functions[i]) or ''}".strip()[:CARD_TEXT]
            for i in tool_ids() if i in functions}


def _usage(name: str, func: Any) -> str:
    """The formula a tool is usually written in, by its signature."""
    from ..grid_runner import infer_verb_for
    try:
        params = inspect.signature(func).parameters.values()
        returns = inspect.signature(func).return_annotation
    except (TypeError, ValueError):
        params, returns = [], None
    if not any(p.default is p.empty and p.kind not in (p.VAR_POSITIONAL, p.VAR_KEYWORD) for p in params):
        return f"={name}[mod.source()]()"
    verb, _ = infer_verb_for({"tool": name, "input": "input"})
    if verb == "collapse":
        return f'={name}[mod.collapse(by="col"), mod.name("new_col")](wf["step"])'
    if verb != "map":
        return f'={name}[mod.{verb}()](wf["step"])'
    usage = f'={name}[mod.map(), mod.name("new_col")](wf["step"])'
    if returns in (bool, "bool"):
        return f'={name}[mod.filter()](wf["step"]) to keep rows, or {usage} for a column'
    return usage


def _same(a: str, b: str) -> bool:
    """Whether two formulas are the same but for spacing and quotes."""
    try:
        return ast.dump(ast.parse(a.strip().lstrip("=").strip())) == ast.dump(ast.parse(b.strip().lstrip("=").strip()))
    except (SyntaxError, ValueError):
        return a.strip() == b.strip()


def _core_problem(formula: str, load: Callable[[str], Any]) -> Optional[str]:
    """What core says is wrong with *formula* on the outputs it reads (a missing
    column, a wrong argument). It runs nothing. None when a step it reads
    hasn't run, it uses a resource, or it pairs the rows of several steps: this
    kernel holds plain tables, so core can't see here that their rows match."""
    from simple_steps_core import Kernel
    from ..catalog import catalog
    from ..engine import values
    from ..operation_formula import Operation, read, resources_of
    operation = read(formula)
    if not isinstance(operation, Operation) or resources_of(formula):
        return None
    if len(set(operation.reads)) > 1 and operation.to_dict()["tool"] != "join":
        return None
    kernel = Kernel(catalog())
    for name in operation.reads:
        data = load(name)
        if data is None:
            return None
        kernel[name] = values(data) if hasattr(data, "columns") else data
    try:
        kernel["checked_step"] = operation
        problems = kernel.step("checked_step").problems
    except Exception as exc:  # noqa: BLE001 — core refused the step outright
        return str(exc)[:300]
    return "; ".join(str(p) for p in problems)[:300] or None


def _resource_cards(usable: Mapping[str, Mapping[str, Any]]) -> Dict[str, str]:
    """A card for each tool of each resource the workflow can use, as ``name.tool``."""
    from ..catalog import catalog
    from ..resources import ResourceError, resource_type
    types = catalog().describe()["resource_types"]
    cards = {}
    for name, declared in usable.items():
        try:
            entry = types.get(resource_type(declared, name).__name__, {})
        except ResourceError:
            continue
        for tool_id, tool in entry.get("tools", {}).items():
            bare = tool_id.split(".", 1)[1]
            params = ", ".join(f"{p['name']}: {p.get('type') or 'any'}" for p in tool.get("params", []))
            cards[f"{name}.{bare}"] = (f'res["{name}"].{bare}({params})\n'
                                       f"{tool.get('description') or ''}").strip()[:CARD_TEXT]
    return cards


def _tool_key(planned: str) -> str:
    """A plan's tool as the cards name it: ``res["db"].find[…]`` is ``db.find``."""
    bound = _RES_TOOL.match(planned.strip())
    return f"{bound[1]}.{bound[2]}" if bound else re.split(r"[(\[]", planned.strip())[0]


def closest_tools(agent: Agent, request: str) -> Optional[List[str]]:
    """The tools to show in full for a free-form request, or None for all."""
    if not enabled(agent):
        return None
    cards = _function_cards()
    if len(cards) <= PROPOSE_TOOLS:
        return None
    return method.rank(request, cards, PROPOSE_TOOLS, embedder(agent))


# ── Building ─────────────────────────────────────────────────────────────────

def build(agent: Agent, milestone: Mapping[str, Any], plan: Mapping[str, Any], names: List[str],
          errors: Mapping[str, str], steps: List[Mapping[str, Any]],
          workflow_resources: Mapping[str, Any], session_id: Optional[str],
          notes: str = "") -> Dict[str, Any]:
    """The milestone's steps in *names*, as a proposal (the shape
    ``proposals.propose`` returns) with ``calls`` and ``context`` for the trace."""
    import pandas as pd
    from ..engine import get_value
    from ..operation_formula import Operation, read
    from .copilot import BUILT_IN
    from .proposals import SYNTAX, _final_order, _usable_resources, changes, check_step
    from .scope import _sample, resources_text

    existing = {str(s.get("name")): str(s.get("formula") or "") for s in steps if s.get("name")}
    by_name = {str(s.get("name")): s for s in steps}
    planned = {s["name"]: s for s in plan["steps"]}
    usable = _usable_resources(workflow_resources)
    functions = _function_cards()
    cards = {**functions, **_resource_cards(usable)}
    allowed = set(functions) | BUILT_IN
    resources = resources_text(workflow_resources) if usable else ""
    embed = embedder(agent)
    shown: Dict[str, int] = {"tools": 0, "earlier": 0, "notes": len(notes)}

    def planned_tool(name: str) -> str:
        """The step's planned tool, when it's one the step can use; else empty."""
        tool = _tool_key(str(planned.get(name, {}).get("tool") or ""))
        return tool if tool in cards or tool in _BUILT_IN_USAGE else ""

    helping, calls = False, 0

    def ask(messages) -> str:
        nonlocal helping, calls
        helping, calls = False, calls + 1
        return complete(agent, messages, json_mode=False)

    def ask_planner(messages) -> str:
        nonlocal helping, calls
        helping, calls = True, calls + 1
        return complete(agent.planner, messages, json_mode=False)

    def output(name: str) -> Any:
        """What an earlier step gave when it ran, or None."""
        ref = (by_name.get(name) or {}).get("output_ref")
        try:
            return get_value(ref, session_id=session_id) if ref else None
        except Exception:  # noqa: BLE001 — a gone output reads as not run
            return None

    def before(spec, built) -> List[str]:
        """The steps *spec* may read: those ahead of where it will go."""
        proposed = [{"name": b.name} for b in built] + [{"name": spec.name}]
        order = _final_order(list(existing), proposed, [])
        return order[:order.index(spec.name)]

    def tools(spec) -> str:
        first, reads = planned_tool(spec.name), planned.get(spec.name, {}).get("reads") or []
        if first:                        # the plan chose: other tools only distract
            card = cards.get(first) or f"{first} (built in)\nUse as: {_BUILT_IN_USAGE[first]}"
            column = planned.get(spec.name, {}).get("column") or spec.name
            for key, value in (planned.get(spec.name, {}).get("arguments") or {}).items():
                card = card.replace('](wf["step"]', f'](wf["step"], {key}={value!r}')
            card = card.replace('"new_col"', f'"{column}"')
            if reads:
                card = card.replace('wf["step"]', f'wf["{reads[0]}"]') \
                    .replace('wf["step2"]', f'wf["{reads[-1]}"]')
            text = card
        else:
            close = method.rank(f"{spec.name} {spec.purpose}", cards, max(1, agent.top_tools), embed)
            text = "\n\n".join([*(cards[k] for k in close), _BUILT_INS])
        text += f"\n\n{resources}" if resources else ""
        shown["tools"] = max(shown["tools"], len(text))
        return text

    def earlier(spec, built) -> str:
        now = {b.name: b.formula for b in built}
        lines = []
        for name in before(spec, built):
            value = None if name in now else output(name)
            what = _sample(value) if value is not None else \
                f"not run yet; {now.get(name) or existing.get(name) or '(empty)'}"
            lines.append(f'wf["{name}"]: {what}'[:STEP_TEXT])
        text = "\n".join(lines)
        shown["earlier"] = max(shown["earlier"], len(text))
        return text

    def check(spec, formula, built) -> Optional[str]:
        readable = before(spec, built)
        problem = check_step({"name": spec.name, "formula": formula}, readable, usable,
                             existing=spec.name in existing)
        if problem:
            return problem
        for ref in _REF.findall(formula):
            if ref not in readable:
                return f'reads wf["{ref}"], which isn\'t an earlier step'
        operation = read(formula)
        if isinstance(operation, Operation):
            spec_dict = operation.to_dict()
            tool = spec_dict["tool"].split(".")[-1]
            # check_step takes any declared tool; the copilot may only use the app's.
            # A resource's tool is checked there, and a combine (join, zip_) applies none.
            if not (spec_dict.get("bound_to") or spec_dict.get("inputs")) and tool not in allowed:
                return f"{tool} isn't one of this app's tools"
            # The planner chose the tool; only the planner may choose another.
            bound = (spec_dict.get("bound_to") or {}).get("$res")
            used, wanted = f"{bound}.{tool}" if bound else tool, planned_tool(spec.name)
            if wanted and used.rstrip("_") != wanted.rstrip("_") and not helping:
                return f"it uses {used}; the plan says to use {wanted}"
            given = spec_dict.get("arguments") or {}
            for key, value in (planned.get(spec.name, {}).get("arguments") or {}).items():
                if used == wanted and given.get(key) != value and not helping:
                    return f"the plan sets {key}={value!r}: pass it as an argument"
        now = {b.name for b in built}
        # It failed when it ran, and nothing it reads is being rewritten: it would fail again.
        if spec.name in errors and _same(formula, existing.get(spec.name, "")) \
                and not now & set(_REF.findall(formula)):
            return f"this is the formula that just failed: {errors[spec.name]}"
        return _core_problem(formula, lambda name: None if name in now else output(name))

    def mend(spec, formula, built) -> str:
        """*formula*, reading a map's result beside the table the map read when
        that's where the column it lacks is: a map's output is only its result."""
        now = {b.name for b in built}
        def load(name):
            return None if name in now else output(name)
        try:
            if not _core_problem(formula, load):
                return formula
            source, = set(_REF.findall(formula))
            made_by = read(existing.get(source, ""))
            if not any(m["kind"] == "map" for m in made_by.to_dict()["modifiers"]):
                return formula
            origin, = set(made_by.reads)
            left, right = load(origin), load(source)
            beside = pd.concat([left, right[[c for c in right if c not in left]]], axis=1)
            if len(left) != len(right) or _core_problem(formula, lambda name: beside):
                return formula
        except Exception:  # noqa: BLE001 — not that case: the check says what's wrong
            return formula
        return _REF.sub(f'zip_(wf["{origin}"], wf["{source}"])', formula, count=1)

    def spec_for(name: str):
        purpose = str(planned.get(name, {}).get("purpose") or milestone["title"])
        tool, reads = planned_tool(name), planned.get(name, {}).get("reads") or []
        start = ""
        if tool:
            purpose += f"\nUse the tool: {tool}"
            owner, _, method_name = tool.rpartition(".")
            start = f'=res["{owner}"].{method_name}[' if owner else \
                f"={tool}" + ("(" if tool in ("join", "stack", "zip_") else "[")
        if reads:
            purpose += "\nRead: " + ", ".join(f'wf["{r}"]' for r in reads)
        if len(names) == 1:
            purpose += f" (done when: {milestone['check']})"
        return method.StepSpec(name, purpose, existing.get(name, "") if name in errors else "",
                               errors.get(name, ""), start)

    built = method.build_steps([spec_for(n) for n in names], ask=ask, tools=tools,
                               earlier=earlier, check=check, syntax=SYNTAX, notes=notes,
                               retries=agent.retries,
                               helper=ask_planner if agent.planner else None,
                               taken=[*existing, *planned], mend=mend)
    proposed = [{"name": b.name, "formula": b.formula} for b in built]
    problems = {b.name: b.problem for b in built if b.problem}
    good = [b.name for b in built if not b.problem]
    summary = f"Proposes {', '.join(good)}." if good else ""
    if problems:
        summary += (f" I couldn't write {', '.join(problems)}. The plan may not fit: press Replan, "
                    "or tell me what to do differently.")
    return {"summary": summary.strip(),
            "changes": changes(proposed, [], existing, problems, workflow_resources),
            "model": agent.model,
            "attempts": max(b.attempts for b in built),
            "calls": calls,
            "context": {**shown, "largest prompt": max(b.prompt_chars for b in built)}}


# ── Finished workflows as examples for the planner ───────────────────────────

def _store():
    from .sessions import sessions_dir
    return method.ExampleStore(sessions_dir() / "examples.jsonl")


def examples_text(agent: Agent, goal: str) -> str:
    """The finished workflows whose goals are closest to *goal*; empty if none."""
    if not enabled(agent) or not agent.remember or not goal:
        return ""
    return method.render(_store().closest(goal, EXAMPLES, embedder(agent)))


def remember(agent: Agent, session: Mapping[str, Any], steps: List[Mapping[str, Any]]) -> None:
    """Keep a workflow whose every milestone passed, with its goal."""
    if not enabled(agent) or not agent.remember:
        return
    chain = "\n".join(f"{s['name']} = {str(s['formula']).strip().lstrip('=').strip()}"
                      for s in steps if s.get("name") and str(s.get("formula") or "").strip())
    try:
        _store().add(str(session.get("goal") or ""), chain)
    except OSError:                       # the work is done; only the example is lost
        pass


__all__ = ["enabled", "closest_tools", "build", "examples_text", "remember"]
