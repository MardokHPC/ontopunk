import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { KnowledgeView, KnowledgeInboxView } from './Knowledge';
import { isKnowledgeInboxPayload, isKnowledgeStatePayload, type KnowledgeInboxPayload, type KnowledgeStatePayload, isEnvelope } from '../lib/envelopes';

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
});
