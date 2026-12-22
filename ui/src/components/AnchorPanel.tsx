import type { PageAnchor } from '../lib/envelopes';
import { describeReason } from '../lib/format';
import { EmptyState } from './EmptyState';
import { StateBadge } from './StateBadge';

export function DiffLines({ text }: { text: string }) {
  return (
    <pre className="diff-view">
      {text.split('\n').map((line, index) => {
        let kind = 'diff-line';
        if (line.startsWith('@@')) kind = 'diff-line diff-line--hunk';
        else if (line.startsWith('+') && !line.startsWith('+++')) kind = 'diff-line diff-line--add';
        else if (line.startsWith('-') && !line.startsWith('---')) kind = 'diff-line diff-line--del';
        return (
          <span key={`${index}-${line.slice(0, 12)}`} className={kind}>
            {line}
            {index < text.split('\n').length - 1 ? '\n' : ''}
          </span>
        );
      })}
    </pre>
  );
}

function AnchorView({ anchor }: { anchor: PageAnchor }) {
  const view = anchor.anchor_view;
  if (view.kind === 'diff' && view.text !== null) {
    return (
      <div>
        <p className="terminal__title">Git view · diff HEAD -- {anchor.path}</p>
        <DiffLines text={view.text} />
      </div>
    );
  }
  if (view.kind === 'commit' && view.text !== null) {
    return (
      <div>
        <p className="terminal__title">Last commit · {anchor.path}</p>
        <code>{view.text}</code>
      </div>
    );
  }
  return (
    <p className="field__hint">No working diff and no commit found for {anchor.path}.</p>
  );
}

// Anchor panel: one card per anchor with a state bar, reasons and git view/last commit.
export function AnchorPanel({ anchors }: { anchors: PageAnchor[]; pagePath?: string }) {
  if (anchors.length === 0) {
    return (
      <EmptyState title="No anchors on this page">
        Draft pages may omit anchors; a certified page requires at least one anchor.
      </EmptyState>
    );
  }
  return (
    <div className="stack stack--tight">
      {anchors.map((anchor) => (
        <article key={anchor.anchor} className="anchor-card" data-state={anchor.state}>
          <div className="anchor-card__head">
            <code
              className={
                anchor.state === 'missing'
                  ? 'anchor-card__path anchor-card__missing-path'
                  : 'anchor-card__path'
              }
            >
              {anchor.anchor}
            </code>
            <StateBadge state={anchor.state} />
            {!anchor.exists && <span className="field__hint">file not in working tree</span>}
          </div>
          {anchor.reasons.length > 0 && (
            <ul className="reasons">
              {anchor.reasons.map((reason) => (
                <li key={reason} title={reason}>
                  {describeReason(reason)}
                </li>
              ))}
            </ul>
          )}
          <AnchorView anchor={anchor} />
        </article>
      ))}
    </div>
  );
}
