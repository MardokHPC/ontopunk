import { useClient } from '../client';
import { EmptyState } from '../components/EmptyState';
import { BlockedOutcomePanel, BlockingErrorPanel, ViolationBanner } from '../components/ErrorPanel';
import { LintFindings } from '../components/LintFindings';
import { LoadingState } from '../components/LoadingState';
import { PageTable } from '../components/PageTable';
import { StateBadge } from '../components/StateBadge';
import type { ReviewPayload } from '../lib/envelopes';
import { isReviewPayload } from '../lib/envelopes';
import {
  ALL_STATES,
  countForState,
  formatCountsSummary,
  formatPendingCandidates,
  stateMeta,
} from '../lib/format';
import { routeHref } from '../routes';

function CountCell({ value, tone }: { value: number; tone?: 'review' | 'stale' }) {
  if (value === 0) return <span className="cell-muted">0</span>;
  const classes = ['count-cell'];
  if (tone === 'review') classes.push('count-cell--review');
  if (tone === 'stale') classes.push('count-cell--stale');
  return <span className={classes.join(' ')}>{value}</span>;
}

// Pure dashboard view: state tiles, attention first, draft/fresh tables, domains.
export function DashboardView({ payload }: { payload: ReviewPayload }) {
  const attention = [...payload.by_state.stale, ...payload.by_state.needs_review];
  return (
    <div className="stack">
      <div className="view-header">
        <div>
          <p className="eyebrow">Overview</p>
          <h1 className="view-title" tabIndex={-1}>
            Dashboard
          </h1>
          <p className="view-header__subtitle">
            {formatCountsSummary(payload.counts)} ·{' '}
            {formatPendingCandidates(payload.pending_candidates)}
          </p>
        </div>
      </div>

      <section className="tiles" aria-label="Page counts by state">
        <div className="tile">
          <span className="tile__value">{payload.counts.pages}</span>
          <span className="tile__label">
            <span className="eyebrow eyebrow--plain">Pages</span>
          </span>
          <span className="tile__desc">Total summarized pages</span>
        </div>
        {ALL_STATES.map((state) => (
          <div className="tile" key={state} data-state={state}>
            <span className="tile__value">{countForState(payload.counts, state)}</span>
            <span className="tile__label">
              <StateBadge state={state} />
            </span>
            <span className="tile__desc">{stateMeta(state).description}</span>
          </div>
        ))}
        <div className="tile tile--pending">
          <span className="tile__value">{payload.pending_candidates.total}</span>
          <span className="tile__label">
            <span className="eyebrow eyebrow--plain">Pending candidates</span>
          </span>
          <span className="tile__desc">
            {payload.pending_candidates.notes} note
            {payload.pending_candidates.notes === 1 ? '' : 's'}, {payload.pending_candidates.snippets}{' '}
            snippet{payload.pending_candidates.snippets === 1 ? '' : 's'}
          </span>
        </div>
      </section>

      <section className="panel" aria-label="Needs attention">
        <div className="panel__head">
          <div>
            <p className="eyebrow">Attention</p>
            <h2>Needs attention</h2>
          </div>
          <span className="chip">{attention.length === 0 ? 'none' : attention.length}</span>
        </div>
        {attention.length === 0 ? (
          <EmptyState title="No certified pages need attention">
            Stale and needs-review pages appear here first, with the reasons from the last freshness
            check.
          </EmptyState>
        ) : (
          <div className="stack">
            {payload.by_state.stale.length > 0 && (
              <div>
                <h3>Stale ({payload.by_state.stale.length})</h3>
                <PageTable pages={payload.by_state.stale} emptyTitle="No stale pages" />
              </div>
            )}
            {payload.by_state.needs_review.length > 0 && (
              <div>
                <h3>Needs review ({payload.by_state.needs_review.length})</h3>
                <PageTable pages={payload.by_state.needs_review} emptyTitle="No pages need review" />
              </div>
            )}
          </div>
        )}
      </section>

      <section className="panel" aria-label="Draft pages">
        <div className="panel__head">
          <div>
            <p className="eyebrow">Not certified</p>
            <h2>Draft pages ({payload.by_state.draft.length})</h2>
          </div>
        </div>
        <PageTable
          pages={payload.by_state.draft}
          emptyTitle="No draft pages"
          emptyText="Draft pages wait in the inbox under New pages until certified."
        />
      </section>

      <section className="panel" aria-label="Fresh pages">
        <div className="panel__head">
          <div>
            <p className="eyebrow">Certified and matching</p>
            <h2>Fresh pages ({payload.by_state.fresh.length})</h2>
          </div>
        </div>
        <PageTable
          pages={payload.by_state.fresh}
          emptyTitle="No fresh pages"
          emptyText="Re-certify a page to make it fresh again."
        />
      </section>

      <section className="panel" aria-label="Domains">
        <div className="panel__head">
          <div>
            <p className="eyebrow">Stewardship</p>
            <h2>Domains ({payload.domains.length})</h2>
          </div>
          <a className="btn btn--small" href={routeHref({ name: 'pages' })}>
            Browse all pages
          </a>
        </div>
        {payload.domains.length === 0 ? (
          <EmptyState title="No domains yet">
            Domains are directories under memory/ with at least one page.
          </EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="reg">
              <thead>
                <tr>
                  <th scope="col">Domain</th>
                  <th scope="col">Steward</th>
                  <th scope="col">Scope</th>
                  <th scope="col">Pages</th>
                  <th scope="col">Fresh</th>
                  <th scope="col">Needs review</th>
                  <th scope="col">Stale</th>
                  <th scope="col">Draft</th>
                </tr>
              </thead>
              <tbody>
                {payload.domains.map((domain) => (
                  <tr key={domain.name}>
                    <td>
                      <a
                        className="row-link"
                        href={routeHref({ name: 'pages', domain: domain.name })}
                      >
                        {domain.name}
                      </a>
                    </td>
                    <td>{domain.steward ?? <span className="cell-muted">not set</span>}</td>
                    <td>{domain.scope ?? <span className="cell-muted">not set</span>}</td>
                    <td>{domain.counts.pages}</td>
                    <td>
                      <CountCell value={domain.counts.fresh} />
                    </td>
                    <td>
                      <CountCell value={domain.counts.needs_review} tone="review" />
                    </td>
                    <td>
                      <CountCell value={domain.counts.stale} tone="stale" />
                    </td>
                    <td>
                      <CountCell value={domain.counts.draft} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <LintFindings lint={payload.lint} />

      {payload.counts.pages === 0 && (
        <EmptyState title="No memory pages yet">
          Create memory/&lt;domain&gt;/&lt;page&gt;.md in your editor, or promote a candidate in the
          review queue, then certify it with onto certify.
        </EmptyState>
      )}

      <nav className="quick-links" aria-label="Quick links">
        <a href={routeHref({ name: 'pages' })}>Browse pages</a>
        <a href={routeHref({ name: 'review' })}>Review queue</a>
        <a href={routeHref({ name: 'brief' })}>Build a brief</a>
        <a href={routeHref({ name: 'search' })}>Search memory</a>
        <a href={routeHref({ name: 'graph' })}>Memory map</a>
      </nav>
    </div>
  );
}

export function DashboardScreen() {
  const client = useClient();
  const outcome = client.reviewOutcome;
  if (outcome === null) {
    return <LoadingState label="Running onto review..." />;
  }
  if (outcome.kind === 'blocked') {
    return <BlockedOutcomePanel outcome={outcome} onRetry={client.refresh} />;
  }
  if (outcome.kind === 'violation') {
    return (
      <ViolationBanner title="Review failed" message={outcome.message} stderr={outcome.stderr} />
    );
  }
  if (!isReviewPayload(outcome.payload)) {
    return (
      <BlockingErrorPanel
        title="Unexpected payload"
        message="The review call returned an envelope the app does not recognise."
      />
    );
  }
  return <DashboardView payload={outcome.payload} />;
}
