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
