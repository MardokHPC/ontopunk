import { describe, expect, it } from 'vitest';
import benchReviewRaw from '../fixtures/bench-review.json';
import miniReviewRaw from '../fixtures/mini-review.json';
import { isReviewPayload, type ReviewPayload } from './envelopes';
import {
  countByState,
  DEFAULT_PAGE_FILTER,
  domainNames,
  filterPages,
  flattenPageSummaries,
  pagesNeedingAttention,
} from './filters';

function review(raw: unknown): ReviewPayload {
  if (!isReviewPayload(raw)) throw new Error('review fixture failed guard');
  return raw;
}

const bench = review(benchReviewRaw);
const mini = review(miniReviewRaw);
const benchPages = flattenPageSummaries(bench.by_state);

describe('flattenPageSummaries', () => {
  it('flattens every state and sorts by id', () => {
    expect(benchPages.map((page) => page.id)).toEqual([
      'billing/draft-notes',
      'billing/refunds',
      'deploy/old-host',
      'deploy/runbook',
      'ingest/batches',
      'ingest/legacy',
    ]);
    expect(flattenPageSummaries(mini.by_state).map((page) => page.id)).toEqual([
      'billing/notes',
      'billing/refunds',
    ]);
  });

  it('keeps the total equal to counts.pages', () => {
    expect(benchPages).toHaveLength(bench.counts.pages);
    expect(flattenPageSummaries(mini.by_state)).toHaveLength(mini.counts.pages);
  });
});

describe('filterPages', () => {
  it('returns everything with the default filter', () => {
    expect(filterPages(benchPages, DEFAULT_PAGE_FILTER)).toHaveLength(6);
  });

  it('filters by domain', () => {
    expect(filterPages(benchPages, { domain: 'deploy', state: 'all' }).map((p) => p.id)).toEqual([
      'deploy/old-host',
      'deploy/runbook',
    ]);
    expect(filterPages(benchPages, { domain: 'billing', state: 'all' }).map((p) => p.id)).toEqual([
      'billing/draft-notes',
      'billing/refunds',
    ]);
    expect(filterPages(benchPages, { domain: 'missing', state: 'all' })).toEqual([]);
  });

  it('filters by state', () => {
    expect(filterPages(benchPages, { domain: 'all', state: 'stale' }).map((p) => p.id)).toEqual([
      'deploy/old-host',
      'ingest/legacy',
    ]);
    expect(filterPages(benchPages, { domain: 'all', state: 'fresh' }).map((p) => p.id)).toEqual([
      'billing/refunds',
      'ingest/batches',
    ]);
    expect(filterPages(benchPages, { domain: 'all', state: 'draft' }).map((p) => p.id)).toEqual([
      'billing/draft-notes',
    ]);
  });

  it('combines domain and state', () => {
    expect(filterPages(benchPages, { domain: 'deploy', state: 'stale' }).map((p) => p.id)).toEqual([
      'deploy/old-host',
    ]);
    expect(
      filterPages(benchPages, { domain: 'deploy', state: 'needs-review' }).map((p) => p.id),
    ).toEqual(['deploy/runbook']);
    expect(filterPages(benchPages, { domain: 'billing', state: 'stale' })).toEqual([]);
    expect(filterPages(benchPages, { domain: 'ingest', state: 'fresh' }).map((p) => p.id)).toEqual([
      'ingest/batches',
    ]);
  });

  it('filters the mini fixture', () => {
    const pages = flattenPageSummaries(mini.by_state);
    expect(filterPages(pages, { domain: 'billing', state: 'fresh' }).map((p) => p.id)).toEqual([
      'billing/refunds',
    ]);
    expect(filterPages(pages, { domain: 'billing', state: 'stale' })).toEqual([]);
  });
});

describe('derived helpers', () => {
  it('lists domain names sorted', () => {
    expect(domainNames(bench.domains)).toEqual(['billing', 'deploy', 'ingest']);
    expect(domainNames(mini.domains)).toEqual(['billing']);
  });

  it('counts pages by state consistently with the payload counts', () => {
    const counts = countByState(benchPages);
    expect(counts).toEqual({
      fresh: bench.counts.fresh,
      'needs-review': bench.counts.needs_review,
      stale: bench.counts.stale,
      draft: bench.counts.draft,
    });
  });

  it('lists stale pages before needs-review pages', () => {
    expect(pagesNeedingAttention(bench.by_state).map((page) => page.id)).toEqual([
      'deploy/old-host',
      'ingest/legacy',
      'deploy/runbook',
    ]);
    expect(pagesNeedingAttention(mini.by_state)).toEqual([]);
  });
});
