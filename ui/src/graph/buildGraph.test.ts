import { describe, expect, it } from 'vitest';
import benchGraphRaw from '../fixtures/bench-graph.json';
import miniGraphRaw from '../fixtures/mini-graph.json';
import { isGraphPayload, type GraphPayload, type GraphNode } from '../lib/envelopes';
import { STATE_META } from '../lib/format';
import {
  anchorLabel,
  anchorTone,
  buildGraph,
  DEFAULT_GRAPH_FILTER,
  filterGraphPayload,
  incidentPageNodeIds,
  PAGE_STATE_CLASS,
  type OntoFlowEdge,
  type OntoFlowNode,
} from './buildGraph';
import { columnX } from './layout';

function graph(raw: unknown): GraphPayload {
  if (!isGraphPayload(raw)) throw new Error('graph fixture failed guard');
  return raw;
}

const bench = graph(benchGraphRaw);
const mini = graph(miniGraphRaw);

function nodeById(nodes: OntoFlowNode[], id: string): OntoFlowNode {
  const found = nodes.find((node) => node.id === id);
  if (!found) throw new Error(`missing node ${id}`);
  return found;
}

function edgeById(edges: OntoFlowEdge[], id: string): OntoFlowEdge {
  const found = edges.find((edge) => edge.id === id);
  if (!found) throw new Error(`missing edge ${id}`);
  return found;
}

describe('buildGraph on the bench fixture', () => {
  const model = buildGraph(bench);

  it('creates domain, page and anchor nodes with deterministic order', () => {
    expect(model.nodes).toHaveLength(15);
    expect(model.nodes.filter((node) => node.type === 'domain')).toHaveLength(3);
    expect(model.nodes.filter((node) => node.type === 'page')).toHaveLength(6);
    expect(model.nodes.filter((node) => node.type === 'anchor')).toHaveLength(6);
    const ids = model.nodes.map((node) => node.id);
    expect(ids.slice(0, 3)).toEqual(['domain:billing', 'domain:deploy', 'domain:ingest']);
    expect(ids.slice(3, 9)).toEqual([
      'page:billing/draft-notes',
      'page:billing/refunds',
      'page:deploy/old-host',
      'page:deploy/runbook',
      'page:ingest/batches',
      'page:ingest/legacy',
    ]);
    const anchors = ids.slice(9);
    expect(anchors).toHaveLength(6);
    expect([...anchors].sort()).toEqual(anchors);
    expect(model.edges).toHaveLength(15);
    const edgeIds = model.edges.map((edge) => edge.id);
    expect([...edgeIds].sort()).toEqual(edgeIds);
  });

  it('is deterministic across runs and input permutations', () => {
    const again = buildGraph(bench);
    expect(JSON.stringify(again)).toBe(JSON.stringify(model));
    const reversed = graph({
      ...bench,
      nodes: [...bench.nodes].reverse(),
      edges: [...bench.edges].reverse(),
    });
    expect(JSON.stringify(buildGraph(reversed))).toBe(JSON.stringify(model));
    expect(buildGraph(mini).nodes.length).toBeGreaterThan(0);
  });

  it('merges shared anchors into one node with several incoming edges', () => {
    const shared = model.nodes.filter((node) => node.id === 'anchor:src/config.py#load_config');
    expect(shared).toHaveLength(1);
    const incoming = model.edges.filter(
      (edge) => edge.target === 'anchor:src/config.py#load_config' && edge.data?.kind === 'page-anchor',
    );
    expect(incoming.map((edge) => edge.source)).toEqual([
      'page:billing/refunds',
      'page:deploy/runbook',
      'page:ingest/batches',
    ]);
    expect(model.edges.filter((edge) => edge.target === shared[0].id)).toHaveLength(3);
  });

  it('marks page nodes with state classes, labels and shapes', () => {
    const fresh = nodeById(model.nodes, 'page:billing/refunds');
    expect(fresh.type).toBe('page');
    expect(fresh.className).toContain('onto-node--page');
    expect(fresh.className).toContain(PAGE_STATE_CLASS.fresh);
    expect(fresh.data.kind).toBe('page');
    if (fresh.data.kind === 'page') {
      expect(fresh.data.label).toBe('Refund posting rules');
      expect(fresh.data.stateLabel).toBe('Fresh');
      expect(fresh.data.shape).toBe(STATE_META.fresh.shape);
      expect(fresh.data.reasons).toEqual([]);
    }

    const draft = nodeById(model.nodes, 'page:billing/draft-notes');
    expect(draft.className).toContain('onto-node--draft');
    if (draft.data.kind === 'page') {
      expect(draft.data.stateLabel).toBe('Draft');
      expect(draft.data.shape).toBe('square');
    }

    const review = nodeById(model.nodes, 'page:deploy/runbook');
    expect(review.className).toContain('onto-node--needs-review');
    if (review.data.kind === 'page') {
      expect(review.data.stateLabel).toBe('Needs review');
      expect(review.data.shape).toBe('diamond');
      expect(review.data.reasons).toEqual(['anchor-changed src/deploy.py#restart_service']);
    }

    const stale = nodeById(model.nodes, 'page:deploy/old-host');
    expect(stale.className).toContain('onto-node--stale');
    if (stale.data.kind === 'page') {
      expect(stale.data.stateLabel).toBe('Stale');
      expect(stale.data.shape).toBe('triangle');
    }
  });

  it('renders domain pills and monospace anchor nodes, missing anchors flagged', () => {
    const domain = nodeById(model.nodes, 'domain:billing');
    expect(domain.className).toContain('onto-node--domain');
    if (domain.data.kind === 'domain') {
      expect(domain.data.label).toBe('billing');
      expect(domain.data.steward).toBe('billing-team');
    }

    const anchor = nodeById(model.nodes, 'anchor:src/ledger.py#Ledger.post');
    expect(anchor.className).toContain('onto-node--anchor');
    expect(anchor.className).not.toContain('onto-node--missing');
    if (anchor.data.kind === 'anchor') {
      expect(anchor.data.label).toBe('src/ledger.py#Ledger.post');
      expect(anchor.data.path).toBe('src/ledger.py');
      expect(anchor.data.symbol).toBe('Ledger.post');
      expect(anchor.data.missing).toBe(false);
    }

    const missing = nodeById(model.nodes, 'anchor:src/legacy_import.py#run');
    expect(missing.className).toContain('onto-node--missing');
    if (missing.data.kind === 'anchor') {
      expect(missing.data.missing).toBe(true);
      expect(missing.data.label).toBe('src/legacy_import.py#run');
    }
    expect(anchorLabel('src/a.py', null)).toBe('src/a.py');
    expect(anchorLabel('src/a.py', 'fn')).toBe('src/a.py#fn');
  });

  it('styles membership and anchor edges by page state and missing anchors', () => {
    const membership = edgeById(model.edges, 'edge:domain:billing->page:billing/refunds');
    expect(membership.className).toContain('onto-edge--membership');
    expect(membership.className).toContain('onto-edge--domain-page');
    expect(membership.data?.tone).toBe('membership');
    expect(membership.type).toBe('smoothstep');

    const freshEdge = edgeById(model.edges, 'edge:page:billing/refunds->anchor:src/config.py#load_config');
    expect(freshEdge.className).toContain('onto-edge--fresh');
    expect(freshEdge.data?.state).toBe('fresh');

    const reviewEdge = edgeById(
      model.edges,
      'edge:page:deploy/runbook->anchor:src/deploy.py#restart_service',
    );
    expect(reviewEdge.className).toContain('onto-edge--needs-review');
    expect(reviewEdge.data?.state).toBe('needs-review');

    const staleEdge = edgeById(model.edges, 'edge:page:deploy/old-host->anchor:src/deploy.py#retired_host');
    expect(staleEdge.className).toContain('onto-edge--stale');
    expect(staleEdge.data?.missing).toBe(true);

    const legacyEdge = edgeById(model.edges, 'edge:page:ingest/legacy->anchor:src/legacy_import.py#run');
    expect(legacyEdge.className).toContain('onto-edge--stale');

    const draftEdge = edgeById(
      model.edges,
      'edge:page:billing/draft-notes->anchor:src/ledger.py#Ledger.post',
    );
    expect(draftEdge.className).toContain('onto-edge--draft');
  });

  it('checks every page-anchor edge tone against its page state and anchor missing flag', () => {
    for (const edge of model.edges) {
      if (edge.data?.kind !== 'page-anchor') continue;
      const page = nodeById(model.nodes, edge.source);
      const anchor = nodeById(model.nodes, edge.target);
      if (page.data.kind !== 'page' || anchor.data.kind !== 'anchor') throw new Error('kind');
      expect(edge.data.tone).toBe(anchorTone(page.data.state, anchor.data.missing));
    }
    expect(anchorTone('fresh', true)).toBe('stale');
    expect(anchorTone('fresh', false)).toBe('fresh');
    expect(anchorTone('needs-review', false)).toBe('needs-review');
    expect(anchorTone('stale', false)).toBe('stale');
    expect(anchorTone('draft', false)).toBe('draft');
  });

  it('places nodes in three deterministic columns', () => {
    for (const node of model.nodes) {
      const column = node.type as 'domain' | 'page' | 'anchor';
      expect(node.position.x).toBe(columnX(column));
    }
    const domain = nodeById(model.nodes, 'domain:billing');
    const page = nodeById(model.nodes, 'page:billing/refunds');
    const anchor = nodeById(model.nodes, 'anchor:src/config.py#load_config');
    expect(domain.position.x).toBeLessThan(page.position.x);
    expect(page.position.x).toBeLessThan(anchor.position.x);
    expect(nodeById(model.nodes, 'domain:billing').position.y).toBeLessThan(
      nodeById(model.nodes, 'domain:deploy').position.y,
    );
  });

  it('supports anchor highlight: incident pages highlighted, rest dimmed', () => {
    const highlighted = buildGraph(bench, { highlightAnchor: 'src/config.py#load_config' });
    const incident = ['page:billing/refunds', 'page:deploy/runbook', 'page:ingest/batches'];
    for (const id of incident) {
      expect(nodeById(highlighted.nodes, id).className).toContain('onto-node--highlighted');
    }
    expect(nodeById(highlighted.nodes, 'page:deploy/old-host').className).toContain('onto-node--dimmed');
    expect(nodeById(highlighted.nodes, 'anchor:src/config.py#load_config').className).toContain(
      'onto-node--highlighted',
    );
    expect(nodeById(highlighted.nodes, 'anchor:src/deploy.py#restart_service').className).toContain(
      'onto-node--dimmed',
    );
    const lit = edgeById(
      highlighted.edges,
      'edge:page:billing/refunds->anchor:src/config.py#load_config',
    );
    expect(lit.className).toContain('onto-edge--highlighted');
    const dim = edgeById(
      highlighted.edges,
      'edge:page:deploy/old-host->anchor:src/deploy.py#retired_host',
    );
    expect(dim.className).toContain('onto-edge--dimmed');
    expect(highlighted.edges).toHaveLength(model.edges.length);
  });
});

describe('incident pages and graph filters', () => {
  it('lists incident page node ids for an anchor', () => {
    expect(incidentPageNodeIds(bench.edges, 'anchor:src/config.py#load_config')).toEqual([
      'page:billing/refunds',
      'page:deploy/runbook',
      'page:ingest/batches',
    ]);
    expect(incidentPageNodeIds(bench.edges, 'anchor:src/deploy.py#retired_host')).toEqual([
      'page:deploy/old-host',
    ]);
    expect(incidentPageNodeIds(bench.edges, 'anchor:missing')).toEqual([]);
  });

  it('returns an equivalent payload for the default filter', () => {
    const filtered = filterGraphPayload(bench, DEFAULT_GRAPH_FILTER);
    expect(filtered.nodes).toHaveLength(bench.nodes.length);
    expect(filtered.edges).toHaveLength(bench.edges.length);
    expect(filtered.schema).toBe('ontopunk.graph/1');
  });

  it('filters by domain keeping only its pages, edges and anchors', () => {
    const deploy = filterGraphPayload(bench, { domain: 'deploy', state: 'all' });
    const pageIds = deploy.nodes.filter((n) => n.type === 'page').map((n) => n.id);
    expect(pageIds).toEqual(['page:deploy/old-host', 'page:deploy/runbook']);
    expect(deploy.nodes.filter((n) => n.type === 'domain').map((n) => n.id)).toEqual(['domain:deploy']);
    expect(deploy.nodes.filter((n) => n.type === 'anchor').map((n) => n.id)).toEqual([
      'anchor:src/config.py#load_config',
      'anchor:src/deploy.py#restart_service',
      'anchor:src/deploy.py#retired_host',
    ]);
    expect(deploy.edges.filter((e) => e.kind === 'domain-page')).toHaveLength(2);
    expect(deploy.edges.filter((e) => e.kind === 'page-anchor')).toHaveLength(3);
    expect(deploy.domain_filter).toBe('deploy');
    const model = buildGraph(deploy);
    expect(model.nodes).toHaveLength(6);
    expect(model.edges).toHaveLength(5);
  });

  it('filters by state across domains and drops empty domains', () => {
    const stale = filterGraphPayload(bench, { domain: 'all', state: 'stale' });
    expect(stale.nodes.filter((n) => n.type === 'page').map((n) => n.id)).toEqual([
      'page:deploy/old-host',
      'page:ingest/legacy',
    ]);
    expect(stale.nodes.filter((n) => n.type === 'domain').map((n) => n.id)).toEqual([
      'domain:deploy',
      'domain:ingest',
    ]);
    expect(stale.nodes.filter((n) => n.type === 'anchor').map((n) => n.id)).toEqual([
      'anchor:src/deploy.py#retired_host',
      'anchor:src/legacy_import.py#run',
    ]);
    expect(stale.edges).toHaveLength(4);

    const fresh = filterGraphPayload(bench, { domain: 'all', state: 'fresh' });
    expect(fresh.nodes.filter((n) => n.type === 'page').map((n) => n.id)).toEqual([
      'page:billing/refunds',
      'page:ingest/batches',
    ]);
    expect(fresh.nodes.filter((n) => n.type === 'domain').map((n) => n.id)).toEqual([
      'domain:billing',
      'domain:ingest',
    ]);
    expect(fresh.nodes.filter((n) => n.type === 'anchor').map((n) => n.id)).toEqual([
      'anchor:src/config.py#load_config',
      'anchor:src/ingest.py#parse_batch',
      'anchor:src/ledger.py#Ledger.post',
    ]);
  });

  it('combines domain and state filters and yields empty graphs when nothing matches', () => {
    const filtered = filterGraphPayload(bench, { domain: 'billing', state: 'fresh' });
    expect(filtered.nodes.filter((n) => n.type === 'page').map((n) => n.id)).toEqual([
      'page:billing/refunds',
    ]);
    expect(filtered.nodes.filter((n) => n.type === 'domain').map((n) => n.id)).toEqual(['domain:billing']);
    expect(filtered.edges).toHaveLength(3);

    const none = filterGraphPayload(bench, { domain: 'billing', state: 'stale' });
    expect(none.nodes).toEqual([]);
    expect(none.edges).toEqual([]);
    expect(buildGraph(none).nodes).toEqual([]);
  });
});

describe('defensive merging of duplicated anchors', () => {
  it('merges two anchor nodes with the same anchor text and remaps edges', () => {
    const payload: GraphPayload = {
      schema: 'ontopunk.graph/1',
      domain_filter: null,
      nodes: [
        { id: 'domain:billing', type: 'domain', label: 'billing', name: 'billing', steward: null, scope: null },
        {
          id: 'page:billing/a',
          type: 'page',
          label: 'A',
          page: 'billing/a',
          domain: 'billing',
          slug: 'a',
          path: 'memory/billing/a.md',
          title: 'A',
          status: 'certified',
          state: 'fresh',
          reasons: [],
        },
        {
          id: 'page:billing/b',
          type: 'page',
          label: 'B',
          page: 'billing/b',
          domain: 'billing',
          slug: 'b',
          path: 'memory/billing/b.md',
          title: 'B',
          status: 'certified',
          state: 'needs-review',
          reasons: ['anchor-changed src/shared.py'],
        },
        {
          id: 'anchor:one',
          type: 'anchor',
          label: 'src/shared.py',
          anchor: 'src/shared.py',
          path: 'src/shared.py',
          symbol: null,
          missing: false,
        },
        {
          id: 'anchor:two',
          type: 'anchor',
          label: 'src/shared.py',
          anchor: 'src/shared.py',
          path: 'src/shared.py',
          symbol: null,
          missing: true,
        },
      ],
      edges: [
        { id: 'edge:domain:billing->page:billing/a', source: 'domain:billing', target: 'page:billing/a', kind: 'domain-page' },
        { id: 'edge:domain:billing->page:billing/b', source: 'domain:billing', target: 'page:billing/b', kind: 'domain-page' },
        { id: 'edge:page:billing/a->anchor:one', source: 'page:billing/a', target: 'anchor:one', kind: 'page-anchor' },
        { id: 'edge:page:billing/b->anchor:two', source: 'page:billing/b', target: 'anchor:two', kind: 'page-anchor' },
        { id: 'edge:page:billing/b->anchor:two', source: 'page:billing/b', target: 'anchor:two', kind: 'page-anchor' },
        { id: 'edge:dangling', source: 'page:billing/a', target: 'anchor:missing', kind: 'page-anchor' },
      ],
    };
    const model = buildGraph(payload);
    const anchors = model.nodes.filter((node) => node.type === 'anchor');
    expect(anchors).toHaveLength(1);
    expect(anchors[0].id).toBe('anchor:src/shared.py');
    if (anchors[0].data.kind === 'anchor') {
      expect(anchors[0].data.missing).toBe(true);
    }
    const anchorEdges = model.edges.filter((edge) => edge.data?.kind === 'page-anchor');
    expect(anchorEdges.map((edge) => edge.id)).toEqual([
      'edge:page:billing/a->anchor:src/shared.py',
      'edge:page:billing/b->anchor:src/shared.py',
    ]);
    for (const edge of anchorEdges) {
      expect(edge.target).toBe('anchor:src/shared.py');
    }
    // Shared anchor is missing: the edge turns red dashed even from a needs-review page.
    const mergedEdge = edgeById(model.edges, 'edge:page:billing/b->anchor:src/shared.py');
    expect(mergedEdge.className).toContain('onto-edge--stale');
    expect(model.edges.some((edge) => edge.id === 'edge:dangling')).toBe(false);
  });

  it('handles nodes list types defensively', () => {
    const empty: GraphPayload = { schema: 'ontopunk.graph/1', domain_filter: null, nodes: [] as GraphNode[], edges: [] };
    const model = buildGraph(empty);
    expect(model.nodes).toEqual([]);
    expect(model.edges).toEqual([]);
  });
});
