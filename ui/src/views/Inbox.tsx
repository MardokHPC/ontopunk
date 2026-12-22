import { useState, type ReactNode } from 'react';
import { useClient } from '../client';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { EmptyState } from '../components/EmptyState';
import {
  BlockedOutcomePanel,
  BlockingErrorPanel,
  InlineNotice,
  ViolationBanner,
} from '../components/ErrorPanel';
import { InboxCardView } from '../components/InboxCard';
import { LintFindings } from '../components/LintFindings';
import { LoadingState } from '../components/LoadingState';
import type {
  CheckPayload,
  InboxCard,
  InboxCounts,
  InboxPayload,
  ProposalCard,
} from '../lib/envelopes';
import {
  isCertifyPayload,
  isCheckPayload,
  isDiscardPayload,
  isInboxPayload,
  isLearnPayload,
} from '../lib/envelopes';
import { describeReason, pluralize } from '../lib/format';
import type { CallOutcome } from '../lib/results';
import { InboxEditor, describeReviseOutcome } from './InboxEditor';

export type InboxSection = 'proposals' | 'needs_review' | 'new_pages';

export const INBOX_SECTIONS: ReadonlyArray<{ value: InboxSection; label: string }> = [
  { value: 'proposals', label: 'Proposals' },
  { value: 'needs_review', label: 'Needs review' },
  { value: 'new_pages', label: 'New pages' },
];

export function sectionCount(counts: InboxCounts, section: InboxSection): number {
  return counts[section];
}

export function defaultInboxSection(counts: InboxCounts): InboxSection {
  if (counts.proposals > 0) return 'proposals';
  if (counts.needs_review > 0) return 'needs_review';
  return 'new_pages';
}

const SECTION_EMPTY: Record<InboxSection, { title: string; text: string }> = {
  proposals: {
    title: 'No proposals waiting',
    text: 'Agent notes (onto note) and learned snippets (onto learn) land here for a human decision.',
  },
  needs_review: {
    title: 'No certified pages need review',
    text: 'Certified pages become needs-review or stale when their anchored bytes change or an anchor disappears. Fresh pages do not appear in the inbox.',
  },
  new_pages: {
    title: 'No draft pages',
    text: 'Pages whose status is not certified wait here under New pages until a human certifies them.',
  },
};

function InfoRows({ info }: { info: CheckPayload['info'] }) {
  if (info.length === 0) {
    return <p className="field__hint">No informational freshness rows.</p>;
  }
  return (
    <ul className="lint-list" aria-label="Informational freshness rows">
      {info.map((row) => (
        <li key={`${row.page}-${row.rule}`} className="inbox-info-row">
          <code>{row.page}</code> · <strong>{row.rule}</strong> ·{' '}
          {row.reasons.map(describeReason).join('; ')}
        </li>
      ))}
    </ul>
  );
}

// Check summary for ontopunk.check/2: structural lint is the only failure; info never blocks.
export function CheckSummary({ outcome }: { outcome: CallOutcome }) {
  if (outcome.kind === 'blocked') {
    return <BlockedOutcomePanel outcome={outcome} />;
  }
  if (outcome.kind === 'violation') {
    const payload = isCheckPayload(outcome.payload) ? outcome.payload : null;
    return (
      <div className="stack stack--tight">
        <ViolationBanner
          title="Check found structural lint"
          message={outcome.message}
          stderr={outcome.stderr}
        />
        {payload !== null && (
          <>
            <LintFindings lint={payload.lint} title="Check lint findings" />
            <section className="panel" aria-label="Informational freshness">
              <h3>Informational freshness</h3>
              <p className="field__hint">
                Freshness states are informational and never block anything.
              </p>
              <InfoRows info={payload.info} />
            </section>
          </>
        )}
      </div>
    );
  }
  if (!isCheckPayload(outcome.payload)) {
    return (
      <BlockingErrorPanel
        title="Unexpected payload"
        message="The check call returned an envelope the app does not recognise."
      />
    );
  }
  const payload = outcome.payload;
  return (
    <div className="stack stack--tight">
      <InlineNotice
        tone={payload.ok ? 'success' : 'error'}
        title={payload.ok ? 'Check passed' : 'Check found structural lint'}
      >
        <p>
          Structural lint is clean. Freshness states are informational and never block a commit.
        </p>
      </InlineNotice>
      <LintFindings lint={payload.lint} title="Check lint findings" />
      <section className="panel" aria-label="Informational freshness">
        <div className="panel__head">
          <h3>Informational freshness ({payload.info.length})</h3>
        </div>
        <InfoRows info={payload.info} />
      </section>
    </div>
  );
}

export function InboxView({
  payload,
  section,
  onSectionChange,
  onCertify,
  onEdit,
  onDiscardRequest,
  onRefresh,
  refreshBusy = false,
  onRefreshSnippets,
  snippetsBusy = false,
  onRunCheck,
  checkBusy = false,
  checkOutcome = null,
  notice = null,
  busyId = null,
  editor = null,
}: {
  payload: InboxPayload;
  section?: InboxSection;
  onSectionChange?: (section: InboxSection) => void;
  onCertify?: (card: InboxCard) => void;
  onEdit?: (card: InboxCard) => void;
  onDiscardRequest?: (card: ProposalCard) => void;
  onRefresh?: () => void;
  refreshBusy?: boolean;
  onRefreshSnippets?: () => void;
  snippetsBusy?: boolean;
  onRunCheck?: () => void;
  checkBusy?: boolean;
  checkOutcome?: CallOutcome | null;
  notice?: { tone: 'success' | 'error'; text: string } | null;
  busyId?: string | null;
  editor?: ReactNode;
}) {
  const active = section ?? defaultInboxSection(payload.counts);
  const cards: InboxCard[] = payload.sections[active];
  const empty = SECTION_EMPTY[active];
  return (
    <div className="stack">
      <div className="view-header">
        <div>
          <p className="eyebrow">Ordered memory</p>
          <h1 className="view-title" tabIndex={-1}>
            Needs certification
          </h1>
          <p className="view-header__subtitle">
            {pluralize(payload.counts.total, 'item')} waiting for a human decision:{' '}
            {payload.counts.proposals} proposal
            {payload.counts.proposals === 1 ? '' : 's'}, {payload.counts.needs_review} certified page
            {payload.counts.needs_review === 1 ? '' : 's'} needing review, {payload.counts.new_pages}{' '}
            draft page{payload.counts.new_pages === 1 ? '' : 's'}.
          </p>
        </div>
        <div className="count-chips">
          <span className="chip">total: {payload.counts.total}</span>
          <span className="chip">proposals: {payload.counts.proposals}</span>
          <span className="chip">needs review: {payload.counts.needs_review}</span>
          <span className="chip">new pages: {payload.counts.new_pages}</span>
        </div>
      </div>

      <div className="actions-bar">
        <button
          type="button"
          className="btn btn--small"
          onClick={() => onRefresh?.()}
          disabled={refreshBusy}
        >
          {refreshBusy ? 'Refreshing...' : 'Refresh'}
        </button>
        <button
          type="button"
          className="btn btn--small"
          onClick={() => onRefreshSnippets?.()}
          disabled={snippetsBusy}
        >
          {snippetsBusy ? 'Refreshing snippets...' : 'Refresh snippets'}
        </button>
        <button
          type="button"
          className="btn btn--small"
          onClick={() => onRunCheck?.()}
          disabled={checkBusy}
        >
          {checkBusy ? 'Running check...' : 'Run check'}
        </button>
        <span className="field__hint">
          The agent proposes through the CLI or chat; certifying and editing stay human-only.
        </span>
      </div>

      {notice !== null && (
        <InlineNotice tone={notice.tone} title={notice.tone === 'success' ? 'Done' : 'Action failed'}>
          <p>{notice.text}</p>
        </InlineNotice>
      )}

      {editor}

      <LintFindings lint={payload.lint} title="Memory lint findings" />

      {checkOutcome !== null && (
        <section aria-label="Check summary" className="stack stack--tight">
          <CheckSummary outcome={checkOutcome} />
        </section>
      )}

      <div className="segmented" role="group" aria-label="Inbox categories">
        {INBOX_SECTIONS.map((tab) => (
          <button
            key={tab.value}
            type="button"
            className="segmented__btn"
            aria-pressed={active === tab.value}
            onClick={() => onSectionChange?.(tab.value)}
          >
            {tab.label} ({sectionCount(payload.counts, tab.value)})
          </button>
        ))}
      </div>

      <section className="stack" aria-label={`${active} cards`}>
        <h2>
          {INBOX_SECTIONS.find((tab) => tab.value === active)?.label ?? active} (
          {sectionCount(payload.counts, active)})
        </h2>
        {cards.length === 0 ? (
          <EmptyState title={empty.title}>{empty.text}</EmptyState>
        ) : (
          cards.map((card) => (
            <InboxCardView
              key={card.id}
              card={card}
              busy={busyId === card.id}
              onCertify={onCertify}
              onEdit={onEdit}
              onDiscard={onDiscardRequest}
            />
          ))
        )}
      </section>
    </div>
  );
}

function describeActionOutcome(outcome: CallOutcome): string | null {
  if (outcome.kind !== 'ok') return null;
  if (isCertifyPayload(outcome.payload)) {
    const verb =
      outcome.payload.action === 'created'
        ? 'Created'
        : outcome.payload.action === 'certified'
          ? 'Certified'
          : 'Demoted';
    const commit =
      outcome.payload.certified_commit !== null
        ? ` at commit ${outcome.payload.certified_commit}`
        : '';
    return `${verb} ${outcome.payload.page}: status ${outcome.payload.status}, state ${outcome.payload.state}${commit}.`;
  }
  if (isDiscardPayload(outcome.payload)) {
    return `Dismissed ${outcome.payload.kind} ${outcome.payload.id}${outcome.payload.newly_dismissed ? '' : ' (already dismissed)'}.`;
  }
  if (isLearnPayload(outcome.payload)) {
    const counts = outcome.payload.counts;
    return `Rebuilt ${counts.total} snippet${counts.total === 1 ? '' : 's'} (doc ${counts.doc}, comment ${counts.comment}, commit ${counts.commit}).`;
  }
  return describeReviseOutcome(outcome) ?? 'Action completed.';
}

function outcomeErrorText(outcome: CallOutcome): string | null {
  if (outcome.kind === 'violation') return outcome.message;
  if (outcome.kind === 'blocked') return `${outcome.title}: ${outcome.message}`;
  return null;
}

export function InboxScreen() {
  const client = useClient();
  const call = client.call;
  const [section, setSection] = useState<InboxSection | null>(null);
  const [notice, setNotice] = useState<{ tone: 'success' | 'error'; text: string } | null>(null);
  const [editorCard, setEditorCard] = useState<InboxCard | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [discardTarget, setDiscardTarget] = useState<ProposalCard | null>(null);
  const [discardPending, setDiscardPending] = useState(false);
  const [snippetsBusy, setSnippetsBusy] = useState(false);
  const [checkBusy, setCheckBusy] = useState(false);
  const [checkOutcome, setCheckOutcome] = useState<CallOutcome | null>(null);

  const inboxOutcome = client.inboxOutcome;

  const handleCertify = async (card: InboxCard) => {
    setNotice(null);
    setBusyId(card.id);
    let outcome: CallOutcome;
    if (card.kind === 'page') {
      const params: Record<string, unknown> = { page_id: card.id };
      if (card.defaults.owner !== null) params.owner = card.defaults.owner;
      outcome = await call('certify_page', params);
    } else {
      const defaults = card.defaults;
      if (!defaults.ready || defaults.owner === null || defaults.domain === null) {
        setBusyId(null);
        return;
      }
      const params: Record<string, unknown> = {
        candidate_id: card.id,
        owner: defaults.owner,
        domain: defaults.domain,
        page: defaults.slug,
        anchors: defaults.anchors,
      };
      if (defaults.title !== null) params.title = defaults.title;
      outcome = await call('certify_candidate', params);
    }
    setBusyId(null);
    const text = describeActionOutcome(outcome);
    if (text !== null) {
      setNotice({ tone: 'success', text });
      client.refresh();
    } else {
      setNotice({ tone: 'error', text: outcomeErrorText(outcome) ?? 'Action failed.' });
    }
  };

  const confirmDiscard = async () => {
    if (discardTarget === null) return;
    setDiscardPending(true);
    const outcome = await call('discard', { candidate_id: discardTarget.id });
    setDiscardPending(false);
    setDiscardTarget(null);
    const text = describeActionOutcome(outcome);
    if (text !== null) {
      setNotice({ tone: 'success', text });
      client.refresh();
    } else {
      setNotice({ tone: 'error', text: outcomeErrorText(outcome) ?? 'Discard failed.' });
    }
  };

  const refreshSnippets = async () => {
    setNotice(null);
    setSnippetsBusy(true);
    const outcome = await call('learn', {});
    setSnippetsBusy(false);
    const text = describeActionOutcome(outcome);
    if (text !== null) {
      setNotice({ tone: 'success', text });
      client.refresh();
    } else {
      setNotice({ tone: 'error', text: outcomeErrorText(outcome) ?? 'Refresh snippets failed.' });
    }
  };

  const runCheck = async () => {
    setCheckBusy(true);
    const outcome = await call('check', {});
    setCheckBusy(false);
    setCheckOutcome(outcome);
  };

  if (inboxOutcome === null) {
    return <LoadingState label="Running onto inbox..." />;
  }
  if (inboxOutcome.kind === 'blocked') {
    return <BlockedOutcomePanel outcome={inboxOutcome} onRetry={client.refresh} />;
  }
  if (inboxOutcome.kind === 'violation') {
    return (
      <ViolationBanner
        title="Inbox failed"
        message={inboxOutcome.message}
        stderr={inboxOutcome.stderr}
      />
    );
  }
  if (!isInboxPayload(inboxOutcome.payload)) {
    return (
      <BlockingErrorPanel
        title="Unexpected payload"
        message="The inbox call returned an envelope the app does not recognise."
      />
    );
  }
  const payload = inboxOutcome.payload;
  return (
    <>
      <InboxView
        payload={payload}
        section={section ?? undefined}
        onSectionChange={setSection}
        onCertify={(card) => {
          void handleCertify(card);
        }}
        onEdit={(card) => {
          setNotice(null);
          setEditorCard(card);
        }}
        onDiscardRequest={setDiscardTarget}
        onRefresh={client.refresh}
        refreshBusy={client.inboxLoading}
        onRefreshSnippets={() => {
          void refreshSnippets();
        }}
        snippetsBusy={snippetsBusy}
        onRunCheck={() => {
          void runCheck();
        }}
        checkBusy={checkBusy}
        checkOutcome={checkOutcome}
        notice={notice}
        busyId={busyId}
        editor={
          editorCard === null ? null : (
            <InboxEditor
              key={`${editorCard.kind}-${editorCard.id}`}
              card={editorCard}
              onSubmit={(params) => call('revise', { ...params })}
              onCancel={() => setEditorCard(null)}
              onDone={(outcome) => {
                setEditorCard(null);
                const text = describeActionOutcome(outcome) ?? 'Revised.';
                setNotice({ tone: 'success', text });
                client.refresh();
              }}
            />
          )
        }
      />
      <ConfirmDialog
        open={discardTarget !== null}
        title="Discard proposal?"
        confirmLabel="Discard proposal"
        tone="danger"
        pending={discardPending}
        onCancel={() => setDiscardTarget(null)}
        onConfirm={() => {
          void confirmDiscard();
        }}
      >
        <p>
          Proposal <code>{discardTarget?.id ?? ''}</code> will be dismissed and removed from the
          inbox and future briefs. Discard applies to proposals only; pages are never deleted.
        </p>
      </ConfirmDialog>
    </>
  );
}
