import { describe, expect, it } from 'vitest';
import benchBriefRaw from '../fixtures/bench-brief.json';
import miniReviewRaw from '../fixtures/mini-review.json';
import { isBriefPayload, isReviewPayload, type Components, type Counts } from './envelopes';
import {
  ALL_STATES,
  basename,
  candidateKindLabel,
  countForState,
  describeReason,
  formatComponents,
  formatCountsSummary,
  formatLintFinding,
  formatMemoryState,
  formatPendingCandidates,
  formatTier,
  parsePositiveInt,
  pluralize,
  splitAnchors,
  splitList,
  STATE_META,
  stateCountKey,
  stateLabel,
  stateMeta,
  stateShape,
  suggestSlug,
  truncate,
} from './format';

const miniCounts: Counts = (miniReviewRaw as { counts: Counts }).counts;

describe('state metadata', () => {
  it('has text and a distinct SVG shape for every state', () => {
    expect(stateLabel('fresh')).toBe('Fresh');
    expect(stateLabel('needs-review')).toBe('Needs review');
    expect(stateLabel('stale')).toBe('Stale');
    expect(stateLabel('draft')).toBe('Draft');
    expect(stateShape('fresh')).toBe('circle');
    expect(stateShape('needs-review')).toBe('diamond');
    expect(stateShape('stale')).toBe('triangle');
    expect(stateShape('draft')).toBe('square');
    expect(stateLabel('changed')).toBe('Changed');
    expect(stateLabel('missing')).toBe('Missing');
    expect(stateShape('changed')).toBe('diamond');
    expect(stateShape('missing')).toBe('cross');
    const pageShapes = ALL_STATES.map((state) => stateShape(state));
    expect(new Set(pageShapes).size).toBe(4);
  });

  it('maps anchor states to their tone', () => {
    expect(stateMeta('changed').tone).toBe('needs-review');
    expect(stateMeta('missing').tone).toBe('stale');
    expect(stateMeta('fresh').tone).toBe('fresh');
    expect(stateMeta('draft').tone).toBe('draft');
    expect(STATE_META['needs-review'].shape).toBe('diamond');
    expect(STATE_META.stale.shape).toBe('triangle');
    expect(STATE_META.stale.description.length).toBeGreaterThan(0);
  });
});

describe('counts and summaries', () => {
  it('maps states to count keys', () => {
    expect(stateCountKey('fresh')).toBe('fresh');
    expect(stateCountKey('needs-review')).toBe('needs_review');
    expect(stateCountKey('stale')).toBe('stale');
    expect(stateCountKey('draft')).toBe('draft');
    expect(countForState(miniCounts, 'fresh')).toBe(1);
    expect(countForState(miniCounts, 'draft')).toBe(1);
    expect(countForState(miniCounts, 'stale')).toBe(0);
  });

  it('formats counts with pluralisation', () => {
    expect(pluralize(1, 'page')).toBe('1 page');
    expect(pluralize(2, 'page')).toBe('2 pages');
    expect(pluralize(2, 'match', 'matches')).toBe('2 matches');
    expect(formatCountsSummary(miniCounts)).toBe('2 pages (1 fresh, 0 needs review, 0 stale, 1 draft)');
    expect(formatMemoryState(miniCounts, { notes: 1, snippets: 2, total: 3 })).toBe(
      '2 pages · 1 fresh · 0 needs review · 0 stale · 1 draft · 3 pending candidates',
    );
    expect(formatMemoryState(null, null)).toBe('Memory state unavailable');
    expect(formatPendingCandidates({ notes: 1, snippets: 0, total: 1 })).toBe(
      '1 pending candidate (1 note, 0 snippets)',
    );
  });
});

describe('reasons and identifiers', () => {
  it('describes every known reason shape', () => {
    expect(describeReason('anchor-changed src/deploy.py#restart_service')).toBe(
      'Anchor changed: src/deploy.py#restart_service',
    );
    expect(describeReason('anchor-missing src/legacy_import.py')).toBe(
      'Anchor file missing: src/legacy_import.py',
    );
    expect(describeReason('symbol-missing src/deploy.py#retired_host')).toBe(
      'Anchor symbol missing: src/deploy.py#retired_host',
    );
    expect(describeReason('body-changed')).toBe('Certified body changed');
    expect(describeReason('unresolved-anchor src/x.py')).toBe('Unresolved draft anchor: src/x.py');
    expect(describeReason('unresolved-anchor')).toBe('Unresolved draft anchor');
    expect(describeReason('custom-reason')).toBe('custom-reason');
  });

  it('extracts basenames on both path styles', () => {
    expect(basename('/mnt/work/repo')).toBe('repo');
    expect(basename('work\\repo\\')).toBe('repo');
    expect(basename('/home/dev/repo')).toBe('repo');
    expect(basename('repo')).toBe('repo');
  });

  it('formats lint findings, tiers and kinds', () => {
    expect(formatLintFinding({ path: 'memory/a/b.md', line: 4, message: 'bad header' })).toBe(
      'memory/a/b.md:4: bad header',
    );
    expect(formatTier(2)).toBe('Certified');
    expect(formatTier(1)).toBe('Draft');
    expect(formatTier(0)).toBe('Candidate');
    expect(formatTier(9)).toBe('Tier 9');
    expect(candidateKindLabel('note')).toBe('Note');
    expect(candidateKindLabel('snippet')).toBe('Snippet');
    expect(candidateKindLabel('page')).toBe('Page');
    expect(candidateKindLabel('candidate')).toBe('Candidate');
  });
});

describe('scores, text helpers and parsing', () => {
  it('formats relevance components', () => {
    const components: Components = {
      phrase: 0,
      title: 10,
      body: 4,
      anchors: 0,
      tokens: 0,
      note_reference: 0,
    };
    expect(formatComponents(components)).toBe('title +10, body +4');
    expect(
      formatComponents({ phrase: 0, title: 0, body: 0, anchors: 0, tokens: 0, note_reference: 0 }),
    ).toBe('no scoring component');
  });

  it('truncates, slugifies, splits and parses ints', () => {
    expect(truncate('short', 10)).toBe('short');
    expect(truncate('0123456789', 5)).toBe('0123…');
    expect(suggestSlug('Refund posting rules!')).toBe('refund-posting-rules');
    expect(suggestSlug('Retry budget is per tenant and')).toBe('retry-budget-is-per-tenant-and');
    expect(suggestSlug('!!!')).toBe('page');
    expect(suggestSlug('A'.repeat(80)).length).toBeLessThanOrEqual(40);
    expect(splitAnchors('src/a.py#x, docs/b.md\nsrc/c.py')).toEqual([
      'src/a.py#x',
      'docs/b.md',
      'src/c.py',
    ]);
    expect(splitAnchors('  ')).toEqual([]);
    expect(splitList('one, two\nthree')).toEqual(['one', 'two', 'three']);
    expect(parsePositiveInt('6000')).toBe(6000);
    expect(parsePositiveInt('0')).toBeNull();
    expect(parsePositiveInt('-1')).toBeNull();
    expect(parsePositiveInt('1.5')).toBeNull();
    expect(parsePositiveInt('abc')).toBeNull();
    expect(parsePositiveInt('')).toBeNull();
  });

  it('formats brief counts from the bench fixture', () => {
    expect(isBriefPayload(benchBriefRaw)).toBe(true);
    if (isBriefPayload(benchBriefRaw)) {
      expect(benchBriefRaw.counts.pages).toBe(6);
      expect(benchBriefRaw.items.length).toBe(2);
    }
    expect(isReviewPayload(miniReviewRaw)).toBe(true);
  });
});
