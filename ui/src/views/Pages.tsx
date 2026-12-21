import { useEffect, useState } from 'react';
import { useClient, useOutcome } from '../client';
import { EmptyState } from '../components/EmptyState';
import {
  BlockedOutcomePanel,
  BlockingErrorPanel,
  ViolationBanner,
} from '../components/ErrorPanel';
import { LintFindings } from '../components/LintFindings';
import { LoadingState } from '../components/LoadingState';
import { PageTable } from '../components/PageTable';
import { StateBadge } from '../components/StateBadge';
import type { DomainSummary, LintFinding, PageSummary, StateName } from '../lib/envelopes';
import { isDomainPayload, isDomainsPayload, isReviewPayload } from '../lib/envelopes';
import type { PageFilter, StateFilter } from '../lib/filters';
import { filterPages, flattenPageSummaries } from '../lib/filters';
import { ALL_STATES, countForState, stateMeta } from '../lib/format';
import type { CallOutcome } from '../lib/results';

const STATE_TABS: Array<{ value: StateFilter; label: string }> = [
  { value: 'all', label: 'All' },
  ...ALL_STATES.map((state) => ({ value: state as StateFilter, label: stateMeta(state).label })),
];

function DomainSidebar({
  domains,
  filter,
  onFilterChange,
}: {
  domains: DomainSummary[];
  filter: PageFilter;
  onFilterChange: (filter: PageFilter) => void;
}) {
  return (
    <aside className="panel" aria-label="Domains">
      <p className="eyebrow">Domains</p>
      <h2>Domains</h2>
      <div className="domain-list">
        <button
          type="button"
          className="domain-item"
          aria-pressed={filter.domain === 'all'}
          onClick={() => onFilterChange({ ...filter, domain: 'all' })}
        >
          <span className="domain-item__name">All domains</span>
          <span className="domain-item__meta">
            {domains.reduce((total, domain) => total + domain.counts.pages, 0)} pages
          </span>
        </button>
        {domains.map((domain) => (
          <button
            key={domain.name}
            type="button"
            className="domain-item"
            aria-pressed={filter.domain === domain.name}
            onClick={() => onFilterChange({ ...filter, domain: domain.name })}
          >
            <span className="domain-item__name">{domain.name}</span>
            <span className="domain-item__meta">
              steward: {domain.steward ?? 'not set'} · {domain.counts.pages} page
              {domain.counts.pages === 1 ? '' : 's'}
            </span>
            {domain.scope !== null && <span className="domain-item__scope">{domain.scope}</span>}
            <span className="count-chips">
              {ALL_STATES.map((state) => {
                const count = countForState(domain.counts, state);
                if (count === 0) return null;
                return (
                  <StateBadge
                    key={state}
                    state={state}
                    label={`${stateMeta(state).label}: ${count}`}
                  />
                );
              })}
            </span>
          </button>
        ))}
      </div>
    </aside>
  );
}

// Pure Pages/Domains view: domain list on the left, segmented state filter, pages table.
export function PagesView({
  domains,
  pages,
  lint,
  filter,
  onFilterChange,
}: {
  domains: DomainSummary[];
  pages: PageSummary[];
  lint: LintFinding[];
  filter: PageFilter;
  onFilterChange: (filter: PageFilter) => void;
}) {
  const visible = filterPages(pages, filter);
  const counts: Record<StateFilter, number> = {
    all: pages.length,
    fresh: 0,
    'needs-review': 0,
    stale: 0,
    draft: 0,
  };
  for (const page of pages) counts[page.state] += 1;
  const filterActive = filter.domain !== 'all' || filter.state !== 'all';

  return (
    <div className="stack">
      <div className="view-header">
        <div>
          <p className="eyebrow">Memory register</p>
          <h1 className="view-title" tabIndex={-1}>
            Pages &amp; domains
          </h1>
          <p className="view-header__subtitle">
            Domains with steward, scope and counts; every page filtered by domain and state.
          </p>
        </div>
      </div>

      <div className="domain-layout">
        <DomainSidebar domains={domains} filter={filter} onFilterChange={onFilterChange} />

        <div className="stack">
          <div className="panel">
            <div className="filters" role="group" aria-label="State filter">
              <div className="segmented">
                {STATE_TABS.map((tab) => (
                  <button
                    key={tab.value}
                    type="button"
                    className="segmented__btn"
                    aria-pressed={filter.state === tab.value}
                    onClick={() => onFilterChange({ ...filter, state: tab.value })}
                  >
                    {tab.label} ({counts[tab.value]})
                  </button>
                ))}
              </div>
              {filterActive && (
                <button
                  type="button"
                  className="btn btn--small"
                  onClick={() => onFilterChange({ domain: 'all', state: 'all' })}
                >
                  Clear filters
                </button>
              )}
              <p className="field__hint" role="status">
                Showing {visible.length} of {pages.length} page{pages.length === 1 ? '' : 's'}
                {filter.domain === 'all' ? ' in all domains' : ` in ${filter.domain}`}.
              </p>
            </div>

            <PageTable
              pages={visible}
              emptyTitle="No pages match this filter"
              emptyText={
                pages.length === 0
                  ? 'No pages exist in this scope yet.'
                  : 'Try another domain or state, or clear the filters.'
              }
            />
            {visible.length === 0 && filterActive && (
              <div className="empty-state__action">
                <button
                  type="button"
                  className="btn btn--small"
                  onClick={() => onFilterChange({ domain: 'all', state: 'all' })}
                >
                  Clear filters
                </button>
              </div>
            )}
          </div>

          <LintFindings lint={lint} />
        </div>
      </div>

      {domains.length === 0 && (
        <EmptyState title="No domains yet">
          Domains appear when memory/&lt;domain&gt;/ contains at least one page.
        </EmptyState>
      )}
    </div>
  );
}

export function PagesScreen({
  initialDomain,
  initialState,
}: {
  initialDomain?: string;
  initialState?: StateName;
}) {
  const client = useClient();
  const call = client.call;
  const [filter, setFilter] = useState<PageFilter>({
    domain: initialDomain ?? 'all',
    state: initialState ?? 'all',
  });
  const selectedDomain = filter.domain;

  useEffect(() => {
    setFilter({ domain: initialDomain ?? 'all', state: initialState ?? 'all' });
  }, [initialDomain, initialState]);

  const domainsState = useOutcome(() => call('domains'), [client.refreshKey]);

  const [domainPages, setDomainPages] = useState<CallOutcome | null>(null);
  useEffect(() => {
    if (selectedDomain === 'all') {
      setDomainPages(null);
      return;
    }
    let cancelled = false;
    setDomainPages(null);
    call('domain', { name: selectedDomain }).then((outcome) => {
      if (!cancelled) setDomainPages(outcome);
    });
    return () => {
      cancelled = true;
    };
  }, [call, selectedDomain, client.refreshKey]);

  const applyFilter = (next: PageFilter) => {
    setFilter(next);
    client.navigate({
      name: 'pages',
      domain: next.domain === 'all' ? undefined : next.domain,
      state: next.state === 'all' ? undefined : next.state,
    });
  };

  if (domainsState.outcome === null) {
    return <LoadingState label="Running onto domains..." />;
  }
  if (domainsState.outcome.kind === 'blocked') {
    return <BlockedOutcomePanel outcome={domainsState.outcome} onRetry={domainsState.reload} />;
  }
  if (domainsState.outcome.kind === 'violation') {
    return (
      <ViolationBanner
        title="Domains failed"
        message={domainsState.outcome.message}
        stderr={domainsState.outcome.stderr}
      />
    );
  }
  if (!isDomainsPayload(domainsState.outcome.payload)) {
    return (
      <BlockingErrorPanel
        title="Unexpected payload"
        message="The domains call returned an envelope the app does not recognise."
      />
    );
  }

  const domainsPayload = domainsState.outcome.payload;
  let pages: PageSummary[] = [];
  let lint: LintFinding[] = domainsPayload.lint;

  if (selectedDomain === 'all') {
    const reviewOutcome = client.reviewOutcome;
    if (reviewOutcome === null) {
      return <LoadingState label="Running onto review..." />;
    }
    if (reviewOutcome.kind === 'blocked') {
      return <BlockedOutcomePanel outcome={reviewOutcome} onRetry={client.refresh} />;
    }
    if (reviewOutcome.kind === 'violation') {
      return (
        <ViolationBanner
          title="Pages failed"
          message={reviewOutcome.message}
          stderr={reviewOutcome.stderr}
        />
      );
    }
    if (!isReviewPayload(reviewOutcome.payload)) {
      return (
        <BlockingErrorPanel
          title="Unexpected payload"
          message="The review call returned an envelope the app does not recognise."
        />
      );
    }
    pages = flattenPageSummaries(reviewOutcome.payload.by_state);
    const seen = new Set<string>();
    lint = [];
    for (const finding of [...domainsPayload.lint, ...reviewOutcome.payload.lint]) {
      const key = `${finding.path}:${finding.line}:${finding.message}`;
      if (!seen.has(key)) {
        seen.add(key);
        lint.push(finding);
      }
    }
  } else {
    if (domainPages === null) {
      return <LoadingState label={`Running onto domain ${selectedDomain}...`} />;
    }
    if (domainPages.kind === 'blocked') {
      return <BlockedOutcomePanel outcome={domainPages} onRetry={domainsState.reload} />;
    }
    if (domainPages.kind === 'violation') {
      return (
        <ViolationBanner
          title="Domain failed"
          message={domainPages.message}
          stderr={domainPages.stderr}
        />
      );
    }
    if (!isDomainPayload(domainPages.payload)) {
      return (
        <BlockingErrorPanel
          title="Unexpected payload"
          message="The domain call returned an envelope the app does not recognise."
        />
      );
    }
    pages = domainPages.payload.pages;
    lint = domainPages.payload.lint;
  }

  return (
    <PagesView
      domains={domainsPayload.domains}
      pages={pages}
      lint={lint}
      filter={filter}
      onFilterChange={applyFilter}
    />
  );
}
