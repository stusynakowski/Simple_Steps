/**
 * The function strip for a step written in core 2.0's syntax (dev_plan/144
 * E2, E3): function · how it's applied · one chip per argument.
 *
 * Core reads the step (`readExpression`); each widget changes one part and
 * sends the parts back; core prints them in its form and checks them, and
 * the formula bar is written at once, with what core says (145 §0, §2.6).
 * No formula rules here: a widget builds at most one argument's or
 * modifier's text, and core reads it.
 */
import { useEffect, useState } from 'react';
import type { Step } from '../types/models';
import {
  readExpression,
  type Expression2,
  type ExpressionArgument,
  type ExpressionParts,
  type OperationDefinition,
} from '../services/api';
import SymbolIcon from './SymbolIcon';
import './ToolEditor.css';

/** How a tool is applied, the shorthands people write, in words (Q4). */
const HOW: [string, string][] = [
  ['map', 'every row'],
  ['filter', 'keep rows'],
  ['expand', 'one row to many'],
  ['collapse', 'rows combined'],
  ['pipe', 'the whole table'],
  ['source', 'nothing: a source'],
];
const HOW_WORDS = new Set(HOW.map(([w]) => w));

interface Props {
  /** The step's formula as the bar holds it (`=…`). */
  formula: string;
  /** The 2.0 workflow's key on the server. */
  workflowKey: string;
  /** The step's name: core checks an edit where the step stands. */
  stepName: string;
  previousSteps: Step[];
  tools: OperationDefinition[];
  /** Writes the formula bar (`=…`), as typing it would. */
  onWrite: (formula: string) => void;
}

export default function ExpressionStrip({ formula, workflowKey, stepName, previousSteps, tools, onWrite }: Props) {
  const [read, setRead] = useState<Expression2 | null>(null);
  const [note, setNote] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    readExpression(workflowKey, stepName, { text: formula.replace(/^\s*=/, '') })
      .then((r) => { if (live) setRead(r); })
      .catch((e) => { if (live) setNote(String(e.message ?? e)); });
    return () => { live = false; };
  }, [formula, workflowKey, stepName]);

  const parts: ExpressionParts | null = read?.kind === 'call' && read.tool
    ? { tool: read.tool, modifiers: read.modifiers ?? [], arguments: read.arguments ?? [] }
    : null;

  /** Core prints and checks the parts, and the formula is written at once,
   *  valid or not (145 §0): what core says is shown, and corrected there. */
  const write = async (next: ExpressionParts) => {
    try {
      const r = await readExpression(workflowKey, stepName, { parts: next });
      setNote(r.refused?.message ?? null);
      onWrite(`=${r.written}`);
    } catch (e) {
      setNote(String((e as Error).message ?? e));
    }
  };

  if (!parts) {
    return (
      <div className="te-strip" role="toolbar" aria-label="The step's function" data-testid="function-strip">
        <span className="te-strip-note">
          {read?.refused ? `${read.refused.message}: fix it in the formula bar.`
            : read ? 'Not a function call: change it in the formula bar.' : 'Reading…'}
        </span>
      </div>
    );
  }

  const toolName = parts.tool!.text;
  const op = tools.find((t) => t.id === toolName);
  const howIndex = parts.modifiers!.findIndex((m) => HOW_WORDS.has(m.word));
  const how = howIndex >= 0 ? parts.modifiers![howIndex].word : '';

  // A new function, every argument kept as written: core says what doesn't fit (145 §2.6).
  const chooseTool = (id: string) => { void write({ ...parts, tool: { ...parts.tool!, text: id } }); };

  const chooseHow = (word: string) => {
    const mods = [...parts.modifiers!];
    const m = { text: `mod.${word}()`, span: [0, 0] as [number, number], word, shorthand: true, args: [] };
    if (howIndex >= 0) mods[howIndex] = m; else mods.unshift(m);
    void write({ ...parts, modifiers: mods });
  };

  const setArgument = (i: number, text: string) => {
    const args = parts.arguments.map((a, j) => (j === i ? { name: a.name, text } : { name: a.name, text: a.text }));
    void write({ ...parts, arguments: args });
  };

  const status = read?.status;
  const flagged = [
    ...(status?.problems ?? []).map((p) => (p.fix ? `${p.message} (${p.fix})` : p.message)),
    ...(status?.warnings ?? []),
    ...(note ? [note] : []),
  ];

  return (
    <div className="te-strip" role="toolbar" aria-label="The step's function" data-testid="function-strip"
      onClick={(e) => e.stopPropagation()} onMouseDown={(e) => e.stopPropagation()}>
      <label className="te-strip-part" title={op?.description}>
        <span className="te-strip-label">function</span>
        <select className="te-strip-select" value={toolName} onChange={(e) => chooseTool(e.target.value)}>
          {!op && <option value={toolName}>{toolName}</option>}
          {tools.map((t) => <option key={t.id} value={t.id}>{t.label || t.id}</option>)}
        </select>
      </label>
      <span className="te-strip-sep" aria-hidden>·</span>
      <label className="te-strip-part" title="How the function is applied">
        <span className="te-strip-label">applied to</span>
        <select className="te-strip-select" value={how} onChange={(e) => chooseHow(e.target.value)}>
          {!how && <option value="">as written</option>}
          {HOW.map(([w, words]) => <option key={w} value={w}>{`${words} (${w})`}</option>)}
        </select>
      </label>
      {parts.arguments.map((a, i) => (
        <span key={`${a.name ?? '#'}${i}`} className="te-strip-part">
          <span className="te-strip-sep" aria-hidden>·</span>
          <ArgumentChip arg={a as ExpressionArgument} previousSteps={previousSteps}
            onText={(text) => setArgument(i, text)} />
        </span>
      ))}
      {flagged.length > 0 && (
        <span className={`te-strip-problem${status?.word === 'invalid' ? ' te-error' : ''}`} role="status"
          title={flagged.join('\n')}>
          <SymbolIcon name={status?.word === 'invalid' ? 'error' : 'warning'} size={14} />
        </span>
      )}
    </div>
  );
}

/** A step's data columns, as core's view or its last run reports them. */
function columnsOf(step: Step | undefined): string[] {
  return step?.viewColumns?.map((c) => c.name) ?? step?.outputColumns ?? [];
}

/** The text of a pick of *step*: its row (one, by position) and column. */
function pickText(step: string, rows: number | 'each', column: string | null): string {
  return `wf[${JSON.stringify(step)}]${typeof rows === 'number' ? `[${rows}]` : ''}${column ? `[${JSON.stringify(column)}]` : ''}`;
}

/** One argument: the column it reads (and each row's own value or one row's), or its value. */
function ArgumentChip({ arg, previousSteps, onText }: {
  arg: ExpressionArgument; previousSteps: Step[]; onText: (text: string) => void;
}) {
  const label = arg.name ?? 'by column names';
  const pick = arg.pick;
  if (pick && pick.rows !== 'some' && (pick.columns === null || typeof pick.columns === 'string')) {
    const column = pick.columns as string | null;
    const cols = columnsOf(previousSteps.find((s) => s.label === pick.step));
    const rows = pick.rows as number | 'each';
    return (
      <label className="te-strip-part" title={`${label}: ${arg.text}`}>
        <span className="te-strip-label">{label}</span>
        <select className="te-strip-select" value={pick.step}
          onChange={(e) => onText(pickText(e.target.value, rows, column))}>
          {!previousSteps.some((s) => s.label === pick.step) && <option value={pick.step}>{pick.step}</option>}
          {previousSteps.map((s) => <option key={s.id} value={s.label}>{s.label}</option>)}
        </select>
        <select className="te-strip-select" value={column ?? ''}
          onChange={(e) => onText(pickText(pick.step, rows, e.target.value || null))}>
          <option value="">every column</option>
          {column && !cols.includes(column) && <option value={column}>{column}</option>}
          {cols.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        {/* F4: each row's own value ↔ one row's value for every call (143 C10). */}
        <button type="button" className="te-strip-toggle"
          title={rows === 'each' ? "Each row's own value: click for one row's value for every row"
            : `Row ${rows}'s value for every row: click for each row's own`}
          onClick={() => onText(pickText(pick.step, rows === 'each' ? 0 : 'each', column))}>
          {rows === 'each' ? 'each row' : `row ${rows}`}
        </button>
      </label>
    );
  }
  if (arg.literal) {
    return (
      <label className="te-strip-part" title={`${label}: a value, written as Python`}>
        <span className="te-strip-label">{label}</span>
        <input key={arg.text} className="te-strip-input" defaultValue={arg.text}
          onKeyDown={(e) => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur(); }}
          onBlur={(e) => { if (e.target.value !== arg.text) onText(e.target.value); }} />
      </label>
    );
  }
  return (
    <span className="te-strip-part" title={`${label}: change it in the formula bar`}>
      <span className="te-strip-label">{label}</span>
      <code className="te-strip-code">{arg.text}</code>
    </span>
  );
}
