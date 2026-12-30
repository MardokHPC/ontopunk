import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import {
  isEnvelope,
  isKnowledgeGraphPayload,
  isKnowledgeKeysPayload,
  type KnowledgeGraphPayload,
  type KnowledgeKeysPayload,
} from '../lib/envelopes';
import {
  ImpactPanel,
  KnowledgeMapDoubtPanel,
  KnowledgeMapLegend,
  KnowledgeMapResolvePanel,
  NodeDetails,
} from './KnowledgeMap';

export const payload: KnowledgeGraphPayload = {
  schema: 'ontopunk.knowledge_graph/1',
  nodes: [
    {
      id: 'kp:claim:demo:premise',
      kind: 'claim',
      title: 'Premise claim',
      domain: 'demo',
      local: 'premise',
      state: 'contested',
      affected: false,
      proof: 'proof:sha256:' + '11'.repeat(32),
      evidence: 'sha256:' + '22'.repeat(32),
    },
    {
      id: 'kp:claim:demo:dual',
      kind: 'claim',
      title: 'Dual proof claim',
      domain: 'demo',
      local: 'dual',
      state: 'justified',
      affected: true,
      proof: 'proof:sha256:' + '33'.repeat(32),
      evidence: null,
    },
  ],
  edges: [
    {
      id: 'edge:0000:kp:claim:demo:dual:derived_from:kp:claim:demo:premise',
      source: 'kp:claim:demo:dual',
      target: 'kp:claim:demo:premise',
      relation: 'derived_from',
      note: null,
    },
  ],
  impact: {
    'kp:claim:demo:premise': {
      red: ['kp:claim:demo:premise'],
      yellow: ['kp:claim:demo:dual'],
    },
  },
};

const keys: KnowledgeKeysPayload = {
  schema: 'ontopunk.knowledge_keys/1',
  keys: [
    {
      role: 'human',
      label: 'demo human',
      fingerprint: 'sha256:' + '44'.repeat(32),
      public_key: '55'.repeat(32),
    },
  ],
};

describe('knowledge graph payloads', () => {
  it('guards graph and keys envelopes', () => {
    expect(isKnowledgeGraphPayload(payload)).toBe(true);
    expect(isEnvelope(payload)).toBe(true);
    expect(
      isKnowledgeGraphPayload({
        ...payload,
        nodes: [{ ...payload.nodes[0], state: 'green' }],
      }),
    ).toBe(false);
    expect(
      isKnowledgeGraphPayload({
        ...payload,
        edges: [{ ...payload.edges[0], relation: 'related' }],
      }),
    ).toBe(false);
    expect(isKnowledgeKeysPayload(keys)).toBe(true);
    expect(isEnvelope(keys)).toBe(true);
    expect(
      isKnowledgeKeysPayload({
        ...keys,
        keys: [{ ...keys.keys[0], role: 'machine' }],
      }),
    ).toBe(false);
  });

  it('renders active doubt cascades, statement details and the legend', () => {
    const impact = renderToStaticMarkup(
      <ImpactPanel payload={payload} selectedId={null} onSelect={() => undefined} />,
    );
    expect(impact).toContain('Active cascades');
    expect(impact).toContain('kp:claim:demo:premise');
    expect(impact).toContain('red 1');
    expect(impact).toContain('yellow 1');

    const details = renderToStaticMarkup(
      <NodeDetails
        payload={payload}
        selectedId="kp:claim:demo:dual"
        onSelect={() => undefined}
      />,
    );
    expect(details).toContain('Statement details');
    expect(details).toContain('Dual proof claim');
    expect(details).toContain('proof:sha256:' + '33'.repeat(32));
    expect(details).toContain('derived_from');
    expect(details).toContain('kp:claim:demo:premise');
    expect(details).toContain('#/knowledge');

    const legend = renderToStaticMarkup(<KnowledgeMapLegend />);
    expect(legend).toContain('contested');
    expect(legend).toContain('affected');
    expect(legend).toContain('derived_from');
    expect(legend).toContain('contradicts');
    expect(legend).toContain('supersedes');
  });

  it('renders the map doubt panel with the shared key selector', () => {
    const fingerprint = keys.keys[0].fingerprint;
    const out = renderToStaticMarkup(
      <KnowledgeMapDoubtPanel
        selectedId="kp:claim:demo:premise"
        keys={keys.keys}
        actor={fingerprint}
        keysNote={null}
        onActorChange={() => undefined}
        onDoubt={() =>
          Promise.resolve({
            kind: 'blocked',
            title: 'x',
            message: 'x',
            stderr: '',
            hint: null,
            exitCode: null,
          })
        }
        onDone={() => undefined}
      />,
    );
    expect(out).toContain('Sign a doubt');
    expect(out).toContain('Signing as');
    expect(out).toContain('demo human');
    expect(out).not.toContain(fingerprint);
    expect(out).toContain('kp:claim:demo:premise');
    expect(out).toContain('knowledge-map-reason');
    expect(out).toContain('Sign doubt');

    const empty = renderToStaticMarkup(
      <KnowledgeMapDoubtPanel
        selectedId={null}
        keys={[]}
        actor=""
        keysNote="No gnosis keys found in gnosis-keys/."
        onActorChange={() => undefined}
        onDoubt={() =>
          Promise.resolve({
            kind: 'blocked',
            title: 'x',
            message: 'x',
            stderr: '',
            hint: null,
            exitCode: null,
          })
        }
        onDone={() => undefined}
      />,
    );
    expect(empty).toContain('Click a statement node');
    expect(empty).toContain('No gnosis keys found');
  });

  it('renders the map resolve quick action without sha fields', () => {
    const fingerprint = keys.keys[0].fingerprint;
    const noop = () =>
      Promise.resolve({
        kind: 'blocked' as const,
        title: 'x',
        message: 'x',
        stderr: '',
        hint: null,
        exitCode: null,
      });
    const waiting = renderToStaticMarkup(
      <KnowledgeMapResolvePanel
        lastDoubt={{ event: 'sha256:' + '77'.repeat(32), target: 'kp:claim:demo:premise' }}
        keys={keys.keys}
        actor={fingerprint}
        keysNote={null}
        onActorChange={() => undefined}
        onResolve={noop}
        onDone={() => undefined}
      />,
    );
    expect(waiting).toContain('Resolve a doubt');
    expect(waiting).toContain('Signing as');
    expect(waiting).toContain('demo human');
    expect(waiting).toContain('kp:claim:demo:premise');
    expect(waiting).toContain('Sign resolution');
    expect(waiting).not.toContain(fingerprint);
    expect(waiting).not.toContain('77'.repeat(8));

    const idle = renderToStaticMarkup(
      <KnowledgeMapResolvePanel
        lastDoubt={null}
        keys={keys.keys}
        actor={fingerprint}
        keysNote={null}
        onActorChange={() => undefined}
        onResolve={noop}
        onDone={() => undefined}
      />,
    );
    expect(idle).toContain('No signed doubt waiting');
  });
});
