// Pure formatting of states, counts, reasons and text for views.

import type {
  AnchorState,
  Components,
  Counts,
  LintFinding,
  PendingCandidates,
  StateName,
} from './envelopes';
import type { ShapeName } from './shapes';

export type BadgeState = StateName | AnchorState;

export interface StateMeta {
  label: string;
  shape: ShapeName;
  tone: StateName;
  description: string;
}

// Every state has text, a 12px SVG shape and a tone: colour is never the only signal.
export const STATE_META: Record<BadgeState, StateMeta> = {
  fresh: {
    label: 'Fresh',
    shape: 'circle',
    tone: 'fresh',
    description: 'Certified and matching the current code and body hashes.',
  },
  'needs-review': {
    label: 'Needs review',
    shape: 'diamond',
    tone: 'needs-review',
    description: 'Certified, anchors resolve, but a hash changed since certification.',
  },
  stale: {
    label: 'Stale',
    shape: 'triangle',
    tone: 'stale',
    description: 'Certified, but an anchor file or symbol is missing.',
  },
  draft: {
    label: 'Draft',
    shape: 'square',
    tone: 'draft',
    description: 'Not certified; waits in the inbox under New pages until a human certifies it.',
  },
  changed: {
    label: 'Changed',
    shape: 'diamond',
    tone: 'needs-review',
    description: 'Anchor resolves but its hash differs from the certified stamp.',
  },
  missing: {
    label: 'Missing',
    shape: 'cross',
    tone: 'stale',
    description: 'Anchor path or symbol does not resolve.',
  },
};

export const ALL_STATES: readonly StateName[] = ['fresh', 'needs-review', 'stale', 'draft'];
export const ATTENTION_STATES: readonly StateName[] = ['stale', 'needs-review'];

export function stateMeta(state: BadgeState): StateMeta {
  return STATE_META[state];
}

export function stateLabel(state: BadgeState): string {
  return STATE_META[state].label;
}

export function stateShape(state: BadgeState): ShapeName {
  return STATE_META[state].shape;
}

export function stateCountKey(state: StateName): keyof Omit<Counts, 'pages'> {
  switch (state) {
    case 'fresh':
      return 'fresh';
    case 'needs-review':
      return 'needs_review';
    case 'stale':
      return 'stale';
    case 'draft':
      return 'draft';
  }
}

export function countForState(counts: Counts, state: StateName): number {
  return counts[stateCountKey(state)];
}

export function pluralize(count: number, singular: string, plural?: string): string {
  const word = count === 1 ? singular : (plural ?? `${singular}s`);
  return `${count} ${word}`;
}

export function formatCountsSummary(counts: Counts): string {
  const parts = ALL_STATES.map((state) => `${counts[stateCountKey(state)]} ${stateLabel(state).toLowerCase()}`);
  return `${pluralize(counts.pages, 'page')} (${parts.join(', ')})`;
}

export function formatMemoryState(counts: Counts | null, pending: PendingCandidates | null): string {
  if (counts === null) return 'Memory state unavailable';
  const parts = [`${pluralize(counts.pages, 'page')}`];
  for (const state of ALL_STATES) {
    parts.push(`${counts[stateCountKey(state)]} ${stateLabel(state).toLowerCase()}`);
  }
  if (pending !== null) {
    parts.push(`${pending.total} pending candidate${pending.total === 1 ? '' : 's'}`);
  }
  return parts.join(' · ');
}

export function formatPendingCandidates(pending: PendingCandidates): string {
  return `${pluralize(pending.total, 'pending candidate')} (${pending.notes} note${pending.notes === 1 ? '' : 's'}, ${pending.snippets} snippet${pending.snippets === 1 ? '' : 's'})`;
}

export function describeReason(reason: string): string {
  if (reason.startsWith('anchor-changed ')) {
    return `Anchor changed: ${reason.slice('anchor-changed '.length)}`;
  }
  if (reason.startsWith('anchor-missing ')) {
    return `Anchor file missing: ${reason.slice('anchor-missing '.length)}`;
  }
  if (reason.startsWith('symbol-missing ')) {
    return `Anchor symbol missing: ${reason.slice('symbol-missing '.length)}`;
  }
  if (reason === 'body-changed') {
    return 'Certified body changed';
  }
  if (reason.startsWith('unresolved-anchor')) {
    const rest = reason.slice('unresolved-anchor'.length).trim();
    return rest ? `Unresolved draft anchor: ${rest}` : 'Unresolved draft anchor';
  }
  return reason;
}

export function basename(path: string): string {
  const trimmed = path.replace(/[\\/]+$/, '');
  const parts = trimmed.split(/[\\/]/);
  const last = parts[parts.length - 1];
  return last && last.length > 0 ? last : path;
}

export function formatLintFinding(finding: LintFinding): string {
  return `${finding.path}:${finding.line}: ${finding.message}`;
}

export function formatTier(tier: number): string {
  if (tier === 2) return 'Certified';
  if (tier === 1) return 'Draft';
  if (tier === 0) return 'Candidate';
  return `Tier ${tier}`;
}

export function candidateKindLabel(kind: string): string {
  switch (kind) {
    case 'note':
      return 'Note';
    case 'snippet':
      return 'Snippet';
    case 'page':
      return 'Page';
    case 'candidate':
      return 'Candidate';
    default:
      return kind;
  }
}

export function formatComponents(components: Components): string {
  const labels: Array<[keyof Components, string]> = [
    ['phrase', 'phrase'],
    ['title', 'title'],
    ['body', 'body'],
    ['anchors', 'anchors'],
    ['tokens', 'tokens'],
    ['note_reference', 'note reference'],
  ];
  const parts = labels
    .filter(([key]) => components[key] !== 0)
    .map(([key, label]) => `${label} +${components[key]}`);
  return parts.length > 0 ? parts.join(', ') : 'no scoring component';
}

export function truncate(text: string, max: number): string {
  if (text.length <= max) return text;
  if (max <= 1) return text.slice(0, max);
  return `${text.slice(0, max - 1)}…`;
}

export function suggestSlug(text: string): string {
  const slug = text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 40)
    .replace(/-+$/g, '');
  return slug.length > 0 ? slug : 'page';
}

export function splitAnchors(text: string): string[] {
  return text
    .split(/[\s,]+/)
    .map((item) => item.trim())
    .filter((item) => item.length > 0);
}

export function splitList(text: string): string[] {
  return text
    .split(/[\n,]+/)
    .map((item) => item.trim())
    .filter((item) => item.length > 0);
}

export function parsePositiveInt(text: string): number | null {
  const trimmed = text.trim();
  if (!/^[0-9]+$/.test(trimmed)) return null;
  const value = Number.parseInt(trimmed, 10);
  return Number.isSafeInteger(value) && value > 0 ? value : null;
}

export function formatPendingNote(candidate: { sources: string[]; source: string }): string {
  return candidate.sources.length > 0 ? candidate.sources.join(', ') : candidate.source;
}
