import { useEffect, useRef, useState } from 'react';
import { useClient } from '../client';
import { CopyButton } from '../components/CopyButton';
import { EmptyState } from '../components/EmptyState';
import {
  BlockedOutcomePanel,
  InlineNotice,
  ViolationBanner,
} from '../components/ErrorPanel';
import { LoadingState } from '../components/LoadingState';
import { KindChip, MonoChip, StateBadge, UnverifiedChip } from '../components/StateBadge';
import type { BriefPayload } from '../lib/envelopes';
import { isBriefPayload, isErrorPayload } from '../lib/envelopes';
import { formatComponents, formatTier, pluralize } from '../lib/format';
import { buildBriefParams, type BriefFormValues } from '../lib/forms';
import type { CallOutcome } from '../lib/results';

// Pure brief view: summary, copyable markdown/JSON, items table, omitted list.
export function BriefView({ payload }: { payload: BriefPayload }) {
  const [tab, setTab] = useState<'markdown' | 'json'>('markdown');
  const counts = payload.counts;
  const shown = tab === 'markdown' ? payload.markdown : JSON.stringify(payload, null, 2);
  return (
    <div className="stack" aria-label="Brief result">
      <section className="panel" aria-label="Brief summary">
        <div className="panel__head">
          <div>
            <p className="eyebrow">Preview · not recorded</p>
            <h2>Brief preview</h2>
          </div>
          <div className="row">
            <CopyButton text={payload.markdown} label="Copy Markdown" copiedLabel="Copied" />
          </div>
        </div>
        <dl className="meta-grid">
          <div>
            <dt>Task</dt>
            <dd>{payload.task ?? '(none)'}</dd>
          </div>
          <div>
            <dt>Domain</dt>
            <dd>{payload.domain ?? 'all domains'}</dd>
          </div>
          <div>
            <dt>Max chars</dt>
            <dd>{payload.max_chars}</dd>
          </div>
          <div>
            <dt>Memory in scope</dt>
            <dd>
              {pluralize(counts.pages, 'page')} ({counts.certified} certified, {counts.draft} draft,{' '}
              {counts.needs_review} needs-review, {counts.stale} stale), {counts.candidates} pending
              candidate{counts.candidates === 1 ? '' : 's'}
            </dd>
          </div>
        </dl>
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

      {payload.lint_errors > 0 && (
        <InlineNotice tone="error" title={`Memory has ${payload.lint_errors} lint error${payload.lint_errors === 1 ? '' : 's'}`}>
          <p>
            Run <code>onto check</code> and fix memory before relying on this brief or recording
            usage.
          </p>
        </InlineNotice>
      )}

      <section className="panel" aria-label="Brief output">
        <div className="panel__head">
          <div>
            <p className="eyebrow">Terminal output</p>
            <h2>Brief {tab === 'markdown' ? 'Markdown' : 'JSON'}</h2>
          </div>
          <span className="chip">{shown.length} chars</span>
        </div>
        <div className="brief-tabs" role="group" aria-label="Output format">
          <button
            type="button"
            className="brief-tab"
            aria-pressed={tab === 'markdown'}
            onClick={() => setTab('markdown')}
          >
            Markdown
          </button>
          <button
            type="button"
            className="brief-tab"
            aria-pressed={tab === 'json'}
            onClick={() => setTab('json')}
          >
            JSON
          </button>
        </div>
        <pre className="brief-output">{shown}</pre>
      </section>

      <section className="panel" aria-label="Included items">
        <div className="panel__head">
          <div>
            <p className="eyebrow">Included</p>
            <h2>Included items ({payload.items.length})</h2>
          </div>
        </div>
        {payload.items.length === 0 ? (
          <EmptyState title="No items included">
            Nothing matched the task or the budget left no room for any page or candidate.
          </EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="reg">
              <thead>
                <tr>
                  <th scope="col">Id</th>
                  <th scope="col">Kind</th>
                  <th scope="col">Status / State</th>
                  <th scope="col">Tier</th>
                  <th scope="col">Score</th>
                  <th scope="col">Components</th>
                  <th scope="col">Unverified</th>
                  <th scope="col">Truncated</th>
                  <th scope="col">Citations</th>
                </tr>
              </thead>
              <tbody>
                {payload.items.map((item) => (
                  <tr key={`${item.kind}-${item.id}`}>
                    <td>
                      <strong>{item.title}</strong>
                      <div className="cell-mono cell-muted">{item.id}</div>
                    </td>
                    <td>
                      <KindChip kind={item.kind} />
                    </td>
                    <td>
                      <div className="count-chips">
                        <MonoChip>{item.status ?? '—'}</MonoChip>
                        <StateBadge state={item.state} />
                      </div>
                    </td>
                    <td>{formatTier(item.tier)}</td>
                    <td className="cell-mono">{item.score}</td>
                    <td className="component-chips">{formatComponents(item.components)}</td>
                    <td>{item.unverified ? <UnverifiedChip /> : 'no'}</td>
                    <td>{item.truncated ? 'yes' : 'no'}</td>
                    <td className="cell-mono cell-muted">
                      {item.citations.length === 0 ? '—' : `${item.citations.length} · ${item.citations[0]}`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="panel" aria-label="Omitted items">
        <div className="panel__head">
          <div>
            <p className="eyebrow">Over budget</p>
            <h2>Omitted (budget) ({payload.omitted.length})</h2>
          </div>
        </div>
        {payload.omitted.length === 0 ? (
          <p className="field__hint">(none)</p>
        ) : (
          <ul>
            {payload.omitted.map((item) => (
              <li key={item.id}>
                <code>{item.id}</code> — {item.reason}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function OutcomeBlock({ outcome }: { outcome: CallOutcome }) {
  if (outcome.kind === 'ok') return null;
  if (outcome.kind === 'blocked') return <BlockedOutcomePanel outcome={outcome} />;
  if (isErrorPayload(outcome.payload)) {
    return (
      <ViolationBanner
        title="Brief rejected by the CLI"
        message={outcome.payload.message}
        stderr={outcome.stderr}
      />
    );
  }
  return (
    <ViolationBanner
      eyebrow="Lint errors"
      title="Memory has lint errors"
      message={outcome.message}
      stderr={outcome.stderr}
    />
  );
}

// Text summary of the brief lint errors (used by tests and views).
export function briefLintSummary(payload: BriefPayload): string {
  if (payload.lint_errors === 0) return 'No lint errors';
  return `${pluralize(payload.lint_errors, 'lint error')} in memory`;
}

export function BriefScreen() {
  const client = useClient();
  const call = client.call;
  const [values, setValues] = useState<BriefFormValues>({
    task: '',
    domain: '',
    maxChars: '6000',
  });
  const [errors, setErrors] = useState<string[]>([]);
  const [previewOutcome, setPreviewOutcome] = useState<CallOutcome | null>(null);
  const [previewSignature, setPreviewSignature] = useState<string | null>(null);
  const [markOutcome, setMarkOutcome] = useState<CallOutcome | null>(null);
  const [pending, setPending] = useState<'preview' | 'mark' | null>(null);
  const summaryRef = useRef<HTMLUListElement>(null);
  const domains = client.review?.domains.map((domain) => domain.name) ?? [];

  const built = buildBriefParams(values);
  const signature = built.params === undefined ? null : JSON.stringify(built.params);

  useEffect(() => {
    if (errors.length > 0) summaryRef.current?.focus();
  }, [errors]);

  const update = (field: keyof BriefFormValues, value: string) => {
    setValues((previous) => ({ ...previous, [field]: value }));
  };

  const runPreview = async () => {
    if (built.params === undefined) {
      setErrors(built.errors);
      return;
    }
    setErrors([]);
    setPending('preview');
    const outcome = await call('brief_preview', { ...built.params });
    setPreviewOutcome(outcome);
    if (
      (outcome.kind === 'ok' || outcome.kind === 'violation') &&
      isBriefPayload(outcome.payload)
    ) {
      setPreviewSignature(signature);
    } else {
      setPreviewSignature(null);
    }
    setPending(null);
  };

  const runMarkUsed = async () => {
    if (built.params === undefined) {
      setErrors(built.errors);
      return;
    }
    if (built.errors.length > 0) {
      setErrors(built.errors);
      return;
    }
    setErrors([]);
    setPending('mark');
    const outcome = await call('brief_mark_used', { ...built.params });
    setMarkOutcome(outcome);
    setPending(null);
    if (outcome.kind === 'ok') client.refresh();
  };

  const previewPayload =
    previewOutcome !== null &&
    (previewOutcome.kind === 'ok' || previewOutcome.kind === 'violation') &&
    isBriefPayload(previewOutcome.payload)
      ? previewOutcome.payload
      : null;

  const markBlockedReason =
    previewPayload === null
      ? 'Run Preview for these inputs first.'
      : previewSignature !== signature
        ? 'Inputs changed: preview again before marking used.'
        : previewPayload.lint_errors > 0
          ? 'Fix lint errors before recording usage.'
          : null;

  return (
    <div className="stack">
      <div className="view-header">
        <div>
          <p className="eyebrow">Cited memory</p>
          <h1 className="view-title" tabIndex={-1}>
            Brief builder
          </h1>
          <p className="view-header__subtitle">
            Preview calls onto brief --no-usage and never records usage. Mark used calls onto brief
            and records the included items in .onto/usage.json.
          </p>
        </div>
      </div>

      <form
        className="panel stack"
        aria-label="Brief form"
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          void runPreview();
        }}
      >
        <p className="eyebrow">Inputs</p>
        <div className="grid grid--two">
          <div className="field">
            <label className="field__label" htmlFor="brief-task">
              Task (optional)
            </label>
            <textarea
              id="brief-task"
              className="textarea"
              value={values.task}
              onChange={(event) => update('task', event.target.value)}
              placeholder="refund posting idempotency"
              aria-invalid={errors.some((error) => error.startsWith('Task')) ? true : undefined}
            />
            {errors
              .filter((error) => error.startsWith('Task'))
              .map((error) => (
                <span key={error} className="field__error">
                  {error}
                </span>
              ))}
            <span className="field__hint">
              Ranking text; leave empty to include every page in scope up to the budget.
            </span>
          </div>
          <div className="field">
            <label className="field__label" htmlFor="brief-domain">
              Domain
            </label>
            <select
              id="brief-domain"
              className="select"
              value={values.domain}
              onChange={(event) => update('domain', event.target.value)}
            >
              <option value="">All domains</option>
              {domains.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
            {errors
              .filter((error) => error.startsWith('Invalid domain'))
              .map((error) => (
                <span key={error} className="field__error">
                  {error}
                </span>
              ))}
            <span className="field__hint">Restrict pages and candidates to one domain.</span>
          </div>
          <div className="field">
            <label className="field__label" htmlFor="brief-max-chars">
              Max chars
            </label>
            <input
              id="brief-max-chars"
              className="input input--narrow"
              type="number"
              min={1}
              max={1000000}
              step={1}
              value={values.maxChars}
              onChange={(event) => update('maxChars', event.target.value)}
              aria-invalid={errors.some((error) => error.startsWith('Max chars')) ? true : undefined}
            />
            {errors
              .filter((error) => error.startsWith('Max chars'))
              .map((error) => (
                <span key={error} className="field__error">
                  {error}
                </span>
              ))}
            <span className="field__hint">Markdown budget in characters, positive integer (default 6000).</span>
          </div>
        </div>

        {errors.length > 0 && (
          <ul className="form-errors" role="alert" tabIndex={-1} ref={summaryRef}>
            {errors.map((error) => (
              <li key={error}>{error}</li>
            ))}
          </ul>
        )}

        <div className="row">
          <button type="button" className="btn btn--primary" disabled={pending !== null} onClick={() => void runPreview()}>
            {pending === 'preview' ? 'Building preview...' : 'Preview brief'}
          </button>
          <button
            type="button"
            className="btn"
            disabled={pending !== null || markBlockedReason !== null}
            onClick={() => void runMarkUsed()}
            aria-describedby="brief-mark-hint"
          >
            {pending === 'mark' ? 'Recording usage...' : 'Mark used'}
          </button>
          <span className="field__hint" id="brief-mark-hint">
            {markBlockedReason ?? 'Records usage for the previewed inputs.'}
          </span>
        </div>
      </form>

      {pending === 'preview' && <LoadingState label="Running onto brief --no-usage..." />}
      {pending === 'mark' && <LoadingState label="Running onto brief..." />}

      {markOutcome !== null && markOutcome.kind === 'ok' && isBriefPayload(markOutcome.payload) && (
        <InlineNotice tone="success" title="Usage recorded">
          <p>
            Usage recorded for {markOutcome.payload.items.length} included item
            {markOutcome.payload.items.length === 1 ? '' : 's'} in .onto/usage.json
            {markOutcome.payload.warnings.length > 0
              ? ` (warnings: ${markOutcome.payload.warnings.join('; ')})`
              : ''}
            .
          </p>
        </InlineNotice>
      )}
      {markOutcome !== null && markOutcome.kind !== 'ok' && <OutcomeBlock outcome={markOutcome} />}

      {previewOutcome === null ? (
        <EmptyState title="No preview yet">
          Set a task (or leave it empty), choose a domain and max chars, then Preview brief.
          Previewing never records usage; use Mark used only when the brief is actually used.
        </EmptyState>
      ) : (
        <>
          <OutcomeBlock outcome={previewOutcome} />
          {previewPayload !== null && <BriefView payload={previewPayload} />}
        </>
      )}
    </div>
  );
}
