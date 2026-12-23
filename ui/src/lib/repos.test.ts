import { describe, expect, it } from 'vitest';
import type { RepoEntry } from './envelopes';
import { isOpenableRepo, repoStateLabel, sameRepoPath, sortRepoEntries } from './repos';

function entry(name: string, state: RepoEntry['state'], path = `/srv/${name}`): RepoEntry {
  return { path, name, state };
}

function winPath(drive: string, ...parts: string[]): string {
  return `${drive}:\\${parts.join('\\')}`;
}

describe('sortRepoEntries', () => {
  it('lists ready repositories first, then by lowercase name and path', () => {
    const input = [
      entry('zeta', 'missing'),
      entry('Beta', 'ready', '/srv/b'),
      entry('alpha', 'ready', '/srv/z'),
      entry('alpha', 'ready', '/srv/a'),
      entry('Alpha', 'uninitialized', '/srv/u'),
    ];
    const snapshot = [...input];
    const sorted = sortRepoEntries(input);
    expect(input).toEqual(snapshot);
    expect(sorted.map((item) => item.path)).toEqual([
      '/srv/a',
      '/srv/z',
      '/srv/b',
      '/srv/u',
      '/srv/zeta',
    ]);
  });
});

describe('repository state helpers', () => {
  it('labels the three states and only opens ready repositories', () => {
    expect(repoStateLabel('ready')).toBe('Ready');
    expect(repoStateLabel('missing')).toBe('Folder missing');
    expect(repoStateLabel('uninitialized')).toBe('No memory/ (run onto init)');
    expect(isOpenableRepo(entry('a', 'ready'))).toBe(true);
    expect(isOpenableRepo(entry('a', 'missing'))).toBe(false);
    expect(isOpenableRepo(entry('a', 'uninitialized'))).toBe(false);
  });

  it('compares paths exactly except Windows drive paths case-insensitively', () => {
    expect(sameRepoPath('/srv/Repo', '/srv/Repo')).toBe(true);
    expect(sameRepoPath('/srv/Repo', '/srv/repo')).toBe(false);
    const upper = winPath('C', 'Work', 'Repo');
    const lower = winPath('c', 'work', 'repo');
    expect(sameRepoPath(upper, lower)).toBe(true);
    expect(sameRepoPath(upper, winPath('D', 'Work', 'Repo'))).toBe(false);
    expect(sameRepoPath(upper, winPath('c', 'work', 'Other'))).toBe(false);
    expect(sameRepoPath(winPath('C', 'Work', 'Repo'), '/srv/work/repo')).toBe(false);
    expect(sameRepoPath('C' + ':/Work/Repo', 'c' + ':/work/repo')).toBe(true);
    expect(sameRepoPath('c' + ':/work/repo', '/srv/work')).toBe(false);
  });
});
