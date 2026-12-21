import { describe, expect, it } from 'vitest';
import {
  COLUMN_GAP,
  COLUMN_ORDER,
  LEFT_PADDING,
  NODE_WIDTH,
  ROW_GAP,
  TOP_PADDING,
  columnForType,
  columnX,
  compareIds,
  layoutBounds,
  layoutNodes,
  sortColumnIds,
  type LayoutInput,
} from './layout';

const sample: LayoutInput[] = [
  { id: 'anchor:src/b.py', type: 'anchor' },
  { id: 'page:billing/refunds', type: 'page' },
  { id: 'domain:billing', type: 'domain' },
  { id: 'anchor:src/a.py', type: 'anchor' },
  { id: 'page:deploy/runbook', type: 'page' },
  { id: 'domain:deploy', type: 'domain' },
  { id: 'page:billing/draft-notes', type: 'page' },
];

function asObject(map: Map<string, { x: number; y: number }>): Record<string, { x: number; y: number }> {
  return Object.fromEntries([...map.entries()].sort(([a], [b]) => compareIds(a, b)));
}

describe('deterministic three-column layout', () => {
  it('orders columns left to right: domains, pages, anchors', () => {
    expect(COLUMN_ORDER).toEqual(['domain', 'page', 'anchor']);
    expect(columnX('domain')).toBe(LEFT_PADDING);
    expect(columnX('page')).toBe(LEFT_PADDING + NODE_WIDTH.domain + COLUMN_GAP);
    expect(columnX('anchor')).toBe(
      LEFT_PADDING + NODE_WIDTH.domain + COLUMN_GAP + NODE_WIDTH.page + COLUMN_GAP,
    );
    expect(columnX('domain')).toBeLessThan(columnX('page'));
    expect(columnX('page')).toBeLessThan(columnX('anchor'));
  });

  it('assigns a position to every node with x fixed per column', () => {
    const positions = layoutNodes(sample);
    expect(positions.size).toBe(sample.length);
    for (const node of sample) {
      const point = positions.get(node.id);
      expect(point, node.id).toBeDefined();
      expect(point!.x).toBe(columnX(node.type as 'domain' | 'page' | 'anchor'));
      expect(point!.y).toBeGreaterThanOrEqual(TOP_PADDING);
    }
  });

  it('sorts rows by id within each column', () => {
    const positions = layoutNodes(sample);
    const domainYs = ['domain:billing', 'domain:deploy'].map((id) => positions.get(id)!.y);
    expect(domainYs).toEqual([TOP_PADDING, TOP_PADDING + ROW_GAP]);
    const pageYs = ['page:billing/draft-notes', 'page:billing/refunds', 'page:deploy/runbook'].map(
      (id) => positions.get(id)!.y,
    );
    expect(pageYs).toEqual([
      TOP_PADDING,
      TOP_PADDING + ROW_GAP,
      TOP_PADDING + 2 * ROW_GAP,
    ]);
    const anchorYs = ['anchor:src/a.py', 'anchor:src/b.py'].map((id) => positions.get(id)!.y);
    expect(anchorYs).toEqual([TOP_PADDING, TOP_PADDING + ROW_GAP]);
  });

  it('ignores input order and is stable across runs', () => {
    const forward = asObject(layoutNodes(sample));
    const reversed = asObject(layoutNodes([...sample].reverse()));
    const shuffled = asObject(
      layoutNodes([sample[3], sample[0], sample[5], sample[2], sample[6], sample[1], sample[4]]),
    );
    expect(reversed).toEqual(forward);
    expect(shuffled).toEqual(forward);
    expect(asObject(layoutNodes(sample))).toEqual(forward);
  });

  it('deduplicates repeated ids and rejects unknown node types', () => {
    const positions = layoutNodes([...sample, { id: 'domain:billing', type: 'domain' }]);
    expect(positions.size).toBe(sample.length);
    expect(() => layoutNodes([{ id: 'x', type: 'mystery' }])).toThrow(/unknown graph node type/);
    expect(columnForType('page')).toBe('page');
    expect(columnForType('mystery')).toBeNull();
  });

  it('sorts ids byte-wise and computes positive bounds', () => {
    expect(sortColumnIds(['page:b', 'page:a', 'page:a/b'])).toEqual([
      'page:a',
      'page:a/b',
      'page:b',
    ]);
    expect(compareIds('a', 'a')).toBe(0);
    expect(compareIds('a', 'b')).toBe(-1);
    expect(compareIds('b', 'a')).toBe(1);
    const bounds = layoutBounds(sample);
    expect(bounds.width).toBeGreaterThan(columnX('anchor'));
    expect(bounds.height).toBeGreaterThan(TOP_PADDING + 2 * ROW_GAP);
    expect(layoutBounds([]).width).toBeGreaterThan(0);
  });
});
