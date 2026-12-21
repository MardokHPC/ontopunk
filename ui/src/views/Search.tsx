import { useEffect, useRef, useState } from 'react';
import { useClient } from '../client';
import { EmptyState } from '../components/EmptyState';
import {
  BlockedOutcomePanel,
  BlockingErrorPanel,
  InlineNotice,
  ViolationBanner,
} from '../components/ErrorPanel';
import { LoadingState } from '../components/LoadingState';
import {
  KindChip,
  MonoChip,
  StateBadge,
  StatusChip,
  UnverifiedChip,
} from '../components/StateBadge';
import type { SearchPayload, SearchResult } from '../lib/envelopes';
import { isSearchPayload } from '../lib/envelopes';
import { describeReason, formatComponents, formatTier } from '../lib/format';
import { buildSearchParams, type SearchFormValues } from '../lib/forms';
import type { CallOutcome } from '../lib/results';
import { routeHref } from '../routes';

function ResultTitle({ result }: { result: SearchResult }) {
  if (result.kind === 'page' && result.path !== null) {
    return (
      <a className="row-link" href={routeHref({ name: 'page', pageId: result.id })}>
        {result.title}
      </a>
    );
  }
  return (
    <a className="row-link" href={routeHref({ name: 'review' })}>
      {result.title}
    </a>
  );
}

// Pure results view: counts, tokens, ranked table with score, state, tier, unverified.
export function SearchView({
  payload,
  onClear,
}: {
  payload: SearchPayload;
  onClear?: () => void;
}) {
  return (
    <div className="stack" aria-label="Search results">
      <section className="panel" aria-label="Search summary">
        <div className="panel__head">
          <div>
            <p className="eyebrow">Ranked results</p>
            <h2>Results for &quot;{payload.query}&quot;</h2>
          </div>
          <span className="chip">{payload.counts.total} matches</span>
        </div>
        <div className="search-summary">
          <span className="field__hint">
            {payload.counts.pages} page{payload.counts.pages === 1 ? '' : 's'}, {payload.counts.candidates}{' '}
            candidate{payload.counts.candidates === 1 ? '' : 's'} · limit {payload.limit}
            {payload.domain !== null && ` · domain ${payload.domain}`}
            {payload.status !== null && ` · status ${payload.status}`}
            {payload.kind !== null && ` · kind ${payload.kind}`}
          </span>
        </div>
        {payload.tokens.length > 0 && (
          <div className="count-chips">
            <span className="eyebrow eyebrow--plain">Query tokens</span>
            {payload.tokens.map((token) => (
              <MonoChip key={token}>{token}</MonoChip>
            ))}
          </div>
        )}
        {payload.warnings.length > 0 && (
          <div className="brief-warnings">
            <InlineNotice tone="warning" title="Warnings">
              <ul>
                {payload.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            </InlineNotice>
          </div>
        )}
      </section>

      {payload.results.length === 0 ? (
        <EmptyState
          title="No matches for these filters."
          action={
            onClear ? (
              <button type="button" className="btn btn--small" onClick={onClear}>
                Clear
              </button>
            ) : undefined
          }
        >
          Try a different query, a wider domain, or clear status and kind.
        </EmptyState>
      ) : (
        <section className="panel" aria-label="Search results table">
          <div className="table-wrap">
            <table className="reg">
              <thead>
                <tr>
                  <th scope="col">Title / Id</th>
                  <th scope="col">Kind</th>
                  <th scope="col">State / Status</th>
                  <th scope="col">Domain</th>
                  <th scope="col">Score</th>
                  <th scope="col">Components</th>
                  <th scope="col">Tier</th>
                  <th scope="col">Unverified</th>
                  <th scope="col">Reasons</th>
                  <th scope="col">Source</th>
                </tr>
              </thead>
              <tbody>
                {payload.results.map((result) => (
                  <tr key={`${result.kind}-${result.id}`}>
                    <td>
                      <ResultTitle result={result} />
                      <div className="cell-mono cell-muted">{result.id}</div>
                    </td>
                    <td>
                      <KindChip kind={result.kind} />
                    </td>
                    <td>
                      <div className="count-chips">
                        <StateBadge state={result.state} />
                        <StatusChip status={result.status} />
                      </div>
                    </td>
                    <td className="cell-mono">{result.domain ?? '—'}</td>
                    <td className="cell-mono">{result.score}</td>
                    <td className="component-chips">{formatComponents(result.components)}</td>
                    <td>{formatTier(result.tier)}</td>
                    <td>{result.unverified ? <UnverifiedChip /> : 'no'}</td>
                    <td>
                      {result.reasons.length === 0 ? (
                        <span className="cell-muted">—</span>
                      ) : (
                        <ul className="reasons">
                          {result.reasons.map((reason) => (
                            <li key={reason} title={reason}>
                              {describeReason(reason)}
                            </li>
                          ))}
                        </ul>
                      )}
                    </td>
                    <td className="cell-mono cell-muted">{result.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}

export function SearchScreen({ initialQuery }: { initialQuery?: string }) {
  const client = useClient();
  const call = client.call;
  const emptyValues: SearchFormValues = {
    query: initialQuery ?? '',
    domain: '',
    status: '',
    kind: '',
    limit: '20',
  };
  const [values, setValues] = useState<SearchFormValues>(emptyValues);
  const [errors, setErrors] = useState<string[]>([]);
  const [outcome, setOutcome] = useState<CallOutcome | null>(null);
  const [pending, setPending] = useState(false);
  const summaryRef = useRef<HTMLUListElement>(null);
  const domains = client.review?.domains.map((domain) => domain.name) ?? [];

  useEffect(() => {
    if (initialQuery !== undefined) {
      setValues((previous) => ({ ...previous, query: initialQuery }));
    }
  }, [initialQuery]);

  const update = (field: keyof SearchFormValues, value: string) => {
    setValues((previous) => ({ ...previous, [field]: value }));
  };

  const run = async () => {
    const built = buildSearchParams(values);
    if (built.params === undefined) {
      setErrors(built.errors);
      return;
    }
    setErrors([]);
    setPending(true);
    const result = await call('search', { ...built.params });
    setOutcome(result);
    setPending(false);
  };

  useEffect(() => {
    if (errors.length > 0) summaryRef.current?.focus();
  }, [errors]);

  const clear = () => {
    setValues({ query: '', domain: '', status: '', kind: '', limit: '20' });
    setErrors([]);
    setOutcome(null);
  };

  const hasError = (prefix: string) => errors.some((error) => error.startsWith(prefix));
  const errorsFor = (prefix: string) => errors.filter((error) => error.startsWith(prefix));

  return (
    <div className="stack">
      <div className="view-header">
        <div>
          <p className="eyebrow">Lookup</p>
          <h1 className="view-title" tabIndex={-1}>
            Search
          </h1>
          <p className="view-header__subtitle">
            Rank pages and candidates for a query. Status filters the header status; pending matches
            candidates only.
          </p>
        </div>
      </div>

      <form
        className="filters panel"
        aria-label="Search form"
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          void run();
        }}
      >
        <div className="field field--grow">
          <label className="field__label" htmlFor="search-query">
            Query (required, max 500 chars)
          </label>
          <input
            id="search-query"
            className="input"
            type="text"
            value={values.query}
            onChange={(event) => update('query', event.target.value)}
            placeholder="refund"
            aria-invalid={hasError('Query') ? true : undefined}
          />
          {errorsFor('Query').map((error) => (
            <span key={error} className="field__error">
              {error}
            </span>
          ))}
        </div>
        <div className="field">
          <label className="field__label" htmlFor="search-domain">
            Domain
          </label>
          <select
            id="search-domain"
            className="select"
            value={values.domain}
            onChange={(event) => update('domain', event.target.value)}
            aria-invalid={hasError('Invalid domain') ? true : undefined}
          >
            <option value="">All domains</option>
            {domains.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
          {errorsFor('Invalid domain').map((error) => (
            <span key={error} className="field__error">
              {error}
            </span>
          ))}
        </div>
        <div className="field">
          <label className="field__label" htmlFor="search-status">
            Status
          </label>
          <select
            id="search-status"
            className="select"
            value={values.status}
            onChange={(event) => update('status', event.target.value)}
            aria-describedby="search-status-hint"
          >
            <option value="">Any status</option>
            <option value="certified">certified</option>
            <option value="draft">draft</option>
            <option value="pending">pending (candidates only)</option>
          </select>
          <span className="field__hint" id="search-status-hint">
            pending matches candidates only.
          </span>
        </div>
        <div className="field">
          <label className="field__label" htmlFor="search-kind">
            Kind
          </label>
          <select
            id="search-kind"
            className="select"
            value={values.kind}
            onChange={(event) => update('kind', event.target.value)}
          >
            <option value="">Any kind</option>
            <option value="page">page</option>
            <option value="candidate">candidate</option>
          </select>
        </div>
        <div className="field">
          <label className="field__label" htmlFor="search-limit">
            Limit (1–200)
          </label>
          <input
            id="search-limit"
            className="input input--narrow"
            type="number"
            min={1}
            max={200}
            step={1}
            value={values.limit}
            onChange={(event) => update('limit', event.target.value)}
            aria-invalid={hasError('Limit') ? true : undefined}
          />
          {errorsFor('Limit').map((error) => (
            <span key={error} className="field__error">
              {error}
            </span>
          ))}
        </div>
        <button type="submit" className="btn btn--primary" disabled={pending}>
          {pending ? 'Searching...' : 'Search'}
        </button>
      </form>

      {errors.length > 0 && (
        <ul className="form-errors" role="alert" tabIndex={-1} ref={summaryRef}>
          {errors.map((error) => (
            <li key={error}>{error}</li>
          ))}
        </ul>
      )}

      {pending && <LoadingState label="Running onto search..." />}

      {!pending && outcome === null ? (
        <EmptyState title="No search yet">
          Enter a query and choose Search. Results show score, state, tier and an unverified label
          for candidates.
        </EmptyState>
      ) : !pending && outcome !== null && outcome.kind === 'blocked' ? (
        <BlockedOutcomePanel
          outcome={outcome}
          onRetry={() => {
            void run();
          }}
        />
      ) : !pending && outcome !== null && outcome.kind === 'violation' ? (
        <ViolationBanner title="Search failed" message={outcome.message} stderr={outcome.stderr} />
      ) : !pending && outcome !== null ? (
        outcome.kind === 'ok' && isSearchPayload(outcome.payload) ? (
          <SearchView payload={outcome.payload} onClear={clear} />
        ) : outcome.kind === 'ok' ? (
          <BlockingErrorPanel
            title="Unexpected payload"
            message="The search call returned an envelope the app does not recognise."
          />
        ) : null
      ) : null}
    </div>
  );
}
