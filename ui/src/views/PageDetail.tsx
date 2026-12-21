import { useState } from 'react';
import { useClient, useOutcome } from '../client';
import { AnchorPanel } from '../components/AnchorPanel';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { CopyButton } from '../components/CopyButton';
import { EmptyState } from '../components/EmptyState';
import {
  BlockedOutcomePanel,
  BlockingErrorPanel,
  InlineNotice,
  ViolationBanner,
} from '../components/ErrorPanel';
import { LintFindings } from '../components/LintFindings';
import { LoadingState } from '../components/LoadingState';
import { StateBadge, StatusChip } from '../components/StateBadge';
import type { PagePayload, PageSection } from '../lib/envelopes';
import { isCertifyPayload, isFeedbackPayload, isPagePayload } from '../lib/envelopes';
import { describeReason } from '../lib/format';
import type { CallOutcome } from '../lib/results';
import { routeHref } from '../routes';

export type PageAction = 'certify' | 'demote' | 'helpful' | 'unhelpful';

const CANONICAL_SECTIONS = ['Facts', 'Decisions', 'Invariants and traps', 'Open questions'] as const;

export interface SectionBlock {
  name: string | null;
  heading: string;
  section: PageSection | null;
}

// Sections in payload order (preamble included) plus explicit missing canonical ones.
export function sectionBlocks(payload: PagePayload): SectionBlock[] {
  const blocks: SectionBlock[] = payload.sections.map((section) => ({
    name: section.name,
    heading: section.heading ?? (section.name === null ? 'Preamble' : `## ${section.name}`),
    section,
  }));
  const present = new Set(payload.sections.map((section) => section.name));
  for (const name of CANONICAL_SECTIONS) {
    if (!present.has(name)) {
      blocks.push({ name, heading: `## ${name}`, section: null });
    }
  }
  return blocks;
}

export function describeActionOutcome(outcome: CallOutcome): string | null {
  if (outcome.kind !== 'ok') return null;
  const payload = outcome.payload;
  if (isCertifyPayload(payload)) {
    const verb =
      payload.action === 'created'
        ? 'Created'
        : payload.action === 'certified'
          ? 'Re-certified'
          : 'Demoted';
    const commit = payload.certified_commit !== null ? ` at commit ${payload.certified_commit}` : '';
    return `${verb} ${payload.page}: status ${payload.status}, state ${payload.state}${commit}.`;
  }
  if (isFeedbackPayload(payload)) {
    const warning = payload.warning !== null ? ` Warning: ${payload.warning}` : '';
    const written = payload.written ? '' : ' Usage was not written.';
    return `Recorded ${payload.kind} feedback for ${payload.target} (helpful ${payload.counters.helpful}, unhelpful ${payload.counters.unhelpful}, included ${payload.counters.included}).${written}${warning}`;
  }
  return 'Action completed.';
}

function ActionOutcome({ outcome }: { outcome: CallOutcome }) {
  if (outcome.kind === 'ok') {
    const text = describeActionOutcome(outcome);
    return text === null ? null : <InlineNotice tone="success" title="Recorded">{text}</InlineNotice>;
  }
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

// Pure page detail view: metadata, cited sections, anchor panel, actions.
export function PageDetailView({
  payload,
  pendingAction = null,
  actionOutcome = null,
  onAction,
}: {
  payload: PagePayload;
  pendingAction?: PageAction | null;
  actionOutcome?: CallOutcome | null;
  onAction?: (action: PageAction) => void;
}) {
  const header = payload.header;
  const busy = pendingAction !== null;
  const trigger = (action: PageAction) => () => {
    if (onAction) onAction(action);
  };
  return (
    <div className="stack">
      <nav className="breadcrumb" aria-label="Breadcrumb">
        <a href={routeHref({ name: 'pages' })}>Pages &amp; domains</a> /{' '}
        <a href={routeHref({ name: 'pages', domain: payload.domain })}>{payload.domain}</a> /{' '}
        <span aria-current="page">{payload.id}</span>
      </nav>

      <div className="view-header">
        <div>
          <p className="eyebrow">Page</p>
          <h1 className="view-title" tabIndex={-1}>
            {header.title ?? payload.id}
          </h1>
          <p className="view-header__subtitle">
            <code>{payload.id}</code> · <code>{payload.path}</code>
          </p>
        </div>
        <StateBadge state={payload.state} />
      </div>

      {payload.reasons.length > 0 && (
        <section className="callout callout--warning" aria-label="Page state reasons">
          <p className="eyebrow">Why this page is {payload.state}</p>
          <ul className="reasons">
            {payload.reasons.map((reason) => (
              <li key={reason} title={reason}>
                {describeReason(reason)}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="panel" aria-label="Page actions">
        <div className="panel__head">
          <p className="eyebrow">Actions</p>
        </div>
        <div className="actions-bar">
          <button
            type="button"
            className="btn btn--primary"
            disabled={busy}
            onClick={trigger('certify')}
          >
            {pendingAction === 'certify' ? 'Re-certifying...' : 'Re-certify'}
          </button>
          <button
            type="button"
            className="btn btn--danger"
            disabled={busy || payload.state === 'draft'}
            onClick={trigger('demote')}
            title={payload.state === 'draft' ? 'The page is already a draft.' : undefined}
          >
            {pendingAction === 'demote' ? 'Demoting...' : 'Demote to draft'}
          </button>
          <span className="field__hint">Feedback:</span>
          <button type="button" className="btn" disabled={busy} onClick={trigger('helpful')}>
            Helpful
          </button>
          <button type="button" className="btn" disabled={busy} onClick={trigger('unhelpful')}>
            Unhelpful
          </button>
        </div>
        <p className="field__hint">
          Re-certify stamps fresh anchor and body hashes. Demote removes certification so the page
          becomes a draft and no longer blocks the commit gate. Feedback is stored in
          .onto/usage.json.
        </p>
      </section>

      {actionOutcome !== null && <ActionOutcome outcome={actionOutcome} />}

      <section className="panel" aria-label="Header metadata">
        <div className="panel__head">
          <p className="eyebrow">Header</p>
        </div>
        <dl className="meta-grid">
          <div>
            <dt>Page id</dt>
            <dd>
              <code>{payload.id}</code>
            </dd>
          </div>
          <div>
            <dt>Path</dt>
            <dd>
              <code>{payload.path}</code>
            </dd>
          </div>
          <div>
            <dt>Owner</dt>
            <dd>{header.owner ?? 'not set'}</dd>
          </div>
          <div>
            <dt>Status</dt>
            <dd>
              <StatusChip status={header.status} />
            </dd>
          </div>
          <div>
            <dt>Anchors (header)</dt>
            <dd>{header.anchors.length > 0 ? header.anchors.join(', ') : 'none'}</dd>
          </div>
          <div>
            <dt>Sources</dt>
            <dd>{header.sources.length > 0 ? header.sources.join(', ') : 'none'}</dd>
          </div>
          <div>
            <dt>Certified body</dt>
            <dd>
              <code>{header.certified_body ?? 'not stamped'}</code>
            </dd>
          </div>
          <div>
            <dt>Certified commit</dt>
            <dd>
              <code>{header.certified_commit ?? 'not stamped'}</code>
            </dd>
          </div>
        </dl>
        {header.certified_anchors.length > 0 && (
          <details className="details-list">
            <summary>Certified anchor stamps ({header.certified_anchors.length})</summary>
            <ul>
              {header.certified_anchors.map((stamp) => (
                <li key={stamp}>
                  <code>{stamp}</code>
                </li>
              ))}
            </ul>
          </details>
        )}
      </section>

      <LintFindings lint={payload.lint} title="Page lint findings" />

      <section className="panel" aria-label="Page sections">
        <div className="panel__head">
          <p className="eyebrow">Body</p>
          <h2>Sections</h2>
        </div>
        <div className="stack stack--tight">
          {sectionBlocks(payload).map((block) => (
            <section
              key={block.name ?? 'preamble'}
              className="section-block"
              aria-label={block.name ?? 'Preamble'}
            >
              <h3 className="section-block__heading">{block.heading}</h3>
              {block.section === null ? (
                <EmptyState title={`No ${block.name ?? 'preamble'} section in this page`}>
                  Certified pages carry Facts, Decisions, Invariants and traps, and Open questions.
                </EmptyState>
              ) : block.section.lines.length === 0 ? (
                <p className="field__hint">This section has no text lines.</p>
              ) : (
                block.section.lines.map((line) => {
                  const citation = `${payload.path}:${line.line}`;
                  return (
                    <div key={line.line} className="page-line">
                      <CopyButton
                        text={citation}
                        label={citation}
                        copiedLabel="copied"
                        className="citation-btn"
                        ariaLabel={`Copy citation ${citation}`}
                      />
                      <span>{line.text}</span>
                    </div>
                  );
                })
              )}
            </section>
          ))}
        </div>
      </section>

      <section className="panel" aria-label="Anchors">
        <div className="panel__head">
          <div>
            <p className="eyebrow">Code anchors</p>
            <h2>Anchors</h2>
          </div>
          <span className="chip">{payload.anchors.length}</span>
        </div>
        <AnchorPanel anchors={payload.anchors} pagePath={payload.path} />
      </section>

      <p className="footer-note">
        Pages are edited in your editor and re-certified here or with onto certify. The app never
        edits prose and never deletes pages.
      </p>
    </div>
  );
}

export function PageDetailScreen({ pageId }: { pageId: string }) {
  const client = useClient();
  const call = client.call;
  const state = useOutcome(() => call('page', { page_id: pageId }), [client.refreshKey, pageId]);
  const [pendingAction, setPendingAction] = useState<PageAction | null>(null);
  const [actionOutcome, setActionOutcome] = useState<CallOutcome | null>(null);
  const [confirmDemote, setConfirmDemote] = useState(false);

  const execute = async (action: PageAction) => {
    setPendingAction(action);
    setActionOutcome(null);
    let outcome: CallOutcome;
    if (action === 'certify') {
      outcome = await call('certify_page', { page_id: pageId });
    } else if (action === 'demote') {
      outcome = await call('demote_page', { page_id: pageId });
    } else {
      outcome = await call('feedback', { target: pageId, kind: action });
    }
    setPendingAction(null);
    setActionOutcome(outcome);
    if (outcome.kind === 'ok') {
      state.reload();
      client.refresh();
    }
  };

  const handleAction = (action: PageAction) => {
    if (action === 'demote') {
      setConfirmDemote(true);
      return;
    }
    void execute(action);
  };

  if (state.outcome === null) {
    return <LoadingState label="Running onto page..." />;
  }
  if (state.outcome.kind === 'blocked') {
    return <BlockedOutcomePanel outcome={state.outcome} onRetry={state.reload} />;
  }
  if (state.outcome.kind === 'violation') {
    return (
      <ViolationBanner
        title="Page failed"
        message={state.outcome.message}
        stderr={state.outcome.stderr}
      />
    );
  }
  if (!isPagePayload(state.outcome.payload)) {
    return (
      <BlockingErrorPanel
        title="Unexpected payload"
        message="The page call returned an envelope the app does not recognise."
      />
    );
  }
  const payload = state.outcome.payload;
  return (
    <>
      <PageDetailView
        payload={payload}
        pendingAction={pendingAction}
        actionOutcome={actionOutcome}
        onAction={handleAction}
      />
      <ConfirmDialog
        open={confirmDemote}
        title="Demote page to draft?"
        confirmLabel="Demote to draft"
        tone="danger"
        pending={pendingAction === 'demote'}
        onCancel={() => setConfirmDemote(false)}
        onConfirm={() => {
          setConfirmDemote(false);
          void execute('demote');
        }}
      >
        <p>
          Demoting <code>{payload.id}</code> removes <code>certified_anchors</code>,{' '}
          <code>certified_body</code> and <code>certified_commit</code>. The page becomes a draft and
          the commit gate stops protecting its anchors until it is re-certified.
        </p>
      </ConfirmDialog>
    </>
  );
}
