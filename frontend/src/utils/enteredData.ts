import { pyLiteral } from './resources';

/**
 * Entered data (dev_plan/143 §0.1, 135 E3): a step whose expression is
 * `to_rows[mod.source()](data={col: [...], …})`, run against core 2.0
 * (2026-12-22): one typed table, its columns' lengths equal.
 */
export type EnteredData = Record<string, unknown[]>;

/** The table an empty step starts from: one column, one blank cell. Nothing is written until it changes. */
export const SEED: EnteredData = { a: [null] };

/** The step's expression for *data*. */
export function enteredExpression(data: EnteredData): string {
  return `=to_rows[mod.source()](data=${pyLiteral(data)})`;
}

/** Text typed into a cell, as a value: a number, True/False, empty for None, else the text. */
export function cellValue(text: string): unknown {
  const t = text.trim();
  if (t === '' || t === 'None') return null;
  if (/^-?\d+(\.\d+)?([eE][-+]?\d+)?$/.test(t)) return Number(t);
  if (/^true$/i.test(t)) return true;
  if (/^false$/i.test(t)) return false;
  return text;
}

/** A value as the cell shows it for editing. */
export function cellText(v: unknown): string {
  if (v === null || v === undefined) return '';
  if (v === true) return 'True';
  if (v === false) return 'False';
  return typeof v === 'string' ? v : JSON.stringify(v);
}

/**
 * A to_rows `data` argument as a table, or null when it isn't one. Entered
 * data is written as columns, but a step may also hold it as a JSON string
 * (the examples do) or as a list of records; each still opens in the editor,
 * and the first edit writes it back as columns.
 */
export function asEnteredData(data: unknown): EnteredData | null {
  if (typeof data === 'string') {
    try { data = JSON.parse(data); } catch { return null; }
  }
  if (Array.isArray(data)) {
    if (!data.length || !data.every((r) => r && typeof r === 'object' && !Array.isArray(r))) return null;
    const cols = [...new Set(data.flatMap((r) => Object.keys(r as object)))];
    return Object.fromEntries(cols.map((c) => [c, data.map((r) => (r as Record<string, unknown>)[c] ?? null)])) as EnteredData;
  }
  if (!data || typeof data !== 'object') return null;
  const cols = Object.values(data as object);
  return cols.length && cols.every(Array.isArray) && cols.every((c) => c.length === cols[0].length)
    ? data as EnteredData : null;
}
