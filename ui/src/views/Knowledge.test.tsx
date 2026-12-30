import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import {
  KnowledgeView,
  KnowledgeInboxView,
  KnowledgeActionsView,
  buildDoubtParams,
  buildResolveParams,
} from './Knowledge';
import {
  isEnvelope,
  isKnowledgeEventPayload,
  isKnowledgeInboxPayload,
  isKnowledgeKeysPayload,
  isKnowledgeStatePayload,
  type KnowledgeEventPayload,
  type KnowledgeInboxPayload,
  type KnowledgeStatePayload,
} from '../lib/envelopes';

const payload: KnowledgeStatePayload = {
  schema: 'ontopunk.knowledge_state/1',
  states: {
    'kp:claim:demo:cited': 'contested',
    'kp:claim:demo:ok': 'justified',
    'kp:claim:demo:stale': 'superseded',
  },
  affected: ['kp:claim:demo:ok'],
  proofs: {
    'kp:claim:demo:cited': 'proof:sha256:' + '11'.repeat(32),
    'kp:claim:demo:ok': 'proof:sha256:' + '22'.repeat(32),
  },
  impact: {
    'kp:claim:demo:cited': {
      red: ['kp:claim:demo:cited'],
      yellow: ['kp:claim:demo:ok'],
    },
  },
};

describe('KnowledgeView', () => {
  it('guards the knowledge_state envelope', () => {
    expect(isKnowledgeStatePayload(payload)).toBe(true);
    expect(isEnvelope(payload)).toBe(true);
    expect(
      isKnowledgeStatePayload({
        ...payload,
        states: { 'kp:claim:demo:bad': 'green' },
      }),
    ).toBe(false);
    expect(
      isKnowledgeStatePayload({
        ...payload,
        impact: { target: { red: [], yellow: 'not-a-list' } },
      }),
    ).toBe(false);
  });

  it('renders computed states, affected yellow, proof handles and split impact', () => {
    const out = renderToStaticMarkup(<KnowledgeView payload={payload} />);
    expect(out).toContain('Knowledge');
    expect(out).toContain('kp:claim:demo:cited');
    expect(out).toContain('contested');
    expect(out).toContain('superseded');
    expect(out).toContain('affected');
    expect(out).toContain('proof:sha256:' + '22'.repeat(32));
    expect(out).toContain('red: kp:claim:demo:cited');
    expect(out).toContain('yellow: kp:claim:demo:ok');
  });

  it('guards and renders the separate knowledge inbox', () => {
    const inbox: KnowledgeInboxPayload = {
      schema: 'ontopunk.knowledge_inbox/1',
      counts: { contested: 1, refuted: 0, affected: 1, proposed: 0, total: 2 },
      sections: {
        contested: ['kp:claim:demo:cited'],
        refuted: [],
        affected: ['kp:claim:demo:ok'],
        proposed: [],
      },
    };
    expect(isKnowledgeInboxPayload(inbox)).toBe(true);
    expect(isEnvelope(inbox)).toBe(true);
    expect(
      isKnowledgeInboxPayload({ ...inbox, sections: { ...inbox.sections, contested: 'bad' } }),
    ).toBe(false);
    const out = renderToStaticMarkup(<KnowledgeInboxView payload={inbox} />);
    expect(out).toContain('Knowledge inbox');
    expect(out).toContain('contested 1');
    expect(out).toContain('kp:claim:demo:cited');
    expect(out).toContain('kp:claim:demo:ok');
  });

  it('validates human doubt/resolve params and renders the action forms', () => {
    const actor = 'sha256:' + '11'.repeat(32);
    const proof = 'sha256:' + '22'.repeat(32);
    const doubt = buildDoubtParams({
      target: 'kp:claim:demo:cited',
      actor,
      reason: 'Check it',
      proof,
    });
    expect(doubt.errors).toEqual([]);
    expect(doubt.params).toEqual({
      target: 'kp:claim:demo:cited',
      actor,
      reason: 'Check it',
      proof,
    });
    expect(
      buildDoubtParams({ target: 'bad', actor: 'bad', reason: '-x', proof: 'x' }).errors,
    ).toHaveLength(4);
    const resolve = buildResolveParams({
      doubtId: proof,
      actor,
      outcome: 'cleared',
      basis: 'decision',
      evidence: '',
      note: 'done',
    });
    expect(resolve.errors).toEqual([]);
    expect(resolve.params).toEqual({
      doubt_id: proof,
      actor,
      outcome: 'cleared',
      basis: 'decision',
      note: 'done',
    });
    expect(
      buildResolveParams({
        doubtId: 'x',
        actor: 'y',
        outcome: 'bad',
        basis: 'bad',
        evidence: 'z',
        note: '',
      }).errors,
    ).toHaveLength(5);
    const event: KnowledgeEventPayload = {
      schema: 'ontopunk.knowledge_event/1',
      type: 'doubt',
      event: 'sha256:' + '00'.repeat(32),
      created: true,
      target: 'kp:claim:demo:cited',
    };
    expect(isKnowledgeEventPayload(event)).toBe(true);
    expect(isEnvelope(event)).toBe(true);
    expect(isKnowledgeEventPayload({ ...event, type: 'other' })).toBe(false);
    const out = renderToStaticMarkup(
      <KnowledgeActionsView
        onDoubt={() => Promise.resolve({ kind: 'blocked', title: 'x', message: 'x', stderr: '', hint: null, exitCode: null })}
        onResolve={() => Promise.resolve({ kind: 'blocked', title: 'x', message: 'x', stderr: '', hint: null, exitCode: null })}
      />,
    );
    expect(out).toContain('Doubt and resolve');
    expect(out).toContain('Sign doubt');
    expect(out).toContain('Sign resolution');
    expect(out).toContain('knowledge-doubt-target');
    expect(out).toContain('No human signing key found');
  });

  it('guards and renders the gnosis key selection without showing fingerprints', () => {
    const fingerprint = 'sha256:' + '44'.repeat(32);
    const keys = [
      {
        role: 'human' as const,
        label: 'demo human',
        fingerprint,
        public_key: '55'.repeat(32),
      },
      {
        role: 'sealer' as const,
        label: 'demo sealer',
        fingerprint: 'sha256:' + '66'.repeat(32),
        public_key: '77'.repeat(32),
      },
    ];
    const payloadKeys = { schema: 'ontopunk.knowledge_keys/1' as const, keys };
    expect(isKnowledgeKeysPayload(payloadKeys)).toBe(true);
    expect(isEnvelope(payloadKeys)).toBe(true);
    expect(isKnowledgeKeysPayload({ ...payloadKeys, keys: [{ role: 'bad' }] })).toBe(false);
    const noop = () =>
      Promise.resolve({
        kind: 'blocked' as const,
        title: 'x',
        message: 'x',
        stderr: '',
        hint: null,
        exitCode: null,
      });
    const single = renderToStaticMarkup(
      <KnowledgeActionsView
        keys={keys}
        actor={fingerprint}
        onActorChange={() => undefined}
        onDoubt={noop}
        onResolve={noop}
      />,
    );
    expect(single).toContain('Signing as');
    expect(single).toContain('demo human');
    expect(single).not.toContain('demo sealer');
    expect(single).not.toContain(fingerprint);
    expect(single).not.toContain('knowledge-actor');

    const multiple = renderToStaticMarkup(
      <KnowledgeActionsView
        keys={[
          ...keys,
          {
            role: 'human' as const,
            label: 'second human',
            fingerprint: 'sha256:' + '88'.repeat(32),
            public_key: '99'.repeat(32),
          },
        ]}
        actor={fingerprint}
        onActorChange={() => undefined}
        onDoubt={noop}
        onResolve={noop}
      />,
    );
    expect(multiple).toContain('Signing key');
    expect(multiple).toContain('demo human');
    expect(multiple).toContain('second human');
    expect(multiple).not.toContain(fingerprint);
    expect(multiple).not.toContain('knowledge-doubt-actor');
  });
});
