import { describe, expect, it } from 'vitest';
import benchBriefRaw from '../fixtures/bench-brief.json';
import benchCandidatesRaw from '../fixtures/bench-candidates.json';
import benchCheckRaw from '../fixtures/bench-check.json';
import benchGraphRaw from '../fixtures/bench-graph.json';
import benchInboxRaw from '../fixtures/bench-inbox.json';
import benchPageRaw from '../fixtures/bench-page.json';
import benchReviewRaw from '../fixtures/bench-review.json';
import benchSearchRaw from '../fixtures/bench-search.json';
import errorExit1Raw from '../fixtures/error-exit1.json';
import errorExit2Raw from '../fixtures/error-exit2.json';
import miniBriefRaw from '../fixtures/mini-brief.json';
import miniCandidatesRaw from '../fixtures/mini-candidates.json';
import miniCheckRaw from '../fixtures/mini-check.json';
import miniGraphRaw from '../fixtures/mini-graph.json';
import miniInboxRaw from '../fixtures/mini-inbox.json';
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
  isInboxPayload,
  isInitPayload,
  isLearnPayload,
  isPagePayload,
  isRepoEntry,
  isReposPayload,
  isReviewPayload,
  isRevisePayload,
  isSchemaName,
  isSearchPayload,
  isStateName,
  payloadSchema,
  SCHEMA_GUARDS,
  type Envelope,
  type ReposPayload,
  type SchemaName,
} from './envelopes';

const FIXTURES: Array<[string, unknown, SchemaName]> = [
  ['mini-review', miniReviewRaw, 'ontopunk.review/1'],
  ['mini-page', miniPageRaw, 'ontopunk.page/1'],
  ['mini-candidates', miniCandidatesRaw, 'ontopunk.candidates/1'],
  ['mini-graph', miniGraphRaw, 'ontopunk.graph/1'],
  ['mini-brief', miniBriefRaw, 'ontopunk.brief/1'],
  ['mini-search', miniSearchRaw, 'ontopunk.search/1'],
  ['mini-check', miniCheckRaw, 'ontopunk.check/2'],
  ['mini-inbox', miniInboxRaw, 'ontopunk.inbox/1'],
  ['bench-review', benchReviewRaw, 'ontopunk.review/1'],
  ['bench-page', benchPageRaw, 'ontopunk.page/1'],
  ['bench-candidates', benchCandidatesRaw, 'ontopunk.candidates/1'],
  ['bench-graph', benchGraphRaw, 'ontopunk.graph/1'],
  ['bench-brief', benchBriefRaw, 'ontopunk.brief/1'],
  ['bench-search', benchSearchRaw, 'ontopunk.search/1'],
  ['bench-check', benchCheckRaw, 'ontopunk.check/2'],
  ['bench-inbox', benchInboxRaw, 'ontopunk.inbox/1'],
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
    expect(isCheckPayload({ ...check, ok: 'yes' })).toBe(false);
    expect(isCheckPayload({ ...check, info: [{ page: 'a/b', rule: 'stale', reasons: 'x' }] })).toBe(false);
    expect(isCheckPayload({ ...check, schema: 'ontopunk.check/1' })).toBe(false);
  });

  it('checks inbox counts, sections and cards', () => {
    expect(isInboxPayload(miniInboxRaw)).toBe(true);
    expect(isInboxPayload(benchInboxRaw)).toBe(true);
    const base = benchInboxRaw as Record<string, unknown>;
    const counts = base.counts as Record<string, unknown>;
    expect(isInboxPayload({ ...base, counts: { ...counts, total: '4' } })).toBe(false);
    expect(isInboxPayload({ ...base, sections: { proposals: [], needs_review: [] } })).toBe(false);
    const sections = base.sections as {
      needs_review: Array<Record<string, unknown>>;
    };
    const pageCard = sections.needs_review[0];
    expect(isInboxPayload({ ...base, sections: { ...(base.sections as object), needs_review: [{ ...pageCard, kind: 'note' }] } })).toBe(false);
    expect(
      isInboxPayload({
        ...base,
        sections: {
          ...(base.sections as object),
          needs_review: [{ ...pageCard, anchors: [{ text: 'x' }] }],
        },
      }),
    ).toBe(false);
    expect(
      isInboxPayload({
        ...base,
        sections: {
          ...(base.sections as object),
          needs_review: [{ ...pageCard, defaults: { ...(pageCard.defaults as object), ready: 'yes' } }],
        },
      }),
    ).toBe(false);
    expect(
      isInboxPayload({
        ...base,
        sections: {
          ...(base.sections as object),
          needs_review: [{ ...pageCard, diff: [{ path: 'src/x.py', kind: 'blame', text: null }] }],
        },
      }),
    ).toBe(false);
  });

  it('checks revise, init and learn payloads', () => {
    const revise = {
      schema: 'ontopunk.revise/1',
      action: 'revised',
      target: 'deploy/runbook',
      page: 'deploy/runbook',
      path: 'memory/deploy/runbook.md',
      status: 'certified',
      state: 'fresh',
      candidate_id: null,
      certified_commit: 'abc1234',
    };
    expect(isRevisePayload(revise)).toBe(true);
    expect(isRevisePayload({ ...revise, action: 'created' })).toBe(false);
    expect(isRevisePayload({ ...revise, status: 'draft' })).toBe(true);
    expect(isRevisePayload({ ...revise, state: 'stale' })).toBe(false);

    const init = {
      schema: 'ontopunk.init/1',
      created: ['memory/', 'memory/README.md', '.onto/'],
      existing: [],
      gitignore: 'created',
      domain: null,
    };
    expect(isInitPayload(init)).toBe(true);
    expect(isInitPayload({ ...init, gitignore: 'removed' })).toBe(false);
    expect(isInitPayload({ ...init, domain: 5 })).toBe(false);

    const learn = {
      schema: 'ontopunk.learn/1',
      history: 200,
      include: [],
      exclude: [],
      path: '.onto/learned/snippets.jsonl',
      counts: { total: 1, doc: 1, comment: 0, commit: 0, suppressed: 0 },
      snippets: [
        {
          id: 'abc',
          kind: 'snippet',
          source_kind: 'doc',
          source_path: 'docs/a.md',
          source_ref: 'docs/a.md:1',
          source_sha256: 'deadbeef',
          source_time: 1,
          text: 'line',
          term: '',
        },
      ],
    };
    expect(isLearnPayload(learn)).toBe(true);
    expect(isLearnPayload({ ...learn, counts: { total: 1 } })).toBe(false);
    expect(isLearnPayload({ ...learn, snippets: [{ id: 'x', kind: 'note' }] })).toBe(false);
  });

  it('checks the repos payload and its three states', () => {
    const reposPayload: ReposPayload = {
      schema: 'ontopunk.repos/1',
      counts: { total: 3, ready: 1, missing: 1, uninitialized: 1 },
      repos: [
        { path: '/srv/alpha', name: 'alpha', state: 'ready' },
        { path: '/srv/beta', name: 'beta', state: 'missing' },
        { path: '/srv/gamma', name: 'gamma', state: 'uninitialized' },
      ],
      warning: null,
    };
    expect(isReposPayload(reposPayload)).toBe(true);
    expect(isEnvelope(reposPayload)).toBe(true);
    expect(isSchemaName('ontopunk.repos/1')).toBe(true);
    expect(guardForSchema('ontopunk.repos/1')).toBe(isReposPayload);
    expect(SCHEMA_GUARDS['ontopunk.repos/1'](reposPayload)).toBe(true);
    expect(isRepoEntry(reposPayload.repos[0])).toBe(true);
    expect(isRepoEntry({ path: '/srv/x', name: 'x' })).toBe(false);
    expect(isReposPayload({ ...reposPayload, warning: 'corrupt repos.json: treated as empty' })).toBe(true);
    expect(isReposPayload({ ...reposPayload, schema: 'ontopunk.repos/2' })).toBe(false);
    expect(isReposPayload({ ...reposPayload, counts: { ...reposPayload.counts, total: '3' } })).toBe(false);
    expect(isReposPayload({ ...reposPayload, counts: { total: 3, ready: 1, missing: 1 } })).toBe(false);
    expect(isReposPayload({ ...reposPayload, warning: 5 })).toBe(false);
    expect(
      isReposPayload({
        ...reposPayload,
        repos: [{ path: '/srv/x', name: 'x', state: 'broken' }],
      }),
    ).toBe(false);
    expect(
      isReposPayload({
        ...reposPayload,
        repos: [{ path: '/srv/x', state: 'ready' }],
      }),
    ).toBe(false);
    const withoutWarning: Record<string, unknown> = { ...reposPayload };
    delete withoutWarning.warning;
    expect(isReposPayload(withoutWarning)).toBe(false);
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
      ['inbox', isInboxPayload],
      ['repos', isReposPayload],
    ];
    const fixtureByName: Record<string, unknown> = {
      review: benchReviewRaw,
      page: benchPageRaw,
      candidates: benchCandidatesRaw,
      graph: benchGraphRaw,
      brief: benchBriefRaw,
      search: benchSearchRaw,
      check: benchCheckRaw,
      inbox: benchInboxRaw,
      repos: {
        schema: 'ontopunk.repos/1',
        counts: { total: 0, ready: 0, missing: 0, uninitialized: 0 },
        repos: [],
        warning: null,
      },
    };
    for (const [name, guard] of pairs) {
      for (const [other, raw] of Object.entries(fixtureByName)) {
        expect(guard(raw), `${name} guard on ${other} fixture`).toBe(name === other);
      }
    }
  });
});
