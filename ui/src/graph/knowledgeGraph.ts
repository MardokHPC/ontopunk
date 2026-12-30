// From ontopunk.knowledge_graph/1 to React Flow nodes/edges with dependency layout.

import type { Edge, Node } from '@xyflow/react';
import type {
  KnowledgeGraphEdge,
  KnowledgeGraphNode,
  KnowledgeGraphPayload,
  KnowledgeKind,
  KnowledgeRelation,
  KnowledgeState,
} from '../lib/envelopes';
import type { ShapeName } from '../lib/shapes';
import { compareIds } from './layout';

export type KnowledgeFlowNodeData = {
  kind: 'knowledge';
  statementId: string;
  title: string;
  statementKind: KnowledgeKind;
  domain: string;
  local: string;
  state: KnowledgeState;
  affected: boolean;
  doubtful: boolean;
  cascade: 'red' | 'yellow' | null;
  shape: ShapeName;
  proof: string | null;
  evidence: string | null;
};

export type KnowledgeFlowNode = Node<KnowledgeFlowNodeData, 'knowledge'>;

export type KnowledgeEdgeTone =
  | 'green'
  | 'yellow'
  | 'red'
  | 'proposed'
  | 'superseded'
  | 'contradicts'
  | 'supersedes'
  | 'supports'
  | 'quotes'
  | 'structural';

export type KnowledgeFlowEdgeData = {
  relation: KnowledgeRelation;
  tone: KnowledgeEdgeTone;
  active: boolean;
  label: string;
};

export type KnowledgeFlowEdge = Edge<KnowledgeFlowEdgeData>;

export interface BuildKnowledgeGraphOptions {
  selectedId?: string | null;
}

export interface KnowledgeFlowModel {
  nodes: KnowledgeFlowNode[];
  edges: KnowledgeFlowEdge[];
}

export const KNOWLEDGE_NODE_WIDTH = 300;
export const KNOWLEDGE_NODE_HEIGHT = 132;
export const KNOWLEDGE_COLUMN_GAP = 120;
export const KNOWLEDGE_ROW_GAP = 44;
export const KNOWLEDGE_TOP_PADDING = 32;
export const KNOWLEDGE_LEFT_PADDING = 32;

export const KNOWLEDGE_STATE_CLASS: Record<KnowledgeState, string> = {
  proposed: 'knowledge-node--proposed',
  justified: 'knowledge-node--justified',
  contested: 'knowledge-node--contested',
  refuted: 'knowledge-node--refuted',
  superseded: 'knowledge-node--superseded',
};

export function knowledgeShape(state: KnowledgeState, affected: boolean): ShapeName {
  if (state === 'justified' && affected) return 'diamond';
  switch (state) {
    case 'justified':
      return 'circle';
    case 'contested':
      return 'triangle';
    case 'refuted':
      return 'cross';
    case 'superseded':
      return 'hollow-diamond';
    case 'proposed':
      return 'square';
  }
}

export function knowledgeStateLabel(state: KnowledgeState, affected: boolean): string {
  return affected ? `${state} · affected` : state;
}

export function knowledgeRelationLabel(relation: KnowledgeRelation): string {
  return relation.replace(/_/g, ' ');
}

interface RankedLayout {
  positions: Map<string, { x: number; y: number }>;
}

// Premises sit on the left; derived statements move right by longest derived_from chain.
export function layoutKnowledgeNodes(
  nodes: KnowledgeGraphNode[],
  edges: KnowledgeGraphEdge[],
): RankedLayout {
  const ids = nodes.map((node) => node.id).sort(compareIds);
  const known = new Set(ids);
  const premises = new Map<string, string[]>();
  for (const id of ids) premises.set(id, []);
  for (const edge of edges) {
    if (edge.relation !== 'derived_from') continue;
    if (!known.has(edge.source) || !known.has(edge.target)) continue;
    premises.get(edge.source)?.push(edge.target);
  }

  const ranks = new Map<string, number>();
  const visiting = new Set<string>();
  const rankOf = (id: string): number => {
    const cached = ranks.get(id);
    if (cached !== undefined) return cached;
    if (visiting.has(id)) return 0;
    visiting.add(id);
    let rank = 0;
    for (const premise of premises.get(id) ?? []) {
      rank = Math.max(rank, rankOf(premise) + 1);
    }
    visiting.delete(id);
    ranks.set(id, rank);
    return rank;
  };
  for (const id of ids) rankOf(id);

  const columns = new Map<number, string[]>();
  for (const id of ids) {
    const rank = ranks.get(id) ?? 0;
    const column = columns.get(rank) ?? [];
    column.push(id);
    columns.set(rank, column);
  }
  for (const column of columns.values()) column.sort(compareIds);
  const maxRows = Math.max(1, ...[...columns.values()].map((column) => column.length));
  const rowStep = KNOWLEDGE_NODE_HEIGHT + KNOWLEDGE_ROW_GAP;
  const positions = new Map<string, { x: number; y: number }>();
  for (const [rank, column] of columns) {
    const offset = ((maxRows - column.length) * rowStep) / 2;
    column.forEach((id, index) => {
      positions.set(id, {
        x: KNOWLEDGE_LEFT_PADDING + rank * (KNOWLEDGE_NODE_WIDTH + KNOWLEDGE_COLUMN_GAP),
        y: KNOWLEDGE_TOP_PADDING + offset + index * rowStep,
      });
    });
  }
  return { positions };
}

export function buildKnowledgeGraph(
  payload: KnowledgeGraphPayload,
  options: BuildKnowledgeGraphOptions = {},
): KnowledgeFlowModel {
  const selectedId = options.selectedId ?? null;
  const byId = new Map(payload.nodes.map((node) => [node.id, node]));
  const red = new Set<string>();
  const yellow = new Set<string>();
  for (const impact of Object.values(payload.impact)) {
    for (const id of impact.red) red.add(id);
    for (const id of impact.yellow) yellow.add(id);
  }
  const doubtful = new Set(Object.keys(payload.impact));
  const { positions } = layoutKnowledgeNodes(payload.nodes, payload.edges);

  const ordered = [...payload.nodes].sort((a, b) => compareIds(a.id, b.id));
  const nodes: KnowledgeFlowNode[] = ordered.map((node) => {
    const classes = [
      'knowledge-node',
      KNOWLEDGE_STATE_CLASS[node.state],
      node.affected ? 'knowledge-node--affected' : '',
      doubtful.has(node.id) ? 'knowledge-node--doubted' : '',
      red.has(node.id) ? 'knowledge-node--cascade-red' : '',
      yellow.has(node.id) ? 'knowledge-node--cascade-yellow' : '',
      node.id === selectedId ? 'knowledge-node--selected' : '',
    ].filter(Boolean);
    return {
      id: node.id,
      type: 'knowledge',
      position: positions.get(node.id) ?? { x: 0, y: 0 },
      className: classes.join(' '),
      draggable: false,
      connectable: false,
      data: {
        kind: 'knowledge',
        statementId: node.id,
        title: node.title,
        statementKind: node.kind,
        domain: node.domain,
        local: node.local,
        state: node.state,
        affected: node.affected,
        doubtful: doubtful.has(node.id),
        cascade: red.has(node.id) ? 'red' : yellow.has(node.id) ? 'yellow' : null,
        shape: knowledgeShape(node.state, node.affected),
        proof: node.proof,
        evidence: node.evidence,
      },
    };
  });

  const edges: KnowledgeFlowEdge[] = [...payload.edges]
    .sort((a, b) => compareIds(a.id, b.id))
    .map((edge) => {
      const target = byId.get(edge.target);
      let tone: KnowledgeEdgeTone;
      if (edge.relation === 'derived_from') {
        if (target === undefined) tone = 'structural';
        else if (target.state === 'contested' || target.state === 'refuted') tone = 'red';
        else if (target.state === 'justified' && target.affected) tone = 'yellow';
        else if (target.state === 'proposed') tone = 'proposed';
        else if (target.state === 'superseded') tone = 'superseded';
        else tone = 'green';
      } else if (edge.relation === 'contradicts') tone = 'contradicts';
      else if (edge.relation === 'supersedes') tone = 'supersedes';
      else if (edge.relation === 'supports') tone = 'supports';
      else if (edge.relation === 'quotes') tone = 'quotes';
      else tone = 'structural';
      const active =
        edge.relation === 'derived_from' && (tone === 'red' || tone === 'yellow');
      const classes = [
        'knowledge-edge',
        `knowledge-edge--${edge.relation}`,
        `knowledge-edge--${tone}`,
        active ? 'knowledge-edge--active' : '',
      ].filter(Boolean);
      return {
        id: edge.id,
        source: edge.source,
        target: edge.target,
        type: 'default',
        className: classes.join(' '),
        animated: active,
        label: knowledgeRelationLabel(edge.relation),
        data: {
          relation: edge.relation,
          tone,
          active,
          label: knowledgeRelationLabel(edge.relation),
        },
      };
    });
  return { nodes, edges };
}
