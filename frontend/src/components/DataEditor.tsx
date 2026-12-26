import { useState } from 'react';
import SymbolIcon from './SymbolIcon';
import { useHoverTip } from './useHoverTip';
import { cellText, cellValue, type EnteredData } from '../utils/enteredData';

/**
 * Entered data in the table's Edit (owner, 2026-12-22; dev_plan/143 §0.1,
 * 135 E3): the step's `to_rows[mod.source()](data={…})` as a small
 * spreadsheet. Type into a cell or a column's name; + adds a row or a
 * column; × on a row's number or a column's name removes it. Every change
 * hands back the whole dict, which becomes the step's one expression: the
 * grid never holds data of its own.
 */

const rowCount = (data: EnteredData) => Math.max(0, ...Object.values(data).map((c) => c.length));

/** A new column's name: the next free letter (a, b, …, then a1, b1, …). */
function freeName(data: EnteredData): string {
  for (let n = 0; ; n++) {
    const name = String.fromCharCode(97 + (n % 26)) + (n >= 26 ? Math.floor(n / 26) : '');
    if (!(name in data)) return name;
  }
}

/** A small icon button with the app's hover label. */
function Tiny({ icon, label, className, onClick, disabled }: {
  icon: 'add' | 'close'; label: string; className: string; onClick: () => void; disabled?: boolean;
}) {
  const { tipProps, tip } = useHoverTip(label);
  return (
    <>
      <button type="button" className={className} aria-label={label} disabled={disabled} onClick={onClick} {...tipProps}>
        <SymbolIcon name={icon} size={14} />
      </button>
      {tip}
    </>
  );
}

/** A text box that commits on Enter or leaving it, and lets go on Esc. */
function Field({ value, onCommit, className, label, placeholder }: {
  value: string; onCommit: (text: string) => void; className: string; label: string; placeholder?: string;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const commit = () => {
    if (draft !== null && draft !== value) onCommit(draft);
    setDraft(null);
  };
  return (
    <input
      className={className}
      value={draft ?? value}
      aria-label={label}
      placeholder={placeholder}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => {
        if (e.key === 'Enter') { e.preventDefault(); commit(); (e.target as HTMLInputElement).blur(); }
        if (e.key === 'Escape') { setDraft(null); (e.target as HTMLInputElement).blur(); }
      }}
    />
  );
}

export default function DataEditor({ data, onChange, onFormula }: {
  data: EnteredData;
  onChange: (next: EnteredData) => void;
  /** An empty step only: a cell typed as `=…` is a formula, written as the step's expression. */
  onFormula?: (formula: string) => void;
}) {
  const cols = Object.keys(data);
  const n = rowCount(data);
  // Every column as long as the longest: core refuses columns of different lengths.
  const filled = (d: EnteredData): EnteredData => {
    const len = rowCount(d);
    return Object.fromEntries(Object.entries(d).map(([c, v]) => [c, [...v, ...Array(len - v.length).fill(null)]]));
  };
  const write = (d: EnteredData) => onChange(filled(d));

  const setCell = (c: string, r: number, text: string) => {
    if (onFormula && text.trim().startsWith('=')) { onFormula(text.trim()); return; }
    const col = [...(data[c] ?? [])];
    col[r] = cellValue(text);
    write({ ...data, [c]: col });
  };
  const rename = (from: string, text: string) => {
    const to = text.trim();
    if (!to || to === from || to in data) return;          // empty or taken: kept as it was
    write(Object.fromEntries(cols.map((c) => [c === from ? to : c, data[c]])));
  };
  const addColumn = () => write({ ...data, [freeName(data)]: Array(n).fill(null) });
  const removeColumn = (c: string) => write(Object.fromEntries(cols.filter((x) => x !== c).map((x) => [x, data[x]])));
  const addRow = () => write(Object.fromEntries(cols.map((c) => [c, [...data[c], null]])));
  const removeRow = (r: number) => write(Object.fromEntries(cols.map((c) => [c, data[c].filter((_, i) => i !== r)])));

  return (
    <div className="data-editor" data-testid="data-editor" onMouseDown={(e) => e.stopPropagation()} onClick={(e) => e.stopPropagation()}>
      <table>
        <thead>
          <tr>
            <th className="de-corner">#</th>
            {cols.map((c) => (
              <th key={c} className="de-head">
                <Field className="de-head-input" value={c} label={`Column ${c}: its name`} onCommit={(t) => rename(c, t)} />
                {typeOfColumn(data[c]) && <span className="col-type de-type">{typeOfColumn(data[c])}</span>}
                <Tiny icon="close" className="de-x" label={`Remove column ${c}`} disabled={cols.length === 1}
                  onClick={() => removeColumn(c)} />
              </th>
            ))}
            <th className="de-add-col">
              <Tiny icon="add" className="de-add" label="Add a column" onClick={addColumn} />
            </th>
          </tr>
        </thead>
        <tbody>
          {Array.from({ length: n }, (_, r) => (
            <tr key={r}>
              <td className="de-index">
                <span className="de-index-n">{r}</span>
                <Tiny icon="close" className="de-x" label={`Remove row ${r}`} onClick={() => removeRow(r)} />
              </td>
              {cols.map((c) => (
                <td key={c} className="de-cell">
                  <Field className="de-cell-input" value={cellText(data[c][r])} label={`Row ${r}, column ${c}`}
                    placeholder={onFormula && n === 1 && cols.length === 1 ? 'value or =formula' : undefined}
                    onCommit={(t) => setCell(c, r, t)} />
                </td>
              ))}
              <td className="de-filler" />
            </tr>
          ))}
          <tr className="de-add-row-line">
            <td colSpan={cols.length + 2}>
              <button type="button" className="de-add-row" onClick={addRow}>
                <SymbolIcon name="add" size={14} /><span>Add a row</span>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

/** What a column of entered data holds, as the grid names types: int, float, bool or text. */
function typeOfColumn(values: unknown[]): string {
  const set = values.filter((v) => v !== null && v !== undefined && v !== '');
  if (!set.length) return '';
  if (set.every((v) => typeof v === 'boolean')) return 'bool';
  if (set.every((v) => typeof v === 'number')) return set.every((v) => Number.isInteger(v)) ? 'int' : 'float';
  return 'text';
}
