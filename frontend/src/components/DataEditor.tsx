import { useMemo, useRef, useState } from 'react';
// 7.0.0-beta.47: the last release on React 18 (beta.48 says 18 but uses React 19's <Context value>).
import DataGrid, { type Column, type RenderEditCellProps } from 'react-data-grid';
import 'react-data-grid/lib/styles.css';
import SymbolIcon from './SymbolIcon';
import { useHoverTip } from './useHoverTip';
import { cellText, cellValue, type EnteredData } from '../utils/enteredData';

/**
 * Entered data in the table's Edit (owner, 2026-12-22; dev_plan/143 §0.1,
 * 135 E3): the step's `to_rows[mod.source()](data={…})` as a small
 * spreadsheet, drawn by react-data-grid (owner, 2026-12-28). Click a cell
 * and type, or double-click to edit it; arrows, Tab and Enter move as in a
 * spreadsheet; paste a block copied from a spreadsheet at the selected cell.
 * A column's name is typed in its header; + adds a row or a column; × on a
 * row's number or a column's name removes it. Every change hands back the
 * whole dict, which becomes the step's one expression: the grid never holds
 * data of its own.
 */

/** A row as the grid takes it: its index and each column's text, keyed `c:<name>`. */
type Row = { i: number } & Record<string, string | number>;

const ROW_H = 26;
const key = (c: string) => `c:${c}`;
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
      <button type="button" className={className} aria-label={label} disabled={disabled} tabIndex={-1}
        onClick={(e) => { e.stopPropagation(); onClick(); }} {...tipProps}>
        <SymbolIcon name={icon} size={14} />
      </button>
      {tip}
    </>
  );
}

/** A column's name, typed in its header: commits on Enter or leaving it, lets go on Esc. */
function NameField({ value, onCommit }: { value: string; onCommit: (text: string) => void }) {
  const [draft, setDraft] = useState<string | null>(null);
  const commit = () => {
    if (draft !== null && draft !== value) onCommit(draft);
    setDraft(null);
  };
  return (
    <input
      className="de-head-input"
      value={draft ?? value}
      aria-label={`Column ${value}: its name`}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={commit}
      onClick={(e) => e.stopPropagation()}
      onKeyDown={(e) => {
        e.stopPropagation();          // the grid's keys move between cells, not in here
        if (e.key === 'Enter') { e.preventDefault(); commit(); (e.target as HTMLInputElement).blur(); }
        if (e.key === 'Escape') { setDraft(null); (e.target as HTMLInputElement).blur(); }
      }}
    />
  );
}

/** A cell's editor: the grid commits it on Enter, Tab or a click away, and drops it on Esc. */
function CellEditor({ row, column, onRowChange, placeholder }: RenderEditCellProps<Row> & { placeholder?: string }) {
  return (
    <input
      className="de-cell-input"
      autoFocus
      value={String(row[column.key] ?? '')}
      placeholder={placeholder}
      aria-label={`Row ${row.i}, column ${column.name as string}`}
      onChange={(e) => onRowChange({ ...row, [column.key]: e.target.value })}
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
  const selected = useRef<{ row: number; col: string } | null>(null);

  // Every column as long as the longest: core refuses columns of different lengths.
  const filled = (d: EnteredData): EnteredData => {
    const len = rowCount(d);
    return Object.fromEntries(Object.entries(d).map(([c, v]) => [c, [...v, ...Array(len - v.length).fill(null)]]));
  };
  const write = (d: EnteredData) => onChange(filled(d));

  const rename = (from: string, text: string) => {
    const to = text.trim();
    if (!to || to === from || to in data) return;          // empty or taken: kept as it was
    write(Object.fromEntries(cols.map((c) => [c === from ? to : c, data[c]])));
  };
  const addColumn = () => write({ ...data, [freeName(data)]: Array(n).fill(null) });
  const removeColumn = (c: string) => write(Object.fromEntries(cols.filter((x) => x !== c).map((x) => [x, data[x]])));
  const addRow = () => write(Object.fromEntries(cols.map((c) => [c, [...data[c], null]])));
  const removeRow = (r: number) => write(Object.fromEntries(cols.map((c) => [c, data[c].filter((_, i) => i !== r)])));

  const rows = useMemo<Row[]>(
    () => Array.from({ length: n }, (_, r) => ({ i: r, ...Object.fromEntries(cols.map((c) => [key(c), cellText(data[c][r])])) })),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [data],
  );

  /** The grid's rows after an edit: the changed cells, back as values. */
  const onRowsChange = (next: Row[], { indexes, column }: { indexes: number[]; column: { key: string } }) => {
    const c = column.key.slice(2);
    if (!(c in data)) return;
    const text = String(next[indexes[0]][column.key] ?? '');
    if (onFormula && indexes.length === 1 && text.trim().startsWith('=')) { onFormula(text.trim()); return; }
    const col = [...data[c]];
    for (const r of indexes) col[r] = cellValue(String(next[r][column.key] ?? ''));
    write({ ...data, [c]: col });
  };

  /** A block pasted from a spreadsheet (tab- and line-separated), from the selected cell; rows and columns grow to hold it. */
  const onPaste = (e: React.ClipboardEvent) => {
    const at = selected.current;
    if (!at || (e.target as HTMLElement).tagName === 'INPUT') return;
    const text = e.clipboardData.getData('text/plain').replace(/\r?\n$/, '');
    if (!text) return;
    e.preventDefault();
    const block = text.split(/\r?\n/).map((line) => line.split('\t'));
    const next: EnteredData = Object.fromEntries(cols.map((c) => [c, [...data[c]]]));
    const names = [...cols];
    const start = names.indexOf(at.col);
    block.forEach((line, dr) => line.forEach((cell, dc) => {
      while (start + dc >= names.length) { const nm = freeName(next); next[nm] = []; names.push(nm); }
      next[names[start + dc]][at.row + dr] = cellValue(cell);
    }));
    write(next);
  };

  const placeholder = onFormula && n === 1 && cols.length === 1 ? 'value or =formula' : undefined;
  const columns: Column<Row>[] = [
    {
      key: 'i', name: '#', frozen: true, width: 32, minWidth: 32, resizable: false,
      cellClass: 'de-index', headerCellClass: 'de-corner',
      renderCell: ({ row }) => (
        <>
          <span className="de-index-n">{row.i}</span>
          <Tiny icon="close" className="de-x" label={`Remove row ${row.i}`} onClick={() => removeRow(row.i)} />
        </>
      ),
    },
    ...cols.map<Column<Row>>((c) => ({
      key: key(c), name: c, resizable: true, minWidth: 100, editable: true, cellClass: 'de-cell', headerCellClass: 'de-head',
      renderEditCell: (p) => <CellEditor {...p} placeholder={placeholder} />,
      renderHeaderCell: () => (
        <>
          <NameField value={c} onCommit={(t) => rename(c, t)} />
          {typeOfColumn(data[c]) && <span className="col-type de-type">{typeOfColumn(data[c])}</span>}
          <Tiny icon="close" className="de-x" label={`Remove column ${c}`} disabled={cols.length === 1}
            onClick={() => removeColumn(c)} />
        </>
      ),
    })),
    {
      key: '__add', name: '', width: 32, minWidth: 32, maxWidth: 32, resizable: false, headerCellClass: 'de-add-col',
      renderCell: () => null,
      renderHeaderCell: () => <Tiny icon="add" className="de-add" label="Add a column" onClick={addColumn} />,
    },
  ];

  return (
    <div className="data-editor" data-testid="data-editor" onPaste={onPaste}
      onMouseDown={(e) => e.stopPropagation()} onClick={(e) => e.stopPropagation()}>
      <DataGrid
        className="rdg-light de-grid"
        columns={columns}
        rows={rows}
        rowKeyGetter={(r) => r.i}
        onRowsChange={onRowsChange}
        rowHeight={ROW_H}
        headerRowHeight={ROW_H}
        enableVirtualization={false}
        style={{ blockSize: (n + 1) * ROW_H + 2 }}
        onSelectedCellChange={({ row, column }) => {
          selected.current = row && column.key.startsWith('c:') ? { row: row.i, col: column.key.slice(2) } : null;
        }}
      />
      <button type="button" className="de-add-row" onClick={addRow}>
        <SymbolIcon name="add" size={14} /><span>Add a row</span>
      </button>
    </div>
  );
}

/** What a column of entered data holds, as the grid names types: int, float, bool or str. */
function typeOfColumn(values: unknown[]): string {
  const set = values.filter((v) => v !== null && v !== undefined && v !== '');
  if (!set.length) return '';
  if (set.every((v) => typeof v === 'boolean')) return 'bool';
  if (set.every((v) => typeof v === 'number')) return set.every((v) => Number.isInteger(v)) ? 'int' : 'float';
  return 'str';
}
