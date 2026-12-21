import { useLayoutEffect, useRef, useState } from 'react';
import type { StepGroup, Workflow } from '../types/models';
import { StepPop, popUnder, type PopAt } from './StepMenu';
import SymbolIcon from './SymbolIcon';
import { useHoverTip } from './useHoverTip';

/**
 * Workflow management (owner, 2026-12-21): a ⋮ right of the workflow's run
 * options, shown only when asked for. It opens the workflow's **sections**
 * (consecutive steps under one header; the UI's word, core 1.x's "stage",
 * the code's "group") and a new section made from a map of its steps: click
 * a step, shift-click another, name it, Make section. A step's "Start a
 * section here" opens it with that step picked. Each section's own running,
 * notes and settings are on its band (StepGroupPops).
 */
export default function WorkflowSections({ workflow, open, pick, onOpen, onClose, colorOfStep, colorOfGroup, onGroup }: {
  workflow: Workflow;
  open: boolean;
  /** A step to start the new group from (a step's "Group this step"). */
  pick: string | null;
  onOpen: () => void;
  onClose: () => void;
  colorOfStep: (id: string) => string;
  colorOfGroup: (group: StepGroup) => string;
  /** Group the consecutive steps *ids*, named *name* (or the next `group N`). */
  onGroup: (ids: string[], name: string) => void;
}) {
  const button = useRef<HTMLButtonElement>(null);
  const [at, setAt] = useState<PopAt | null>(null);
  const groups = workflow.groups ?? [];
  const steps = workflow.steps;
  const groupOf = (id: string) => groups.find((g) => g.steps.includes(id));
  const { tipProps, tip } = useHoverTip('Workflow management', open);

  // The picked run of steps, as indexes (from ≤ to once ordered), and the new group's name.
  const [sel, setSel] = useState<{ from: number; to: number } | null>(null);
  const [name, setName] = useState('');
  useLayoutEffect(() => {
    if (!open) return;
    if (button.current) setAt(popUnder(button.current.getBoundingClientRect()));
    const i = pick ? steps.findIndex((s) => s.id === pick) : -1;
    setSel(i >= 0 ? { from: i, to: i } : null);
    setName('');
    // Only on opening: later edits to the steps keep the pick as it is.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, pick]);

  const lo = sel ? Math.min(sel.from, sel.to) : -1;
  const hi = sel ? Math.max(sel.from, sel.to) : -1;
  const picked = sel ? steps.slice(lo, hi + 1) : [];
  const clash = picked.find((s) => groupOf(s.id));
  const choose = (i: number, extend: boolean) => setSel((s) => (extend && s ? { from: s.from, to: i } : { from: i, to: i }));
  const group = () => {
    if (!picked.length || clash) return;
    onGroup(picked.map((s) => s.id), name.trim());
    setSel(null);
    setName('');
  };

  return (
    // Drawn as the run options' button is, beside it (owner, 2026-12-21).
    <div className="step-menu">
      <button
        ref={button}
        type="button"
        className={`btn-icon step-menu-toggle ut-btn ut-btn-run-options${open ? ' active' : ''}`}
        aria-label="Workflow management"
        aria-haspopup="dialog"
        data-testid="workflow-menu"
        aria-expanded={open}
        onClick={() => (open ? onClose() : onOpen())}
        {...tipProps}
      >
        <SymbolIcon name="more_vert" size={18} />
      </button>
      {tip}
      {open && at && (
        <StepPop at={at} label="Workflow management" title="Sections" anchor={button} onClose={onClose} testId="workflow-menu-pop">
          {groups.length === 0 ? (
            <div className="wm-empty">No sections yet.</div>
          ) : (
            <div className="wm-list">
              {groups.map((g) => {
                const first = steps.find((s) => s.id === g.steps[0])?.label ?? '?';
                const last = steps.find((s) => s.id === g.steps[g.steps.length - 1])?.label ?? '?';
                return (
                  <div key={g.name} className="wm-group-row" data-testid={`wm-group-${g.name}`}>
                    <span className="wm-swatch" style={{ background: colorOfGroup(g) }} />
                    <span className="wm-group-name">{g.name}</span>
                    <span className="wm-group-steps">
                      {g.steps.length === 1 ? first : `${first} – ${last}`}
                    </span>
                    <span className="wm-group-count">{g.steps.length}</span>
                  </div>
                );
              })}
            </div>
          )}

          <div className="step-menu-subheader">New section</div>
          <div className="wm-map" data-testid="wm-map">
            {steps.map((s, i) => {
              const g = groupOf(s.id);
              const on = sel !== null && i >= lo && i <= hi;
              return (
                <button
                  key={s.id}
                  type="button"
                  className={`wm-chip${on ? ' on' : ''}${g ? ' grouped' : ''}`}
                  style={{ '--chip': colorOfStep(s.id), '--group': g ? colorOfGroup(g) : 'transparent' } as React.CSSProperties}
                  title={g ? `${s.label}: in ${g.name}` : s.label}
                  data-testid={`wm-chip-${s.label}`}
                  onClick={(e) => choose(i, e.shiftKey)}
                >
                  {s.label}
                </button>
              );
            })}
          </div>
          {clash
            ? <div className="wm-error">{clash.label} is already in {groupOf(clash.id)!.name}.</div>
            : <div className="wm-hint">Click a step; shift-click to take in the steps up to another.</div>}
          <div className="wm-new">
            <input
              className="wm-name"
              value={name}
              placeholder="Name (optional)"
              aria-label="The new section's name"
              data-testid="wm-name"
              onChange={(e) => setName(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') group(); }}
            />
            <button type="button" className="wm-group-btn" disabled={!picked.length || !!clash} data-testid="wm-group" onClick={group}>
              Make section
            </button>
          </div>
        </StepPop>
      )}
    </div>
  );
}
