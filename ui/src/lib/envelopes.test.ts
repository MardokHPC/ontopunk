import { describe, expect, it } from 'vitest';
import benchBriefRaw from '../fixtures/bench-brief.json';
import benchCandidatesRaw from '../fixtures/bench-candidates.json';
import benchCheckRaw from '../fixtures/bench-check.json';
import benchGraphRaw from '../fixtures/bench-graph.json';
import benchPageRaw from '../fixtures/bench-page.json';
import benchReviewRaw from '../fixtures/bench-review.json';
import benchSearchRaw from '../fixtures/bench-search.json';
import errorExit1Raw from '../fixtures/error-exit1.json';
import errorExit2Raw from '../fixtures/error-exit2.json';
import miniBriefRaw from '../fixtures/mini-brief.json';
import miniCandidatesRaw from '../fixtures/mini-candidates.json';
import miniCheckRaw from '../fixtures/mini-check.json';
import miniGraphRaw from '../fixtures/mini-graph.json';
import miniPageRaw from '../fixtures/mini-page.json';
import miniReviewRaw from '../fixtures/mini-review.json';
import miniSearchRaw from '../fixtures/mini-search.json';
import {
  guardForSchema,
  isAnchorState,
  isBriefPayload,
  isCandidatesPayload,
  isCheckPayload,
  isDomainPayload,
  isDomainsPayload,
  isEnvelope,
  isErrorPayload,
  isGraphPayload,
  isPagePayload,
  isReviewPayload,
  isSchemaName,
  isSearchPayload,
  isStateName,
  payloadSchema,
  SCHEMA_GUARDS,
  type Envelope,
  type SchemaName,
} from './envelopes';

const FIXTURES: Array<[string, unknown, SchemaName]> = [
  ['mini-review', miniReviewRaw, 'ontopunk.review/1'],
  ['mini-page', miniPageRaw, 'ontopunk.page/1'],
  ['mini-candidates', miniCandidatesRaw, 'ontopunk.candidates/1'],
  ['mini-graph', miniGraphRaw, 'ontopunk.graph/1'],
  ['mini-brief', miniBriefRaw, 'ontopunk.brief/1'],
  ['mini-search', miniSearchRaw, 'ontopunk.search/1'],
  ['mini-check', miniCheckRaw, 'ontopunk.check/1'],
  ['bench-review', benchReviewRaw, 'ontopunk.review/1'],
  ['bench-page', benchPageRaw, 'ontopunk.page/1'],
  ['bench-candidates', benchCandidatesRaw, 'ontopunk.candidates/1'],
  ['bench-graph', benchGraphRaw, 'ontopunk.graph/1'],
  ['bench-brief', benchBriefRaw, 'ontopunk.brief/1'],
  ['bench-search', benchSearchRaw, 'ontopunk.search/1'],
  ['bench-check', benchCheckRaw, 'ontopunk.check/1'],
  ['error-exit1', errorExit1Raw, 'ontopunk.error/1'],
  ['error-exit2', errorExit2Raw, 'ontopunk.error/1'],
];

describe('envelope guards on committed fixtures', () => {
  for (const [name, raw, schema] of FIXTURES) {
    it(`accepts ${name} as ${schema}`, () => {
      const guard = guardForSchema(schema);
      expect(guard).not.toBeNull();
      expect(guard!(raw)).toBe(true);
      expect(SCHEMA_GUARDS[schema](raw)).toBe(true);
      expect(isSchemaName(schema)).toBe(true);
      expect(payloadSchema(raw)).toBe(schema);
      expect(isEnvelope(raw)).toBe(true);
    });
  }

  it('keeps the exact schema of each fixture', () => {
    for (const [name, raw, schema] of FIXTURES) {
      expect(payloadSchema(raw), name).toBe(schema);
    }
  });

  it('accepts additive unknown fields within major 1', () => {
    const extended = { ...(benchReviewRaw as Record<string, unknown>), extra_field: [1, 2] };
    expect(isReviewPayload(extended)).toBe(true);
    const extendedPage = { ...(benchPageRaw as Record<string, unknown>), future: null };
    expect(isPagePayload(extendedPage)).toBe(true);
  });
});

describe('envelope guards reject malformed payloads', () => {
  it('rejects wrong roots and unknown schemas', () => {
    expect(isEnvelope(null)).toBe(false);
    expect(isEnvelope([])).toBe(false);
    expect(isEnvelope('text')).toBe(false);
    expect(isEnvelope({})).toBe(false);
    expect(isEnvelope({ schema: 'ontopunk.unknown/1' })).toBe(false);
    expect(guardForSchema('ontopunk.unknown/1')).toBeNull();
    expect(isSchemaName('ontopunk.review/2')).toBe(false);
    expect(isErrorPayload(errorExit1Raw)).toBe(true);
    expect(isErrorPayload({ ...(errorExit1Raw as Record<string, unknown>), category: 'other' })).toBe(false);
    expect(isErrorPayload({ ...(errorExit1Raw as Record<string, unknown>), exit_code: '1' })).toBe(false);
  });

  it('checks review fields and counts types', () => {
    const base = benchReviewRaw as Record<string, unknown>;
    const counts = base.counts as Record<string, unknown>;
    expect(isReviewPayload({ ...base, counts: { ...counts, pages: '6' } })).toBe(false);
    expect(isReviewPayload({ ...base, counts: { ...counts, stale: undefined } })).toBe(false);
    expect(isReviewPayload({ ...base, by_state: { fresh: [], needs_review: [], stale: [] } })).toBe(false);
    const firstFresh = (base.by_state as { fresh: Array<Record<string, unknown>> }).fresh[0];
    expect(isReviewPayload({ ...base, by_state: { ...(base.by_state as object), fresh: [{ ...firstFresh, state: 'broken' }] } })).toBe(false);
    expect(isReviewPayload({ ...base, pending_candidates: { notes: 0, snippets: 0 } })).toBe(false);
    expect(isReviewPayload({ ...base, lint: [{ path: 'memory/a.md', line: '2', message: 'x' }] })).toBe(false);
  });

  it('checks page fields, anchors and sections', () => {
    const base = benchPageRaw as Record<string, unknown>;
    const anchors = base.anchors as Array<Record<string, unknown>>;
    expect(isStateName('needs-review')).toBe(true);
    expect(isStateName('changed')).toBe(false);
    expect(isAnchorState('changed')).toBe(true);
    expect(isAnchorState('needs-review')).toBe(false);
    expect(isPagePayload({ ...base, anchors: [{ ...anchors[0], state: 'needs-review' }] })).toBe(false);
    expect(isPagePayload({ ...base, anchors: [{ ...anchors[0], anchor_view: { kind: 'blame', text: null } }] })).toBe(false);
    expect(isPagePayload({ ...base, header: { ...(base.header as object), title: 5 } })).toBe(false);
    expect(isPagePayload({ ...base, sections: [{ name: 'Facts', heading: null, line: 1, lines: [{ line: '2', text: 'x' }] }] })).toBe(false);
    expect(isPagePayload({ ...base, state: 'needs-review', reasons: ['x'] })).toBe(true);
  });

  it('checks graph nodes and edges by type', () => {
    const base = benchGraphRaw as Record<string, unknown>;
    const nodes = base.nodes as Array<Record<string, unknown>>;
    expect(isGraphPayload({ ...base, nodes: [...nodes, { id: 'x', type: 'unknown' }] })).toBe(false);
    expect(isGraphPayload({ ...base, nodes: nodes.map((node) => (node.type === 'page' ? { ...node, state: 'nope' } : node)) })).toBe(false);
    expect(isGraphPayload({ ...base, nodes: nodes.map((node) => (node.type === 'anchor' ? { ...node, missing: 'no' } : node)) })).toBe(false);
    expect(isGraphPayload({ ...base, edges: [null] })).toBe(false);
    expect(isGraphPayload({ ...base, edges: [{ id: 'e', source: 'a', target: 'b', kind: 'page-page' }] })).toBe(false);
  });

  it('checks brief, search, candidates, domains and check payloads', () => {
    const brief = benchBriefRaw as Record<string, unknown>;
    expect(isBriefPayload({ ...brief, omitted: [{ id: 'x' }] })).toBe(false);
    expect(isBriefPayload({ ...brief, items: [{ ...(brief.items as Array<Record<string, unknown>>)[0], components: { phrase: 0 } }] })).toBe(false);
    expect(isBriefPayload({ ...brief, lint_errors: '0' })).toBe(false);

    const search = benchSearchRaw as Record<string, unknown>;
    expect(isSearchPayload({ ...search, counts: { pages: 1, candidates: 0 } })).toBe(false);
    expect(isSearchPayload({ ...search, results: [{ id: 'x' }] })).toBe(false);

    const candidates = miniCandidatesRaw as Record<string, unknown>;
    expect(isCandidatesPayload({ ...candidates, counts: { pending: 0, promoted: 0, dismissed: 0 } })).toBe(false);
    expect(isCandidatesPayload({ ...candidates, candidates: [{ id: 'x', kind: 'note' }] })).toBe(false);

    const review = benchReviewRaw as Record<string, unknown>;
    const domains = { schema: 'ontopunk.domains/1', counts: review.counts, domains: review.domains, lint: review.lint };
    expect(isDomainsPayload(domains)).toBe(true);
    expect(isDomainsPayload({ ...domains, lint: 'none' })).toBe(false);
    expect(isDomainPayload({ schema: 'ontopunk.domain/1', domain: (review.domains as unknown[])[0], pages: [], lint: [] })).toBe(true);
    expect(isDomainPayload({ schema: 'ontopunk.domain/1', pages: [], lint: [] })).toBe(false);

    expect(isCheckPayload(benchCheckRaw)).toBe(true);
    const check = benchCheckRaw as Record<string, unknown>;
    expect(isCheckPayload({ ...check, violations: [{ page: 'a/b', rule: 'stale', reasons: 'x' }] })).toBe(false);
  });

  it('does not confuse payloads with another schema guard', () => {
    const pairs: Array<[string, (value: unknown) => value is Envelope]> = [
      ['review', isReviewPayload],
      ['page', isPagePayload],
      ['candidates', isCandidatesPayload],
      ['graph', isGraphPayload],
      ['brief', isBriefPayload],
      ['search', isSearchPayload],
      ['check', isCheckPayload],
    ];
    const fixtureByName: Record<string, unknown> = {
      review: benchReviewRaw,
      page: benchPageRaw,
      candidates: benchCandidatesRaw,
      graph: benchGraphRaw,
      brief: benchBriefRaw,
      search: benchSearchRaw,
      check: benchCheckRaw,
    };
    for (const [name, guard] of pairs) {
      for (const [other, raw] of Object.entries(fixtureByName)) {
        expect(guard(raw), `${name} guard on ${other} fixture`).toBe(name === other);
      }
    }
  });
});
