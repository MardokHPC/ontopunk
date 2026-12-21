import type { ReactNode } from 'react';
import type { CallOutcome } from '../lib/results';
import { CHECK_CLI_HINT } from '../lib/results';

export function SetupLink() {
  return (
    <a className="btn" href="#/setup">
      Open Setup
    </a>
  );
}

// Blocking panel: exit 2, spawn failure, non-JSON output or missing envelope.
export function BlockingErrorPanel({
  title,
  message,
  stderr,
  hint = CHECK_CLI_HINT,
  eyebrow = 'Cannot judge',
  onRetry,
  children,
}: {
  title: string;
  message: string;
  stderr?: string;
  hint?: string | null;
  eyebrow?: string;
  onRetry?: () => void;
  children?: ReactNode;
}) {
  const detail = (stderr ?? '').trim();
  return (
    <section className="blocking-panel" role="alert">
      <p className="eyebrow eyebrow--red">{eyebrow}</p>
      <h2 className="blocking-panel__title">{title}</h2>
      <p className="blocking-panel__message">{message}</p>
      {detail.length > 0 && <pre className="terminal terminal--nowrap terminal--scroll">{detail}</pre>}
      {hint !== null && hint.length > 0 && (
        <div>
          <p className="terminal__title">Check the CLI</p>
          <p className="blocking-panel__hint">{hint}</p>
        </div>
      )}
      <div className="blocking-panel__actions">
        {onRetry && (
          <button type="button" className="btn btn--primary" onClick={onRetry}>
            Try again
          </button>
        )}
        <SetupLink />
        {children}
      </div>
    </section>
  );
}

export function BlockedOutcomePanel({
  outcome,
  onRetry,
  children,
}: {
  outcome: Extract<CallOutcome, { kind: 'blocked' }>;
  onRetry?: () => void;
  children?: ReactNode;
}) {
  const eyebrow =
    outcome.exitCode === 2 ? 'Cannot judge' : outcome.exitCode === null ? 'CLI unavailable' : 'CLI error';
  return (
    <BlockingErrorPanel
      eyebrow={eyebrow}
      title={outcome.title}
      message={outcome.message}
      stderr={outcome.stderr}
      hint={outcome.hint}
      onRetry={onRetry}
    >
      {children}
    </BlockingErrorPanel>
  );
}

// Validation or gate error (exit 1): inline callout, never silently retried.
export function ViolationBanner({
  message,
  stderr,
  title = 'Validation problem',
  eyebrow = 'Not accepted',
  children,
}: {
  message: string;
  stderr?: string;
  title?: string;
  eyebrow?: string;
  children?: ReactNode;
}) {
  const detail = (stderr ?? '').trim();
  return (
    <section className="callout callout--error" role="alert">
      <p className="eyebrow eyebrow--red">{eyebrow}</p>
      <p className="callout__title">{title}</p>
      <p>{message}</p>
      {detail.length > 0 && detail !== message.trim() && (
        <pre className="terminal terminal--nowrap">{detail}</pre>
      )}
      {children}
    </section>
  );
}

export function InlineNotice({
  tone,
  title,
  children,
}: {
  tone: 'success' | 'error' | 'warning' | 'info';
  title?: string;
  children?: ReactNode;
}) {
  const eyebrowByTone: Record<typeof tone, string> = {
    success: 'Done',
    error: 'Error',
    warning: 'Warning',
    info: 'Note',
  };
  return (
    <section className={`callout callout--${tone}`} role={tone === 'error' ? 'alert' : 'status'}>
      <p className={`eyebrow${tone === 'error' ? ' eyebrow--red' : ''}`}>{eyebrowByTone[tone]}</p>
      {title && <p className="callout__title">{title}</p>}
      {children}
    </section>
  );
}
