import type { BadgeState } from '../lib/format';
import { stateMeta } from '../lib/format';
import { StateShape } from './StateShape';

// State badge: SVG shape plus text, never colour alone.
export function StateBadge({
  state,
  label,
  className,
}: {
  state: BadgeState;
  label?: string;
  className?: string;
}) {
  const meta = stateMeta(state);
  return (
    <span
      className={['state-badge', className].filter(Boolean).join(' ')}
      data-state={state}
      data-tone={meta.tone}
      title={meta.description}
    >
      <StateShape shape={meta.shape} />
      <span className="state-badge__label">{label ?? meta.label}</span>
    </span>
  );
}

// Page status chip from the raw header value: certified | draft | other.
export function StatusChip({ status }: { status: string | null }) {
  if (status === 'certified') {
    return (
      <span className="chip chip--certified">
        <StateShape shape="check" />
        Certified
      </span>
    );
  }
  if (status === 'draft') {
    return (
      <span className="chip chip--draft">
        <StateShape shape="square" />
        Draft
      </span>
    );
  }
  return <span className="chip">{status ?? 'not set'}</span>;
}

export function UnverifiedChip({ label = 'Unverified candidate' }: { label?: string }) {
  return (
    <span className="chip chip--unverified">
      <StateShape shape="hollow-diamond" />
      {label}
    </span>
  );
}

export function MissingChip({ label = 'Missing' }: { label?: string }) {
  return (
    <span className="chip chip--missing">
      <StateShape shape="cross" />
      {label}
    </span>
  );
}

export function KindChip({ kind }: { kind: string }) {
  const label = kind === 'page' ? 'Page' : kind === 'candidate' ? 'Candidate' : kind === 'note' ? 'Note' : kind === 'snippet' ? 'Snippet' : kind;
  return <span className="chip">{label}</span>;
}

export function MonoChip({ children }: { children: string }) {
  return <span className="chip chip--mono">{children}</span>;
}
