import type { RepoEntry } from '../lib/envelopes';
import { isOpenableRepo, repoStateLabel, sameRepoPath } from '../lib/repos';

// Installed repositories list: ready entries open a repository, others stay disabled.
export function RepoList({
  repos,
  current,
  onPick,
  busy = false,
}: {
  repos: readonly RepoEntry[];
  current: string | null;
  onPick?: (path: string) => void;
  busy?: boolean;
}) {
  return (
    <ul className="repo-list">
      {repos.map((entry) => (
        <li key={entry.path}>
          <button
            type="button"
            className="repo-list__item"
            disabled={!isOpenableRepo(entry) || busy}
            aria-current={sameRepoPath(entry.path, current ?? '') ? 'true' : undefined}
            onClick={() => onPick?.(entry.path)}
          >
            <span className="repo-list__name">{entry.name}</span>
            <span className="repo-list__state" data-state={entry.state}>
              {repoStateLabel(entry.state)}
            </span>
            <span className="repo-list__path mono">{entry.path}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}
