import { useEffect, useRef, useState } from 'react';
import {
  BlockedOutcomePanel,
  InlineNotice,
  ViolationBanner,
} from '../components/ErrorPanel';
import type { InboxCard } from '../lib/envelopes';
import { isRevisePayload } from '../lib/envelopes';
import {
  buildReviseParams,
  initialReviseForm,
  type ReviseFormValues,
  type ReviseParams,
} from '../lib/forms';
import type { CallOutcome } from '../lib/results';

const FIELD_KEYS = [
  'title',
  'owner',
  'domain',
  'slug',
  'anchors',
  'body',
] as const;
type FieldKey = (typeof FIELD_KEYS)[number];

function fieldOfError(error: string): FieldKey | 'form' {
  if (error.startsWith('Title')) return 'title';
  if (error.startsWith('Owner')) return 'owner';
  if (error.startsWith('Domain') || error.startsWith('Invalid domain')) return 'domain';
  if (error.startsWith('Slug') || error.startsWith('Invalid page name')) return 'slug';
  if (
    error.startsWith('Invalid anchor') ||
    error.startsWith('A certified page requires')
  ) {
    return 'anchors';
  }
  if (error.startsWith('Text') || error.startsWith('Body')) return 'body';
  return 'form';
}

export function describeReviseOutcome(outcome: CallOutcome): string | null {
  if (outcome.kind !== 'ok') return null;
  if (isRevisePayload(outcome.payload)) {
    const commit =
      outcome.payload.certified_commit !== null
        ? ` at commit ${outcome.payload.certified_commit}`
        : '';
    return `Revised ${outcome.payload.page}: status ${outcome.payload.status}, state ${outcome.payload.state}${commit}.`;
  }
  return 'Action completed.';
}

// Minimal edit-and-certify editor: fields plus body, submits one revise call.
export function InboxEditor({
  card,
  pending = false,
  onSubmit,
  onCancel,
  onDone,
}: {
  card: InboxCard;
  pending?: boolean;
  onSubmit: (params: ReviseParams) => Promise<CallOutcome>;
  onCancel: () => void;
  onDone?: (outcome: CallOutcome) => void;
}) {
  const [values, setValues] = useState<ReviseFormValues>(() => initialReviseForm(card));
  const [showErrors, setShowErrors] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [outcome, setOutcome] = useState<CallOutcome | null>(null);
  const summaryRef = useRef<HTMLUListElement>(null);
  const proposal = card.kind !== 'page';
  const idPrefix = `revise-${card.kind}-${card.id}`;
  const built = buildReviseParams(card, values);
  const errorsByField = new Map<FieldKey | 'form', string[]>();
  for (const error of built.errors) {
    const key = fieldOfError(error);
    errorsByField.set(key, [...(errorsByField.get(key) ?? []), error]);
  }
  const fieldError = (field: FieldKey): string | undefined =>
    showErrors ? errorsByField.get(field)?.[0] : undefined;
  const busy = pending || submitting;

  useEffect(() => {
    if (showErrors && built.errors.length > 0) summaryRef.current?.focus();
  }, [showErrors, built.errors.length]);

  const update = (field: keyof ReviseFormValues, value: string | boolean) => {
    setValues((previous) => ({ ...previous, [field]: value }));
  };

  const submit = async () => {
    if (built.params === undefined) {
      setShowErrors(true);
      setOutcome(null);
      return;
    }
    setShowErrors(false);
    setSubmitting(true);
    setOutcome(null);
    const result = await onSubmit(built.params);
    setSubmitting(false);
    if (result.kind === 'ok') {
      onDone?.(result);
    } else {
      setOutcome(result);
    }
  };

  const inputProps = (field: FieldKey) => ({
    id: `${idPrefix}-${field}`,
    'aria-invalid': fieldError(field) !== undefined ? true : undefined,
    'aria-describedby':
      fieldError(field) !== undefined ? `${idPrefix}-${field}-error` : undefined,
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
    <section className="panel stack inbox-editor" aria-label="Edit and certify">
      <div className="panel__head">
        <div>
          <p className="eyebrow">Edit and certify</p>
          <h2>Edit and certify</h2>
          <p className="field__hint">
            <code>{card.id}</code> · one atomic onto revise call; nothing is written until you
            submit.
          </p>
        </div>
      </div>

      <form
        className="stack"
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        <div className="grid grid--two">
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
          <div className="field">
            <label className="field__label" htmlFor={`${idPrefix}-owner`}>
              Owner (role)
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
          {proposal && (
            <>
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
            </>
          )}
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
            Comma or space separated repo-relative paths with optional #symbol. A certified page
            requires at least one anchor.
          </span>
        </div>

        <div className="field">
          <label className="field__label" htmlFor={`${idPrefix}-body`}>
            {proposal ? 'Candidate text' : 'Page body'}
          </label>
          <textarea
            {...inputProps('body')}
            className="textarea inbox-editor__body"
            value={values.body}
            onChange={(event) => update('body', event.target.value)}
          />
          {renderFieldError('body')}
          <span className="field__hint">
            {proposal
              ? 'Replaces the normalized candidate text used in the Facts bullet (up to 1000 characters).'
              : 'Full replacement body, including the recommended section headings.'}
          </span>
        </div>

        <fieldset className="radio-group">
          <legend>Outcome</legend>
          <label className="radio-option">
            <input
              type="checkbox"
              checked={values.draft}
              onChange={(event) => update('draft', event.target.checked)}
            />
            Save as draft (do not certify)
          </label>
        </fieldset>

        {showErrors && built.errors.length > 0 && (
          <ul className="form-errors" role="alert" tabIndex={-1} ref={summaryRef}>
            {built.errors.map((error) => (
              <li key={error}>{error}</li>
            ))}
          </ul>
        )}

        <div className="row">
          <button type="submit" className="btn btn--primary" disabled={busy}>
            {busy
              ? 'Saving...'
              : values.draft
                ? 'Save as draft'
                : 'Certify and save'}
          </button>
          <button type="button" className="btn" onClick={onCancel} disabled={busy}>
            Cancel
          </button>
        </div>
      </form>

      {outcome !== null && outcome.kind === 'violation' && (
        <ViolationBanner
          title="Revise rejected by the CLI"
          message={outcome.message}
          stderr={outcome.stderr}
        />
      )}
      {outcome !== null && outcome.kind === 'blocked' && (
        <BlockedOutcomePanel outcome={outcome} />
      )}
      {outcome !== null && outcome.kind === 'ok' && onDone === undefined && (
        <InlineNotice tone="success" title="Revised">
          <p>{describeReviseOutcome(outcome) ?? 'Revised.'}</p>
        </InlineNotice>
      )}
    </section>
  );
}
