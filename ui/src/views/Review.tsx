import { useEffect, useRef, useState, type ReactNode } from 'react';
import { useClient, useOutcome } from '../client';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { EmptyState } from '../components/EmptyState';
import {
  BlockedOutcomePanel,
  BlockingErrorPanel,
  InlineNotice,
  ViolationBanner,
} from '../components/ErrorPanel';
import { LoadingState } from '../components/LoadingState';
import { PageTable } from '../components/PageTable';
import {
  KindChip,
  MonoChip,
  StateBadge,
  UnverifiedChip,
} from '../components/StateBadge';
import type { Candidate, CandidatesPayload, ReviewPayload } from '../lib/envelopes';
import {
  isCandidatesPayload,
  isCertifyPayload,
  isDiscardPayload,
  isReviewPayload,
} from '../lib/envelopes';
import {
  buildPromoteParams,
  buildPromotionPreview,
  initialPromoteForm,
  type PromoteFormValues,
} from '../lib/forms';
import type { CallOutcome } from '../lib/results';

export type CandidateStatusFilter = 'pending' | 'promoted' | 'dismissed';

export interface CandidateActions {
  promote: (candidate: Candidate, values: PromoteFormValues) => Promise<CallOutcome>;
}

const FIELD_KEYS = ['owner', 'domain', 'slug', 'title', 'anchors'] as const;
type FieldKey = (typeof FIELD_KEYS)[number];

function fieldOfError(error: string): FieldKey | 'form' {
  if (error.startsWith('Owner')) return 'owner';
  if (error.startsWith('Domain') || error.startsWith('Invalid domain')) return 'domain';
  if (error.startsWith('Slug') || error.startsWith('Invalid page name')) return 'slug';
  if (error.startsWith('Title')) return 'title';
  if (error.startsWith('Invalid anchor') || error.startsWith('A certified page requires')) {
    return 'anchors';
  }
  return 'form';
}

function CandidateOutcome({ outcome }: { outcome: CallOutcome }) {
  if (outcome.kind === 'ok') return null;
  if (outcome.kind === 'violation') {
    return (
      <ViolationBanner
        title="Action rejected by the CLI"
        message={outcome.message}
        stderr={outcome.stderr}
      />
    );
  }
  return <BlockedOutcomePanel outcome={outcome} />;
}

function CandidateMeta({ candidate }: { candidate: Candidate }) {
  return (
    <div className="stack stack--tight">
      <div className="cell-muted">
        source <code>{candidate.source}</code>
        {candidate.sources.length > 0 && (
          <>
            {' '}
            · sources <code>{candidate.sources.join(', ')}</code>
          </>
        )}
        {candidate.domain !== null && (
          <>
            {' '}
            · domain hint <code>{candidate.domain}</code>
          </>
        )}
        {candidate.page !== null && (
          <>
            {' '}
            · page hint <code>{candidate.page}</code>
          </>
        )}
      </div>
      {candidate.kind === 'snippet' && (
        <div className="cell-muted">
          term <code>{candidate.term ?? '—'}</code> · source kind{' '}
          <code>{candidate.source_kind ?? '—'}</code> · source path{' '}
          <code>{candidate.source_path ?? '—'}</code> · source ref{' '}
          <code>{candidate.source_ref ?? candidate.source}</code>
        </div>
      )}
      {candidate.anchors.length > 0 && (
        <div className="cell-muted">
          anchor hints: <code>{candidate.anchors.join(', ')}</code>
        </div>
      )}
      {candidate.promoted_page !== null && (
        <div className="cell-muted">
          promoted to <code>{candidate.promoted_page}</code>
        </div>
      )}
    </div>
  );
}

// Candidate card: details, page preview, promotion form, actions.
export function CandidateCard({
  candidate,
  actions,
  onDiscardRequest,
}: {
  candidate: Candidate;
  actions?: CandidateActions;
  onDiscardRequest?: (candidate: Candidate) => void;
}) {
  const [values, setValues] = useState<PromoteFormValues>(() => initialPromoteForm(candidate));
  const [showErrors, setShowErrors] = useState(false);
  const [pending, setPending] = useState(false);
  const [outcome, setOutcome] = useState<CallOutcome | null>(null);
  const summaryRef = useRef<HTMLUListElement>(null);
  const preview = buildPromotionPreview(candidate, values);
  const errors = buildPromoteParams(candidate, values).errors;
  const errorsByField = new Map<FieldKey | 'form', string[]>();
  for (const error of errors) {
    const key = fieldOfError(error);
    errorsByField.set(key, [...(errorsByField.get(key) ?? []), error]);
  }
  const fieldError = (field: FieldKey): string | undefined =>
    showErrors ? errorsByField.get(field)?.[0] : undefined;
  const idPrefix = `candidate-${candidate.id}`;
  const update = (field: keyof PromoteFormValues, value: string) => {
    setValues((previous) => ({ ...previous, [field]: value }));
  };

  useEffect(() => {
    if (showErrors && errors.length > 0) summaryRef.current?.focus();
  }, [showErrors, errors.length]);

  const handlePromote = async () => {
    const built = buildPromoteParams(candidate, values);
    if (built.params === undefined) {
      setShowErrors(true);
      setOutcome(null);
      return;
    }
    setShowErrors(false);
    if (!actions) return;
    setPending(true);
    setOutcome(null);
    const result = await actions.promote(candidate, values);
    setPending(false);
    setOutcome(result);
  };

  const inputProps = (field: FieldKey) => ({
    id: `${idPrefix}-${field}`,
    'aria-invalid': fieldError(field) !== undefined ? true : undefined,
    'aria-describedby': fieldError(field) !== undefined ? `${idPrefix}-${field}-error` : undefined,
  });

  const renderFieldError = (field: FieldKey) => {
    const message = fieldError(field);
    if (message === undefined) return null;
    return (
      <span className="field__error" id={`${idPrefix}-${field}-error`}>
        {message}
      </span>
    );
  };

  return (
    <article className="candidate-card" aria-label={`Candidate ${candidate.id}`}>
      <div className="row">
        <KindChip kind={candidate.kind} />
        <UnverifiedChip />
        <StateBadge state={candidate.state} />
        <MonoChip>{candidate.id}</MonoChip>
      </div>

      <p className="candidate-card__text">{candidate.text}</p>
      <CandidateMeta candidate={candidate} />

      {candidate.reasons.length > 0 && (
        <ul className="reasons">
          {candidate.reasons.map((reason) => (
            <li key={reason} title={reason}>
              {reason}
            </li>
          ))}
        </ul>
      )}

      <div className="panel panel--iron">
        <div className="panel__head">
          <h3>Promote to a page</h3>
        </div>
        <form
          className="stack"
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            void handlePromote();
          }}
        >
          <div className="grid grid--two">
            <div className="field">
              <label className="field__label" htmlFor={`${idPrefix}-owner`}>
                Owner (role, required)
              </label>
              <input
                {...inputProps('owner')}
                className="input"
                type="text"
                value={values.owner}
                onChange={(event) => update('owner', event.target.value)}
                placeholder="billing-team"
              />
              {renderFieldError('owner')}
            </div>
            <div className="field">
              <label className="field__label" htmlFor={`${idPrefix}-domain`}>
                Domain
              </label>
              <input
                {...inputProps('domain')}
                className="input"
                type="text"
                value={values.domain}
                onChange={(event) => update('domain', event.target.value)}
                placeholder="billing"
              />
              {renderFieldError('domain')}
            </div>
            <div className="field">
              <label className="field__label" htmlFor={`${idPrefix}-slug`}>
                Page slug
              </label>
              <input
                {...inputProps('slug')}
                className="input"
                type="text"
                value={values.slug}
                onChange={(event) => update('slug', event.target.value)}
                placeholder="retry-budget"
              />
              {renderFieldError('slug')}
            </div>
            <div className="field">
              <label className="field__label" htmlFor={`${idPrefix}-title`}>
                Title
              </label>
              <input
                {...inputProps('title')}
                className="input"
                type="text"
                value={values.title}
                onChange={(event) => update('title', event.target.value)}
              />
              {renderFieldError('title')}
            </div>
          </div>
          <div className="field">
            <label className="field__label" htmlFor={`${idPrefix}-anchors`}>
              Anchors
            </label>
            <textarea
              {...inputProps('anchors')}
              className="textarea"
              value={values.anchors}
              onChange={(event) => update('anchors', event.target.value)}
            />
            {renderFieldError('anchors')}
            <span className="field__hint">
              Comma or space separated file paths with optional #symbol. Leave empty to use the
              candidate&apos;s own anchors ({candidate.anchors.length} on record).
            </span>
          </div>
          <fieldset className="radio-group">
            <legend>Page status</legend>
            <label className="radio-option">
              <input
                type="radio"
                name={`${idPrefix}-mode`}
                value="certified"
                checked={values.mode === 'certified'}
                onChange={() => update('mode', 'certified')}
              />
              Certified (requires at least one anchor that resolves)
            </label>
            <label className="radio-option">
              <input
                type="radio"
                name={`${idPrefix}-mode`}
                value="draft"
                checked={values.mode === 'draft'}
                onChange={() => update('mode', 'draft')}
              />
              Draft (not certified)
            </label>
          </fieldset>

          <div>
            <h4>Page preview</h4>
            <p className="field__hint">
              <code>{preview.path}</code> · Nothing is written until you promote.
            </p>
            <pre className="promote-preview">{preview.content}</pre>
          </div>

          {showErrors && errors.length > 0 && (
            <ul className="form-errors" role="alert" tabIndex={-1} ref={summaryRef}>
              {errors.map((error) => (
                <li key={error}>{error}</li>
              ))}
            </ul>
          )}

          <div className="row">
            <button type="submit" className="btn btn--primary" disabled={pending}>
              {pending ? 'Promoting...' : 'Promote candidate'}
            </button>
            <button
              type="button"
              className="btn btn--danger"
              disabled={pending}
              onClick={() => onDiscardRequest?.(candidate)}
            >
              Discard candidate
            </button>
          </div>
        </form>
      </div>

      {outcome !== null && <CandidateOutcome outcome={outcome} />}
    </article>
  );
}

function CandidateSummary({ candidate }: { candidate: Candidate }) {
  return (
    <article className="candidate-card" aria-label={`Candidate ${candidate.id}`}>
      <div className="row">
        <KindChip kind={candidate.kind} />
        <StateBadge state={candidate.state} />
        <MonoChip>{candidate.id}</MonoChip>
        <span className="chip">{candidate.status}</span>
      </div>
      <p className="candidate-card__text">{candidate.text}</p>
      <CandidateMeta candidate={candidate} />
      {candidate.reasons.length > 0 && (
        <ul className="reasons">
          {candidate.reasons.map((reason) => (
            <li key={reason} title={reason}>
              {reason}
            </li>
          ))}
        </ul>
      )}
    </article>
  );
}

const STATUS_TABS: Array<{ value: CandidateStatusFilter; label: string }> = [
  { value: 'pending', label: 'Pending' },
  { value: 'promoted', label: 'Promoted' },
  { value: 'dismissed', label: 'Dismissed' },
];

// Pure review queue view: status tabs, candidates, pages needing attention.
export function ReviewView({
  candidatesPayload,
  reviewPayload,
  statusFilter = 'pending',
  onStatusFilterChange,
  actions,
  onDiscardRequest,
  notice,
}: {
  candidatesPayload: CandidatesPayload;
  reviewPayload: ReviewPayload | null;
  statusFilter?: CandidateStatusFilter;
  onStatusFilterChange?: (status: CandidateStatusFilter) => void;
  actions?: CandidateActions;
  onDiscardRequest?: (candidate: Candidate) => void;
  notice?: ReactNode;
}) {
  const counts = candidatesPayload.counts;
  const candidates = candidatesPayload.candidates;
  return (
    <div className="stack">
      <div className="view-header">
        <div>
          <p className="eyebrow">Human decision</p>
          <h1 className="view-title" tabIndex={-1}>
            Review queue
          </h1>
          <p className="view-header__subtitle">
            Pending notes and snippets from agents. Promotion creates a page through onto certify;
            nothing is certified automatically.
          </p>
        </div>
        <div className="count-chips">
          <span className="chip">pending: {counts.pending}</span>
          <span className="chip">promoted: {counts.promoted}</span>
          <span className="chip">dismissed: {counts.dismissed}</span>
          <span className="chip">total: {counts.total}</span>
        </div>
      </div>

      {notice}

      <div className="segmented" role="group" aria-label="Candidate status">
        {STATUS_TABS.map((tab) => (
          <button
            key={tab.value}
            type="button"
            className="segmented__btn"
            aria-pressed={statusFilter === tab.value}
            onClick={() => onStatusFilterChange?.(tab.value)}
          >
            {tab.label} ({counts[tab.value]})
          </button>
        ))}
      </div>

      <section className="stack" aria-label="Candidates">
        <h2>{STATUS_TABS.find((tab) => tab.value === statusFilter)?.label ?? 'Pending'} candidates</h2>
        {candidates.length === 0 ? (
          <EmptyState
            title={
              statusFilter === 'pending'
                ? 'No pending candidates'
                : statusFilter === 'promoted'
                  ? 'No promoted candidates'
                  : 'No dismissed candidates'
            }
          >
            {statusFilter === 'pending'
              ? 'Agent notes (onto note) and learned snippets (onto learn) waiting for a human decision appear here.'
              : 'Decisions recorded in .onto/decisions.json move candidates to this list.'}
          </EmptyState>
        ) : statusFilter === 'pending' ? (
          candidates.map((candidate) => (
            <CandidateCard
              key={candidate.id}
              candidate={candidate}
              actions={actions}
              onDiscardRequest={onDiscardRequest}
            />
          ))
        ) : (
          candidates.map((candidate) => <CandidateSummary key={candidate.id} candidate={candidate} />)
        )}
      </section>

      <section className="stack" aria-label="Pages needing attention">
        <h2>Needs review and stale pages</h2>
        {reviewPayload === null ? (
          <EmptyState title="Page state unavailable">
            The review payload could not be loaded, so stale and needs-review pages are not listed.
          </EmptyState>
        ) : (
          <>
            <div className="panel">
              <div className="panel__head">
                <h3>Needs review ({reviewPayload.by_state.needs_review.length})</h3>
              </div>
              <PageTable
                pages={reviewPayload.by_state.needs_review}
                emptyTitle="No pages need review"
              />
            </div>
            <div className="panel">
              <div className="panel__head">
                <h3>Stale ({reviewPayload.by_state.stale.length})</h3>
              </div>
              <PageTable pages={reviewPayload.by_state.stale} emptyTitle="No stale pages" />
            </div>
          </>
        )}
      </section>
    </div>
  );
}

export function describeReviewOutcome(outcome: CallOutcome): string | null {
  if (outcome.kind !== 'ok') return null;
  if (isCertifyPayload(outcome.payload)) {
    return `Created page ${outcome.payload.page} (${outcome.payload.status}, ${outcome.payload.state}) at ${outcome.payload.path}.`;
  }
  if (isDiscardPayload(outcome.payload)) {
    return `Dismissed ${outcome.payload.kind} ${outcome.payload.id}${outcome.payload.newly_dismissed ? '' : ' (already dismissed)'}.`;
  }
  return 'Action completed.';
}

export function ReviewScreen() {
  const client = useClient();
  const call = client.call;
  const [statusFilter, setStatusFilter] = useState<CandidateStatusFilter>('pending');
  const state = useOutcome(
    () => call('candidates', { status: statusFilter }),
    [client.refreshKey, statusFilter],
  );
  const [notice, setNotice] = useState<{ tone: 'success' | 'error'; text: string } | null>(null);
  const [discardTarget, setDiscardTarget] = useState<Candidate | null>(null);
  const [discardPending, setDiscardPending] = useState(false);

  const actions: CandidateActions = {
    promote: async (candidate, values) => {
      const built = buildPromoteParams(candidate, values);
      if (built.params === undefined) {
        return {
          kind: 'violation',
          payload: null,
          message: built.errors.join(' '),
          stderr: '',
        };
      }
      const outcome = await call('certify_candidate', { ...built.params });
      const text = describeReviewOutcome(outcome);
      if (text !== null) {
        setNotice({ tone: 'success', text });
        client.refresh();
      }
      return outcome;
    },
  };

  const confirmDiscard = async () => {
    if (discardTarget === null) return;
    setDiscardPending(true);
    const outcome = await call('discard', { candidate_id: discardTarget.id });
    setDiscardPending(false);
    setDiscardTarget(null);
    const text = describeReviewOutcome(outcome);
    if (text !== null) {
      setNotice({ tone: 'success', text });
      client.refresh();
    } else if (outcome.kind === 'violation') {
      setNotice({ tone: 'error', text: outcome.message });
    } else if (outcome.kind === 'blocked') {
      setNotice({ tone: 'error', text: `${outcome.title}: ${outcome.message}` });
    }
  };

  const reviewOutcome = client.reviewOutcome;
  const reviewPayload =
    reviewOutcome !== null && reviewOutcome.kind === 'ok' && isReviewPayload(reviewOutcome.payload)
      ? reviewOutcome.payload
      : null;

  if (state.outcome === null) {
    return <LoadingState label="Running onto candidates..." />;
  }
  if (state.outcome.kind === 'blocked') {
    return <BlockedOutcomePanel outcome={state.outcome} onRetry={state.reload} />;
  }
  if (state.outcome.kind === 'violation') {
    return (
      <ViolationBanner
        title="Candidates failed"
        message={state.outcome.message}
        stderr={state.outcome.stderr}
      />
    );
  }
  if (!isCandidatesPayload(state.outcome.payload)) {
    return (
      <BlockingErrorPanel
        title="Unexpected payload"
        message="The candidates call returned an envelope the app does not recognise."
      />
    );
  }

  return (
    <>
      <ReviewView
        candidatesPayload={state.outcome.payload}
        reviewPayload={reviewPayload}
        statusFilter={statusFilter}
        onStatusFilterChange={setStatusFilter}
        actions={actions}
        onDiscardRequest={setDiscardTarget}
        notice={
          notice === null ? undefined : (
            <InlineNotice tone={notice.tone} title={notice.tone === 'success' ? 'Done' : 'Discard failed'}>
              <p>{notice.text}</p>
            </InlineNotice>
          )
        }
      />
      <ConfirmDialog
        open={discardTarget !== null}
        title="Discard candidate?"
        confirmLabel="Discard permanently"
        tone="danger"
        pending={discardPending}
        onCancel={() => setDiscardTarget(null)}
        onConfirm={() => {
          void confirmDiscard();
        }}
      >
        <p>
          Candidate <code>{discardTarget?.id ?? ''}</code> will be permanently dismissed and will
          not appear in the pending queue or in briefs again.
        </p>
      </ConfirmDialog>
    </>
  );
}
