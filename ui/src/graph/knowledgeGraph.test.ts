import { describe, expect, it } from 'vitest';
import type { KnowledgeGraphPayload, KnowledgeGraphNode } from '../lib/envelopes';
import {
  buildKnowledgeGraph,
  knowledgeRelationLabel,
  knowledgeShape,
  knowledgeStateLabel,
  layoutKnowledgeNodes,
  type KnowledgeFlowNode,
} from './knowledgeGraph';

function node(
  id: string,
  state: KnowledgeGraphNode['state'],
  affected = false,
  title = id,
): KnowledgeGraphNode {
  const parts = id.split(':');
  return {
    id,
    kind: parts[1] as KnowledgeGraphNode['kind'],
    title,
    domain: parts[2],
    local: parts[3],
    state,
    affected,
    proof: state === 'proposed' ? null : 'proof:sha256:' + '00'.repeat(32),
    evidence: parts[3] === 'anchored' ? 'sha256:' + '11'.repeat(32) : null,
  };
}

const payload: KnowledgeGraphPayload = {
  schema: 'ontopunk.knowledge_graph/1',
  nodes: [
    node('kp:claim:demo:premise', 'contested'),
    node('kp:claim:demo:anchored', 'justified'),
    node('kp:claim:demo:only-chain', 'contested'),
    node('kp:claim:demo:dual', 'justified', true),
    node('kp:claim:demo:downstream', 'justified', true),
    node('kp:claim:demo:idea', 'proposed'),
    node('kp:claim:demo:rejected', 'refuted'),
    node('kp:decision:demo:old-policy', 'superseded'),
    node('kp:decision:demo:new-policy', 'justified'),
  ],
  edges: [
    { id: 'e1', source: 'kp:claim:demo:only-chain', target: 'kp:claim:demo:premise', relation: 'derived_from', note: null },
    { id: 'e2', source: 'kp:claim:demo:dual', target: 'kp:claim:demo:premise', relation: 'derived_from', note: null },
    { id: 'e3', source: 'kp:claim:demo:dual', target: 'kp:claim:demo:anchored', relation: 'derived_from', note: null },
    { id: 'e4', source: 'kp:claim:demo:downstream', target: 'kp:claim:demo:dual', relation: 'derived_from', note: null },
    { id: 'e5', source: 'kp:decision:demo:new-policy', target: 'kp:decision:demo:old-policy', relation: 'supersedes', note: null },
    { id: 'e6', source: 'kp:claim:demo:rejected', target: 'kp:claim:demo:premise', relation: 'contradicts', note: 'demo conflict' },
  ],
  impact: {
    'kp:claim:demo:premise': {
      red: ['kp:claim:demo:only-chain', 'kp:claim:demo:premise'],
      yellow: ['kp:claim:demo:dual', 'kp:claim:demo:downstream'],
    },
  },
};

function byId(nodes: KnowledgeFlowNode[], id: string): KnowledgeFlowNode {
  const found = nodes.find((item) => item.id === id);
  if (!found) throw new Error(`missing node ${id}`);
  return found;
}

describe('knowledge graph layout', () => {
  it('puts premises left and derived statements in dependency columns', () => {
    const { positions } = layoutKnowledgeNodes(payload.nodes, payload.edges);
    const x = (id: string) => positions.get(id)?.x ?? -1;
    expect(x('kp:claim:demo:premise')).toBe(x('kp:claim:demo:anchored'));
    expect(x('kp:claim:demo:dual')).toBeGreaterThan(x('kp:claim:demo:premise'));
    expect(x('kp:claim:demo:only-chain')).toBe(x('kp:claim:demo:dual'));
    expect(x('kp:claim:demo:downstream')).toBeGreaterThan(x('kp:claim:demo:dual'));
    expect(x('kp:decision:demo:new-policy')).toBe(x('kp:decision:demo:old-policy'));
  });
});

describe('buildKnowledgeGraph', () => {
  const model = buildKnowledgeGraph(payload);
  const again = buildKnowledgeGraph({
    ...payload,
    nodes: [...payload.nodes].reverse(),
    edges: [...payload.edges].reverse(),
  });

  it('is deterministic and orders nodes and edges by id', () => {
    expect(JSON.stringify(again)).toBe(JSON.stringify(model));
    expect(model.nodes.map((item) => item.id)).toEqual(
      [...payload.nodes.map((item) => item.id)].sort(),
    );
    expect(model.edges.map((item) => item.id)).toEqual(['e1', 'e2', 'e3', 'e4', 'e5', 'e6']);
  });

  it('marks states, affected and doubt targets with classes and shapes', () => {
    const affected = byId(model.nodes, 'kp:claim:demo:dual');
    expect(affected.className).toContain('knowledge-node--justified');
    expect(affected.className).toContain('knowledge-node--affected');
    expect(affected.className).toContain('knowledge-node--cascade-yellow');
    expect(affected.data.affected).toBe(true);
    expect(affected.data.doubtful).toBe(false);
    expect(affected.data.shape).toBe('diamond');
    expect(affected.data.proof).toBe('proof:sha256:' + '00'.repeat(32));

    const contested = byId(model.nodes, 'kp:claim:demo:premise');
    expect(contested.className).toContain('knowledge-node--contested');
    expect(contested.className).toContain('knowledge-node--doubted');
    expect(contested.className).toContain('knowledge-node--cascade-red');
    expect(contested.data.shape).toBe('triangle');

    const proposed = byId(model.nodes, 'kp:claim:demo:idea');
    expect(proposed.className).toContain('knowledge-node--proposed');
    expect(proposed.data.proof).toBeNull();
    expect(proposed.data.shape).toBe('square');

    const superseded = byId(model.nodes, 'kp:decision:demo:old-policy');
    expect(superseded.className).toContain('knowledge-node--superseded');
    expect(superseded.data.shape).toBe('hollow-diamond');
  });

  it('tones derived edges from the premise cascade and distinguishes relations', () => {
    const edges = Object.fromEntries(model.edges.map((edge) => [edge.id, edge]));
    expect(edges.e1.className).toContain('knowledge-edge--red');
    expect(edges.e1.className).toContain('knowledge-edge--active');
    expect(edges.e1.animated).toBe(true);
    expect(edges.e1.label).toBe('derived from');
    expect(edges.e2.className).toContain('knowledge-edge--red');
    expect(edges.e3.className).toContain('knowledge-edge--green');
    expect(edges.e3.animated).toBe(false);
    expect(edges.e4.className).toContain('knowledge-edge--yellow');
    expect(edges.e4.animated).toBe(true);
    expect(edges.e5.className).toContain('knowledge-edge--supersedes');
    expect(edges.e6.className).toContain('knowledge-edge--contradicts');
  });

  it('formats relation and state labels', () => {
    expect(knowledgeRelationLabel('derived_from')).toBe('derived from');
    expect(knowledgeStateLabel('justified', true)).toBe('justified · affected');
    expect(knowledgeShape('justified', false)).toBe('circle');
    expect(knowledgeShape('refuted', false)).toBe('cross');
  });
});
