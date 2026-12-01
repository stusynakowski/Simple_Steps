/**
 * The diff the browser sends the server (dev_plan/142 A1, REQ-WF-007): applied
 * to the server's last answer, its edits give exactly the browser's workflow.
 * `applyEdits` below is a test oracle: the edits' shapes, not their checks,
 * which are the server's (src/SIMPLE_STEPS/workflow_doc.py).
 */
import { describe, expect, it } from 'vitest';
import { diffDocs, type DocGroup, type DocStep, type WorkflowDoc, type WorkflowEdit } from './workflowDoc';

function applyEdits(base: WorkflowDoc, edits: WorkflowEdit[]): WorkflowDoc {
  const doc: WorkflowDoc = JSON.parse(JSON.stringify(base));
  const groups = () => (doc.groups ??= []);
  const merge = (old: Record<string, unknown> | undefined, changes: unknown) => {
    const m = { ...(old ?? {}) };
    for (const [k, v] of Object.entries((changes ?? {}) as Record<string, unknown>)) {
      if (v === null) delete m[k]; else m[k] = v;
    }
    return m;
  };
  for (const e of edits) {
    const at = (id: unknown) => doc.steps.findIndex((s) => s.step_id === id);
    switch (e.op) {
      case 'step.remove': {
        const [gone] = doc.steps.splice(at(e.id), 1);
        for (const g of doc.groups ?? []) g.steps = g.steps.filter((x) => x !== gone.step_id);
        break;
      }
      case 'step.add': doc.steps.splice(e.index as number, 0, e.step as DocStep); break;
      case 'step.move': {
        const [s] = doc.steps.splice(at(e.id), 1);
        doc.steps.splice(e.index as number, 0, s);
        break;
      }
      case 'step.set': {
        const s = doc.steps[at(e.id)];
        if ('label' in e) s.label = e.label as string;
        if ('formula' in e) s.formula = e.formula as string;
        if ('config' in e) s.config = e.config as Record<string, unknown>;
        if ('meta' in e) {
          const m = merge(s.meta, e.meta);
          if (Object.keys(m).length) s.meta = m; else delete s.meta;
        }
        break;
      }
      case 'group.remove': doc.groups = groups().filter((g) => g.name !== e.name); break;
      case 'group.set': {
        const old = groups().find((g) => g.name === e.name);
        const m = merge(old?.meta, e.meta);
        const g: DocGroup = { name: e.name as string, steps: [...(e.steps as string[])],
          ...(Object.keys(m).length ? { meta: m } : {}) };
        const list = groups();
        if (old) list[list.indexOf(old)] = g; else list.splice(list.length, 0, g);
        break;
      }
      case 'resource.remove': delete doc.resources?.[e.name as string]; break;
      case 'resource.set': (doc.resources ??= {})[e.name as string] = e.declaration; break;
      case 'workflow.set': {
        if ('name' in e) doc.name = e.name as string;
        if ('meta' in e) doc.meta = merge(doc.meta, e.meta);
        break;
      }
      default: throw new Error(`no edit ${e.op}`);
    }
  }
  return doc;
}

const step = (id: string, label = id, formula = ''): DocStep => ({ step_id: id, label, formula });
const base = (): WorkflowDoc => ({
  id: 'w', name: 'W', steps: [step('a', 'nums', '=src()'), step('b'), step('c')],
  groups: [{ name: 'g', steps: ['b', 'c'] }],
});

/** The same workflow, whatever order groups and keys happen to be in. */
const canon = (d: WorkflowDoc) => JSON.parse(JSON.stringify({
  ...d, groups: [...(d.groups ?? [])].sort((x, y) => x.name.localeCompare(y.name)),
}, (_k, v) => (v && typeof v === 'object' && !Array.isArray(v)
  ? Object.fromEntries(Object.entries(v).sort(([x], [y]) => x.localeCompare(y))) : v)));

const roundTrips = (a: WorkflowDoc, b: WorkflowDoc) =>
  expect(canon(applyEdits(a, diffDocs(a, b)))).toEqual(canon(b));

describe('diffDocs (REQ-WF-007)', () => {
  it('sends nothing when nothing changed', () => {
    expect(diffDocs(base(), base())).toEqual([]);
  });

  it('a formula change is one step.set', () => {
    const b = base(); b.steps[1].formula = '=f()';
    expect(diffDocs(base(), b)).toEqual([{ op: 'step.set', id: 'b', formula: '=f()' }]);
  });

  it('a removed meta key is sent as null', () => {
    const a = base(); a.steps[0].meta = { notes: 'x', step_color: '#fff' };
    const b = base(); b.steps[0].meta = { step_color: '#fff' };
    expect(diffDocs(a, b)).toEqual([{ op: 'step.set', id: 'a', meta: { notes: null } }]);
  });

  it('a step moving between groups leaves one before joining the other', () => {
    const a = base(); a.groups = [{ name: 'h', steps: ['a'] }, { name: 'g', steps: ['b', 'c'] }];
    const b = base(); b.groups = [{ name: 'h', steps: ['a', 'b'] }, { name: 'g', steps: ['c'] }];
    expect(diffDocs(a, b).map((e) => `${e.op} ${e.name}`)).toEqual(['group.set g', 'group.set h']);
  });

  it('remove, add and reorder at once', () => {
    const b = base(); b.steps = [step('c'), step('x', 'new'), step('a', 'nums', '=src()')];
    b.groups = [{ name: 'g', steps: ['c'] }];
    roundTrips(base(), b);
  });

  it('round-trips random edits (300 seeded cases)', () => {
    let seed = 42;
    const rand = () => ((seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31);
    const pick = <T,>(xs: T[]) => xs[Math.floor(rand() * xs.length)];
    const mk = (id: string): DocStep => ({ ...step(id, `s_${id}`, pick(['', '=x()', '=y()'])),
      ...(rand() < 0.3 ? { meta: { notes: pick(['p', 'q']) } } : {}) });
    const groupsOf = (steps: DocStep[]): DocGroup[] => {
      const ids = steps.map((s) => s.step_id).filter(() => rand() < 0.4);
      return ids.length ? [{ name: pick(['g', 'h']), steps: ids,
        ...(rand() < 0.3 ? { meta: { color: '#000' } } : {}) }] : [];
    };
    for (let n = 0; n < 300; n++) {
      const aSteps = ['a', 'b', 'c', 'd', 'e', 'f'].filter(() => rand() < 0.7).map(mk);
      const a: WorkflowDoc = { id: 'w', name: 'W', steps: aSteps, groups: groupsOf(aSteps),
        resources: rand() < 0.5 ? { db: { type: 'DB' } } : {}, meta: rand() < 0.5 ? { notes: 'n' } : {} };
      const kept = aSteps.filter(() => rand() < 0.8).map((s) => (rand() < 0.3 ? { ...s, formula: '=z()' } : s));
      const added = ['x', 'y'].filter(() => rand() < 0.3).map(mk);
      const bSteps = [...kept, ...added].sort(() => rand() - 0.5);
      const b: WorkflowDoc = { id: 'w', name: rand() < 0.2 ? 'W2' : 'W', steps: bSteps, groups: groupsOf(bSteps),
        resources: rand() < 0.5 ? { db: { type: 'DB', url: 'u' } } : {}, meta: rand() < 0.5 ? { notes: 'm' } : {} };
      roundTrips(a, b);
    }
  });
});
