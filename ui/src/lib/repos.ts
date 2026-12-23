// Repository selector helpers: ordering, state labels and path comparison.

import type { RepoEntry, RepoState } from './envelopes';

const WINDOWS_DRIVE_PATH = /^[A-Za-z]:[\\/]/;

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
    return a.toLowerCase() === b.toLowerCase();
  }
  return false;
}
