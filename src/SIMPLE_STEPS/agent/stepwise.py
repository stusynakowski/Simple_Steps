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


def enabled(agent: Agent) -> bool:
    return method is not None and agent.stepwise


# ── Tools ────────────────────────────────────────────────────────────────────

def _function_cards() -> Dict[str, str]:
    from ..catalog import catalog
    from .scope import _signature, tool_ids
    functions = catalog().functions
    return {i: f"{i}{_signature(functions[i])}\n{inspect.getdoc(functions[i]) or ''}".strip()[:CARD_TEXT]
            for i in tool_ids() if i in functions}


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

    def before(spec, built) -> List[str]:
        """The steps *spec* may read: those ahead of where it will go."""
        proposed = [{"name": b.name} for b in built] + [{"name": spec.name}]
        order = _final_order(list(existing), proposed, [])
        return order[:order.index(spec.name)]

    def tools(spec) -> str:
        first = _tool_key(str(planned.get(spec.name, {}).get("tool") or ""))
        close = method.rank(f"{first} {spec.name} {spec.purpose}", cards, agent.top_tools, embed)
        keys = ([first] if first in cards else []) + [k for k in close if k != first]
        text = "\n\n".join([cards[k] for k in keys[:max(1, agent.top_tools)]] + [_BUILT_INS])
        text += f"\n\n{resources}" if resources else ""
        shown["tools"] = max(shown["tools"], len(text))
        return text

    def earlier(spec, built) -> str:
        now = {b.name: b.formula for b in built}
        lines = []
        for name in before(spec, built):
            value, ref = None, (by_name.get(name) or {}).get("output_ref")
            if ref and name not in now:
                try:
                    value = get_value(ref, session_id=session_id)
                except Exception:  # noqa: BLE001 — a gone output reads as not run
                    value = None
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
        return None

    def spec_for(name: str):
        purpose = str(planned.get(name, {}).get("purpose") or milestone["title"])
        if len(names) == 1:
            purpose += f" (done when: {milestone['check']})"
        return method.StepSpec(name, purpose, existing.get(name, "") if name in errors else "",
                               errors.get(name, ""))

    built = method.build_steps([spec_for(n) for n in names], ask=_asker(agent), tools=tools,
                               earlier=earlier, check=check, syntax=SYNTAX, notes=notes,
                               retries=agent.retries)
    proposed = [{"name": b.name, "formula": b.formula} for b in built]
    problems = {b.name: b.problem for b in built if b.problem}
    good = [b.name for b in built if not b.problem]
    summary = f"Proposes {', '.join(good)}." if good else ""
    if problems:
        summary += (f" I couldn't write {', '.join(problems)}: tell me what to do differently, "
                    "or press Continue to try again.")
    return {"summary": summary.strip(),
            "changes": changes(proposed, [], existing, problems, workflow_resources),
            "model": agent.model,
            "attempts": max(b.attempts for b in built),
            "calls": sum(b.attempts for b in built),
            "context": {**shown, "largest prompt": max(b.prompt_chars for b in built)}}


def _asker(agent: Agent) -> Callable[[List[Dict[str, str]]], str]:
    return lambda messages: complete(agent, messages, json_mode=False)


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
