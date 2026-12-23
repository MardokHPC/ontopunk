// Repository selector helpers: ordering, labels, path comparison and open decisions.

import type { Route } from '../routes';
import { routeHref } from '../routes';
import type { PingResult } from './bridge';
import type { RepoEntry, RepoState } from './envelopes';

const WINDOWS_DRIVE_PATH = /^[A-Za-z]:[\\/]/;
const OPEN_ERROR_FALLBACK = 'Could not open repository';

function normalizeWindowsPath(path: string): string {
  let normalized = path.replace(/\\/g, '/').toLowerCase();
  while (normalized.length > 3 && normalized.endsWith('/')) {
    normalized = normalized.slice(0, -1);
  }
  return normalized;
}

export function sortRepoEntries(entries: readonly RepoEntry[]): RepoEntry[] {
  return [...entries].sort((a, b) => {
    const readyA = a.state === 'ready' ? 0 : 1;
    const readyB = b.state === 'ready' ? 0 : 1;
    if (readyA !== readyB) return readyA - readyB;
    const nameA = a.name.toLowerCase();
    const nameB = b.name.toLowerCase();
    if (nameA < nameB) return -1;
    if (nameA > nameB) return 1;
    if (a.path < b.path) return -1;
    if (a.path > b.path) return 1;
    return 0;
  });
}

export function repoStateLabel(state: RepoState): string {
  if (state === 'ready') return 'Ready';
  if (state === 'missing') return 'Folder missing';
  return 'No memory/ (run onto init)';
}

export function isOpenableRepo(entry: RepoEntry): boolean {
  return entry.state === 'ready';
}

export function sameRepoPath(a: string, b: string): boolean {
  if (a === b) return true;
  if (WINDOWS_DRIVE_PATH.test(a) && WINDOWS_DRIVE_PATH.test(b)) {
    return normalizeWindowsPath(a) === normalizeWindowsPath(b);
  }
  return false;
}

export interface RepoOpenPlan {
  ok: boolean;
  repo: string | null;
  route: Route | null;
  hash: string | null;
  error: string | null;
}

export function planRepoOpen(result: PingResult): RepoOpenPlan {
  if (result.ok && result.repo !== null) {
    const route: Route = { name: 'inbox' };
    return {
      ok: true,
      repo: result.repo,
      route,
      hash: routeHref(route),
      error: null,
    };
  }
  const detail = result.stderr.trim();
  return {
    ok: false,
    repo: null,
    route: null,
    hash: null,
    error: detail.length > 0 ? detail : OPEN_ERROR_FALLBACK,
  };
}
