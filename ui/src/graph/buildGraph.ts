// From ontopunk.graph/1 to React Flow nodes/edges, merging shared anchors and pure filters.

import type { Edge, Node } from '@xyflow/react';
import type {
  AnchorGraphNode,
  DomainGraphNode,
  GraphEdge,
  GraphNode,
  GraphPayload,
  PageGraphNode,
  StateName,
} from '../lib/envelopes';
import type { StateFilter } from '../lib/filters';
import { STATE_META } from '../lib/format';
import type { ShapeName } from '../lib/shapes';
import { compareIds, layoutNodes } from './layout';

export type GraphNodeType = 'domain' | 'page' | 'anchor';

export type DomainFlowData = {
  kind: 'domain';
  label: string;
  name: string;
  steward: string | null;
  scope: string | null;
};

export type PageFlowData = {
  kind: 'page';
  label: string;
  pageId: string;
  domain: string;
  slug: string;
  title: string;
  state: StateName;
  stateLabel: string;
  shape: ShapeName;
  reasons: string[];
};

export type AnchorFlowData = {
  kind: 'anchor';
  label: string;
  anchor: string;
  path: string;
  symbol: string | null;
  missing: boolean;
};

export type FlowNodeData = DomainFlowData | PageFlowData | AnchorFlowData;

export type OntoFlowNode = Node<FlowNodeData, GraphNodeType>;

export type EdgeTone = 'membership' | 'fresh' | 'needs-review' | 'stale' | 'draft';

export type EdgeFlowData = {
  kind: 'domain-page' | 'page-anchor';
  tone: EdgeTone;
  state: StateName | null;
  missing: boolean;
};

export type OntoFlowEdge = Edge<EdgeFlowData>;

export interface GraphModel {
  nodes: OntoFlowNode[];
  edges: OntoFlowEdge[];
}

export interface BuildGraphOptions {
  highlightAnchor?: string | null;
}

export interface GraphFilter {
  domain: 'all' | string;
  state: StateFilter;
}

export const DEFAULT_GRAPH_FILTER: GraphFilter = { domain: 'all', state: 'all' };

export const PAGE_STATE_CLASS: Record<StateName, string> = {
  fresh: 'onto-node--fresh',
  'needs-review': 'onto-node--needs-review',
  stale: 'onto-node--stale',
  draft: 'onto-node--draft',
};

export function anchorTone(state: StateName, missing: boolean): EdgeTone {
  if (missing) return 'stale';
  switch (state) {
    case 'needs-review':
      return 'needs-review';
    case 'stale':
      return 'stale';
    case 'draft':
      return 'draft';
    case 'fresh':
      return 'fresh';
  }
}

function domainNodeId(name: string): string {
  return `domain:${name}`;
}

function pageNodeId(page: string): string {
  return `page:${page}`;
}

function anchorNodeId(anchor: string): string {
  return `anchor:${anchor}`;
}

export function anchorLabel(path: string, symbol: string | null): string {
  return symbol === null ? path : `${path}#${symbol}`;
}

interface CanonicalGraph {
  domains: Map<string, DomainGraphNode>;
  pages: Map<string, PageGraphNode>;
  anchors: Map<string, AnchorGraphNode>;
  edges: GraphEdge[];
}

// Merge duplicate nodes (same anchor text = one node) and remap edges.
function canonicalize(payload: GraphPayload): CanonicalGraph {
  const domains = new Map<string, DomainGraphNode>();
  const pages = new Map<string, PageGraphNode>();
  const anchors = new Map<string, AnchorGraphNode>();
  const domainIdToName = new Map<string, string>();
  const pageIdToPage = new Map<string, string>();
  const anchorIdToText = new Map<string, string>();

  for (const node of payload.nodes as GraphNode[]) {
    if (node.type === 'domain') {
      domainIdToName.set(node.id, node.name);
      if (!domains.has(node.name)) domains.set(node.name, { ...node, id: domainNodeId(node.name) });
    } else if (node.type === 'page') {
      pageIdToPage.set(node.id, node.page);
      if (!pages.has(node.page)) pages.set(node.page, { ...node, id: pageNodeId(node.page) });
    } else if (node.type === 'anchor') {
      anchorIdToText.set(node.id, node.anchor);
      const existing = anchors.get(node.anchor);
      if (existing) {
        if (node.missing) existing.missing = true;
        if (!existing.label && node.label) existing.label = node.label;
      } else {
        anchors.set(node.anchor, { ...node, id: anchorNodeId(node.anchor) });
      }
    }
  }

  const edgeMap = new Map<string, GraphEdge>();
  for (const edge of payload.edges) {
    if (edge.kind === 'domain-page') {
      const domainName = domainIdToName.get(edge.source);
      const page = pageIdToPage.get(edge.target);
      if (domainName === undefined || page === undefined) continue;
      if (!domains.has(domainName) || !pages.has(page)) continue;
      const source = domainNodeId(domainName);
      const target = pageNodeId(page);
      const id = `edge:${source}->${target}`;
      edgeMap.set(id, { id, source, target, kind: 'domain-page' });
    } else if (edge.kind === 'page-anchor') {
      const page = pageIdToPage.get(edge.source);
      const anchorText = anchorIdToText.get(edge.target);
      if (page === undefined || anchorText === undefined) continue;
      if (!pages.has(page) || !anchors.has(anchorText)) continue;
      const source = pageNodeId(page);
      const target = anchorNodeId(anchorText);
      const id = `edge:${source}->${target}`;
      edgeMap.set(id, { id, source, target, kind: 'page-anchor' });
    }
  }

  const sortedEdges = [...edgeMap.values()].sort((a, b) => compareIds(a.id, b.id));
  return { domains, pages, anchors, edges: sortedEdges };
}

export function incidentPageNodeIds(
  edges: Array<Pick<GraphEdge, 'source' | 'target' | 'kind'>>,
  anchorNodeIdValue: string,
): string[] {
  const ids = new Set<string>();
  for (const edge of edges) {
    if (edge.kind === 'page-anchor' && edge.target === anchorNodeIdValue) {
      ids.add(edge.source);
    }
  }
  return [...ids].sort(compareIds);
}

export function buildGraph(payload: GraphPayload, options: BuildGraphOptions = {}): GraphModel {
  const graph = canonicalize(payload);
  const highlight = options.highlightAnchor ?? null;
  const highlightNodeId = highlight !== null && graph.anchors.has(highlight) ? anchorNodeId(highlight) : null;
  const highlightedPages =
    highlightNodeId === null ? new Set<string>() : new Set(incidentPageNodeIds(graph.edges, highlightNodeId));

  const domainList = [...graph.domains.values()].sort((a, b) => compareIds(a.name, b.name));
  const pageList = [...graph.pages.values()].sort((a, b) => compareIds(a.page, b.page));
  const anchorList = [...graph.anchors.values()].sort((a, b) => compareIds(a.anchor, b.anchor));

  const layout = layoutNodes([
    ...domainList.map((node) => ({ id: node.id, type: 'domain' })),
    ...pageList.map((node) => ({ id: node.id, type: 'page' })),
    ...anchorList.map((node) => ({ id: node.id, type: 'anchor' })),
  ]);

  const nodes: OntoFlowNode[] = [];

  for (const node of domainList) {
    const dimmed = highlightNodeId !== null;
    nodes.push({
      id: node.id,
      type: 'domain',
      position: layout.get(node.id) ?? { x: 0, y: 0 },
      className: ['onto-node', 'onto-node--domain', dimmed ? 'onto-node--dimmed' : ''].filter(Boolean).join(' '),
      draggable: false,
      connectable: false,
      data: {
        kind: 'domain',
        label: node.name,
        name: node.name,
        steward: node.steward,
        scope: node.scope,
      },
    });
  }

  for (const node of pageList) {
    const meta = STATE_META[node.state];
    const incident = highlightedPages.has(node.id);
    const classes = ['onto-node', 'onto-node--page', PAGE_STATE_CLASS[node.state]];
    if (highlightNodeId !== null) {
      classes.push(incident ? 'onto-node--highlighted' : 'onto-node--dimmed');
    }
    nodes.push({
      id: node.id,
      type: 'page',
      position: layout.get(node.id) ?? { x: 0, y: 0 },
      className: classes.join(' '),
      draggable: false,
      connectable: false,
      data: {
        kind: 'page',
        label: node.title ?? node.page,
        pageId: node.page,
        domain: node.domain,
        slug: node.slug,
        title: node.title ?? node.page,
        state: node.state,
        stateLabel: meta.label,
        shape: meta.shape,
        reasons: [...node.reasons],
      },
    });
  }

  for (const node of anchorList) {
    const classes = ['onto-node', 'onto-node--anchor'];
    if (node.missing) classes.push('onto-node--missing');
    if (highlightNodeId !== null) {
      classes.push(node.id === highlightNodeId ? 'onto-node--highlighted' : 'onto-node--dimmed');
    }
    nodes.push({
      id: node.id,
      type: 'anchor',
      position: layout.get(node.id) ?? { x: 0, y: 0 },
      className: classes.join(' '),
      draggable: false,
      connectable: false,
      data: {
        kind: 'anchor',
        label: anchorLabel(node.path, node.symbol),
        anchor: node.anchor,
        path: node.path,
        symbol: node.symbol,
        missing: node.missing,
      },
    });
  }

  const edges: OntoFlowEdge[] = [];
  for (const edge of graph.edges) {
    if (edge.kind === 'domain-page') {
      const page = graph.pages.get(edge.target.slice('page:'.length));
      const incident = page !== undefined && highlightedPages.has(page.id);
      const classes = ['onto-edge', 'onto-edge--domain-page', 'onto-edge--membership'];
      if (highlightNodeId !== null) {
        classes.push(incident ? 'onto-edge--highlighted' : 'onto-edge--dimmed');
      }
      edges.push({
        id: edge.id,
        source: edge.source,
        target: edge.target,
        type: 'smoothstep',
        className: classes.join(' '),
        data: {
          kind: 'domain-page',
          tone: 'membership',
          state: page?.state ?? null,
          missing: false,
        },
      });
      continue;
    }
    const page = graph.pages.get(edge.source.slice('page:'.length));
    const anchorText = edge.target.slice('anchor:'.length);
    const anchor = graph.anchors.get(anchorText);
    if (page === undefined || anchor === undefined) continue;
    const tone = anchorTone(page.state, anchor.missing);
    const incident = highlightedPages.has(page.id) && edge.target === highlightNodeId;
    const classes = ['onto-edge', 'onto-edge--page-anchor', `onto-edge--${tone}`];
    if (highlightNodeId !== null) {
      classes.push(incident ? 'onto-edge--highlighted' : 'onto-edge--dimmed');
    }
    edges.push({
      id: edge.id,
      source: edge.source,
      target: edge.target,
      type: 'smoothstep',
      className: classes.join(' '),
      data: {
        kind: 'page-anchor',
        tone,
        state: page.state,
        missing: anchor.missing,
      },
    });
  }

  return { nodes, edges };
}

// Filter the graph payload by domain and state keeping deterministic order.
export function filterGraphPayload(payload: GraphPayload, filter: GraphFilter): GraphPayload {
  if (filter.domain === 'all' && filter.state === 'all') {
    return { ...payload, nodes: [...payload.nodes], edges: [...payload.edges] };
  }
  const domains = payload.nodes.filter((node) => node.type === 'domain') as DomainGraphNode[];
  const pages = payload.nodes.filter((node) => node.type === 'page') as PageGraphNode[];
  const anchors = payload.nodes.filter((node) => node.type === 'anchor') as AnchorGraphNode[];

  const keptPages = pages.filter((page) => {
    if (filter.domain !== 'all' && page.domain !== filter.domain) return false;
    if (filter.state !== 'all' && page.state !== filter.state) return false;
    return true;
  });
  const keptPageIds = new Set(keptPages.map((page) => page.id));
  const anchorIds = new Set(anchors.map((anchor) => anchor.id));

  const keptDomains = domains.filter((domain) => {
    if (filter.domain !== 'all' && domain.name !== filter.domain) return false;
    if (filter.state !== 'all') {
      return keptPages.some((page) => page.domain === domain.name);
    }
    return true;
  });
  const keptDomainNames = new Set(keptDomains.map((domain) => domain.name));

  const edges = payload.edges.filter((edge) => {
    if (edge.kind === 'domain-page') {
      return keptDomainNames.has(edge.source.slice('domain:'.length)) && keptPageIds.has(edge.target);
    }
    return keptPageIds.has(edge.source) && anchorIds.has(edge.target);
  });

  const keptAnchorIds = new Set<string>();
  for (const edge of edges) {
    if (edge.kind === 'page-anchor') keptAnchorIds.add(edge.target);
  }
  const keptAnchors = anchors.filter((anchor) => keptAnchorIds.has(anchor.id));

  return {
    schema: payload.schema,
    domain_filter: filter.domain === 'all' ? payload.domain_filter : filter.domain,
    nodes: [...keptDomains, ...keptPages, ...keptAnchors],
    edges,
  };
}
