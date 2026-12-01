/**
 * The workflow as the server owns it (dev_plan/142 A1): the saved file's own
 * shape, and the edits that change it (`src/SIMPLE_STEPS/workflow_doc.py`).
 *
 * The browser still edits its copy in place; what it sends the server is the
 * difference from the server's last answer, as edits (`diffDocs`). The
 * server's answer is the next base. A3 replaces the diff with each edit sent
 * where it is made.
 */
import type { Step, StepGroup, Workflow } from '../types/models';

export interface DocStep {
  step_id: string;
  label: string;
  formula: string;
  config?: Record<string, unknown>;
  meta?: Record<string, unknown>;
  operation_id?: string;
}

export interface DocGroup {
  name: string;
  steps: string[];
  meta?: Record<string, unknown>;
}

export interface WorkflowDoc {
  id: string;
  name: string;
  created_at?: string;
  meta?: Record<string, unknown>;
  resources?: Record<string, unknown>;
  groups?: DocGroup[];
  steps: DocStep[];
  [section: string]: unknown;
}

export type WorkflowEdit = { op: string } & Record<string, unknown>;

/** What a step saves beyond its formula: colour, notes, width, hidden rows. */
export function stepMeta(s: Step): Record<string, unknown> | undefined {
  const meta: Record<string, unknown> = {
    ...(s.step_color ? { step_color: s.step_color } : {}),
    ...(s.notes ? { notes: s.notes } : {}),
    ...(s.step_width ? { step_width: s.step_width } : {}),
    ...(s.hidden_rows?.length ? { hidden_rows: s.hidden_rows } : {}),
  };
  return Object.keys(meta).length ? meta : undefined;
}

/** A step as the document holds it. */
export function docStep(s: Step): DocStep {
  const meta = stepMeta(s);
  return {
    step_id: s.id,
    operation_id: s.process_type,
    label: s.label,
    config: s.configuration,
    formula: s.formula ?? s.operation ?? '',
    ...(meta ? { meta } : {}),
  };
}

/** A group as the document holds it: its name, its steps' ids, its colour and notes. */
export function docGroup({ name, steps, meta }: StepGroup): DocGroup {
  return { name, steps: [...steps], ...(meta && Object.keys(meta).length ? { meta } : {}) };
}

/** The browser's workflow as the document: what a save writes and the server owns. */
export function toDoc(wf: Workflow): WorkflowDoc {
  return {
    // Sections this app doesn't edit go back exactly as they were loaded.
    ...(wf.sections ?? {}),
    ...(wf.meta ? { meta: wf.meta } : {}),
    ...(wf.resources ? { resources: wf.resources } : {}),
    ...(wf.groups?.length ? { groups: wf.groups.map(docGroup) } : {}),
    id: wf.id,
    name: wf.name,
    created_at: wf.created_at,
    steps: wf.steps.map(docStep),
  };
}

const same = (a: unknown, b: unknown) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

/** Meta changes from *a* to *b*: changed keys, and removed ones as null. */
function metaChanges(a: Record<string, unknown> = {}, b: Record<string, unknown> = {}) {
  const out: Record<string, unknown> = {};
  for (const k of Object.keys(b)) if (!same(a[k], b[k])) out[k] = b[k];
  for (const k of Object.keys(a)) if (!(k in b)) out[k] = null;
  return out;
}

/**
 * The edits that turn *base* into *doc*, in an order the server applies:
 * removals, then additions at their place, then moves, then changed fields;
 * then groups, resources and the workflow's own name and notes.
 */
export function diffDocs(base: WorkflowDoc, doc: WorkflowDoc): WorkflowEdit[] {
  const edits: WorkflowEdit[] = [];
  const want = new Map(doc.steps.map((s) => [s.step_id, s]));
  const had = new Map(base.steps.map((s) => [s.step_id, s]));

  // Groups first lose steps that are about to go, so no edit sees a stale id.
  const order = base.steps.map((s) => s.step_id).filter((id) => want.has(id));
  for (const s of base.steps) {
    if (!want.has(s.step_id)) edits.push({ op: 'step.remove', id: s.step_id });
  }
  doc.steps.forEach((s, i) => {
    if (!had.has(s.step_id)) {
      const at = Math.min(i, order.length);
      edits.push({ op: 'step.add', index: at, step: s });
      order.splice(at, 0, s.step_id);
    }
  });
  doc.steps.forEach((s, i) => {
    if (order[i] !== s.step_id) {
      edits.push({ op: 'step.move', id: s.step_id, index: i });
      order.splice(order.indexOf(s.step_id), 1);
      order.splice(i, 0, s.step_id);
    }
  });
  for (const s of doc.steps) {
    const b = had.get(s.step_id);
    if (!b) continue;
    const change: WorkflowEdit = { op: 'step.set', id: s.step_id };
    if (b.label !== s.label) change.label = s.label;
    if ((b.formula ?? '') !== (s.formula ?? '')) change.formula = s.formula;
    if (!same(b.config, s.config)) change.config = s.config ?? {};
    const meta = metaChanges(b.meta, s.meta);
    if (Object.keys(meta).length) change.meta = meta;
    if (Object.keys(change).length > 2) edits.push(change);
  }

  const groupsWant = new Map((doc.groups ?? []).map((g) => [g.name, g]));
  for (const g of base.groups ?? []) {
    if (!groupsWant.has(g.name)) edits.push({ op: 'group.remove', name: g.name });
  }
  const groupsHad = new Map((base.groups ?? []).map((g) => [g.name, g]));
  const groupSets: { shrinks: boolean; edit: WorkflowEdit }[] = [];
  for (const g of doc.groups ?? []) {
    const b = groupsHad.get(g.name);
    if (!b || !same(b.steps, g.steps) || !same(b.meta, g.meta)) {
      // group.set merges meta: removed keys go as null.
      const meta = { ...(g.meta ?? {}), ...Object.fromEntries(
        Object.keys(b?.meta ?? {}).filter((k) => !(k in (g.meta ?? {}))).map((k) => [k, null])) };
      groupSets.push({
        shrinks: !!b && g.steps.every((id) => b.steps.includes(id)),
        edit: { op: 'group.set', name: g.name, steps: g.steps, ...(Object.keys(meta).length ? { meta } : {}) },
      });
    }
  }
  // A step moving between groups leaves one before it joins the other: a
  // step is in one group at a time, after every edit.
  for (const { edit } of groupSets.filter((x) => x.shrinks)) edits.push(edit);
  for (const { edit } of groupSets.filter((x) => !x.shrinks)) edits.push(edit);

  const resWant = doc.resources ?? {};
  const resHad = base.resources ?? {};
  for (const name of Object.keys(resHad)) {
    if (!(name in resWant)) edits.push({ op: 'resource.remove', name });
  }
  for (const [name, declaration] of Object.entries(resWant)) {
    if (!same(resHad[name], declaration)) edits.push({ op: 'resource.set', name, declaration });
  }

  const wfChange: WorkflowEdit = { op: 'workflow.set' };
  if (base.name !== doc.name && doc.name?.trim()) wfChange.name = doc.name;
  const wfMeta = metaChanges(base.meta, doc.meta);
  if (Object.keys(wfMeta).length) wfChange.meta = wfMeta;
  if (Object.keys(wfChange).length > 1) edits.push(wfChange);
  return edits;
}
