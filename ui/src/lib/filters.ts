// Pure filters for pages and domains (used by views and tested on fixtures).

import type { DomainSummary, PageSummary, ReviewPayload, StateName } from './envelopes';

export type StateFilter = 'all' | StateName;

export interface PageFilter {
  domain: 'all' | string;
  state: StateFilter;
}

export const DEFAULT_PAGE_FILTER: PageFilter = { domain: 'all', state: 'all' };

export function flattenPageSummaries(byState: ReviewPayload['by_state']): PageSummary[] {
  const pages = [
    ...byState.fresh,
    ...byState.needs_review,
    ...byState.stale,
    ...byState.draft,
  ];
  return pages.sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
}

export function filterPages(pages: PageSummary[], filter: PageFilter): PageSummary[] {
  return pages.filter((page) => {
    if (filter.domain !== 'all' && page.domain !== filter.domain) return false;
    if (filter.state !== 'all' && page.state !== filter.state) return false;
    return true;
  });
}

export function domainNames(domains: DomainSummary[]): string[] {
  return domains.map((domain) => domain.name).sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
}

export function countByState(pages: PageSummary[]): Record<StateName, number> {
  const result: Record<StateName, number> = {
    fresh: 0,
    'needs-review': 0,
    stale: 0,
    draft: 0,
  };
  for (const page of pages) {
    result[page.state] += 1;
  }
  return result;
}

export function pagesNeedingAttention(byState: ReviewPayload['by_state']): PageSummary[] {
  return [...byState.stale, ...byState.needs_review];
}
