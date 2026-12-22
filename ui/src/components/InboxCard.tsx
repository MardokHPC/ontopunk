import type { InboxAnchor, InboxCard, InboxDiff, ProposalCard } from '../lib/envelopes';
import { describeReason } from '../lib/format';
import { DiffLines } from './AnchorPanel';
import { KindChip, MonoChip, StateBadge, StatusChip, UnverifiedChip } from './StateBadge';

function DiffEntry({ view }: { view: InboxDiff }) {
  if (view.kind === 'diff' && view.text !== null) {
    return (
      <div className="inbox-diff">
        <p className="terminal__title">Git view · diff HEAD -- {view.path}</p>
        <DiffLines text={view.text} />
      </div>
    );
  }
  if (view.kind === 'commit' && view.text !== null) {
    return (
      <div className="inbox-diff">
        <p className="terminal__title">Last commit · {view.path}</p>
        <code>{view.text}</code>
      </div>
    );
  }
  return (
    <p className="field__hint">No working diff and no commit found for {view.path}.</p>
  );
}

function AnchorsBlock({ card }: { card: InboxCard }) {
  if (card.kind === 'page') {
    const anchors: InboxAnchor[] = card.anchors;
    if (anchors.length === 0) {
      return <p className="field__hint">No anchors on this page.</p>;
    }
    return (
      <ul className="inbox-anchors">
        {anchors.map((anchor) => (
          <li key={anchor.text} className="inbox-anchors__item">
            <code className={anchor.exists ? undefined : 'anchor-card__missing-path'}>
              {anchor.text}
            </code>
            <StateBadge state={anchor.state} />
            {!anchor.exists && <span className="field__hint">file not in working tree</span>}
            {anchor.reasons.length > 0 && (
              <span className="field__hint">{anchor.reasons.map(describeReason).join('; ')}</span>
            )}
          </li>
        ))}
      </ul>
    );
  }
  if (card.anchors.length === 0) {
    return <p className="field__hint">No stored anchors (supply anchors with Edit and certify).</p>;
  }
  return (
    <ul className="inbox-anchors">
      {card.anchors.map((anchor) => (
        <li key={anchor} className="inbox-anchors__item">
          <code>{anchor}</code>
        </li>
      ))}
    </ul>
  );
}

export function InboxCardView({
  card,
  busy = false,
  onCertify,
  onEdit,
  onDiscard,
}: {
  card: InboxCard;
  busy?: boolean;
  onCertify?: (card: InboxCard) => void;
  onEdit?: (card: InboxCard) => void;
  onDiscard?: (card: ProposalCard) => void;
}) {
  const proposal = card.kind !== 'page';
  const title = card.title ?? card.id;
  const missing = card.defaults.missing;
  return (
    <article
      className="candidate-card inbox-card"
      aria-label={`Inbox card ${card.id}`}
      data-kind={card.kind}
    >
      <div className="row">
        <KindChip kind={card.kind} />
        {proposal && <UnverifiedChip />}
        <StateBadge state={card.state} />
        {!proposal && <StatusChip status={card.status} />}
        <MonoChip>{card.id}</MonoChip>
      </div>

      <h3 className="inbox-card__title">{title}</h3>

      {card.text.length > 320 ? (
        <details className="inbox-card__text-block">
          <summary>Text ({card.text.length} chars)</summary>
          <p className="candidate-card__text">{card.text}</p>
        </details>
      ) : (
        <p className="candidate-card__text">{card.text}</p>
      )}

      <div className="inbox-card__meta cell-muted">
        {proposal ? (
          <>
            source <code>{card.source}</code>
            {card.sources.length > 0 && (
              <>
                {' '}
                · sources <code>{card.sources.join(', ')}</code>
              </>
            )}
            {card.domain !== null && (
              <>
                {' '}
                · domain <code>{card.domain}</code>
              </>
            )}
            {card.page_hint !== null && (
              <>
                {' '}
                · page hint <code>{card.page_hint}</code>
              </>
            )}
          </>
        ) : (
          <>
            path <code>{card.path}</code> · owner <code>{card.owner ?? 'not set'}</code>
          </>
        )}
      </div>

      {card.reasons.length > 0 && (
        <ul className="reasons">
          {card.reasons.map((reason) => (
            <li key={reason} title={reason}>
              {describeReason(reason)}
            </li>
          ))}
        </ul>
      )}

      <div className="inbox-card__grid">
        <section aria-label="Anchors">
          <p className="eyebrow eyebrow--plain">Anchors</p>
          <AnchorsBlock card={card} />
        </section>
        <section aria-label="Files">
          <p className="eyebrow eyebrow--plain">Files</p>
          {card.files.length === 0 ? (
            <p className="field__hint">No files.</p>
          ) : (
            <ul className="inbox-files">
              {card.files.map((file) => (
                <li key={file}>
                  <code>{file}</code>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section aria-label="Diff">
        <p className="eyebrow eyebrow--plain">Diff</p>
        {card.diff.length === 0 ? (
          <p className="field__hint">
            {proposal ? 'No file diff for proposals.' : 'No file diff for this page.'}
          </p>
        ) : (
          <div className="stack stack--tight">
            {card.diff.map((view) => (
              <DiffEntry key={view.path} view={view} />
            ))}
          </div>
        )}
      </section>

      {!card.defaults.ready && (
        <div className="callout callout--warning" aria-label="One-click Certify unavailable">
          <p className="eyebrow">One-click Certify unavailable</p>
          <ul className="reasons">
            {missing.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
          <p className="field__hint">Use Edit and certify to supply the missing fields.</p>
        </div>
      )}

      <div className="actions-bar">
        <button
          type="button"
          className="btn btn--primary"
          disabled={busy || !card.defaults.ready}
          title={
            card.defaults.ready
              ? 'Certify with the resolved defaults.'
              : `One-click Certify is unavailable: ${missing.join('; ')}`
          }
          onClick={() => onCertify?.(card)}
        >
          {busy ? 'Certifying...' : 'Certify'}
        </button>
        <button type="button" className="btn" disabled={busy} onClick={() => onEdit?.(card)}>
          Edit and certify
        </button>
        {proposal && (
          <button
            type="button"
            className="btn btn--danger"
            disabled={busy}
            onClick={() => onDiscard?.(card as ProposalCard)}
          >
            Discard
          </button>
        )}
      </div>
    </article>
  );
}
