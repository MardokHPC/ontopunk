import { useEffect, useRef } from 'react';
import type { InboxPayload, ReposPayload, ReviewPayload } from '../lib/envelopes';
import { basename } from '../lib/format';
import { sortRepoEntries } from '../lib/repos';
import { NAV_ROUTES, routeHref, type Route } from '../routes';
import { RepoList } from './RepoList';
import { ThemeToggle } from './ThemeToggle';

function ReadoutItem({
  label,
  value,
  tone,
}: {
  label: string;
  value: number;
  tone?: 'review' | 'stale';
}) {
  const classes = ['readout__item'];
  if (value === 0) classes.push('is-zero');
  if (value > 0 && tone !== undefined) classes.push(tone === 'review' ? 'is-review' : 'is-stale');
  return (
    <span className={classes.join(' ')}>
      <span className="readout__label">{label}</span>
      <span className="readout__value">{value}</span>
    </span>
  );
}

// Two-band header: brand/repo/memory readout/actions plus the tab strip.
export function Header({
  repo,
  review,
  inbox,
  cliLabel,
  activeRoute,
  onRefresh,
  busy = false,
  repos,
  reposLoading,
  reposError,
  switchError,
  onSwitchRepo,
  onReloadRepos,
}: {
  repo: string | null;
  review: ReviewPayload | null;
  inbox: InboxPayload | null;
  cliLabel: string | null;
  activeRoute: Route;
  onRefresh: () => void;
  busy?: boolean;
  repos: ReposPayload | null;
  reposLoading: boolean;
  reposError: string | null;
  switchError: string | null;
  onSwitchRepo: (path: string) => void;
  onReloadRepos: () => void;
}) {
  const isActive = (item: Route): boolean =>
    item.name === activeRoute.name || (item.name === 'pages' && activeRoute.name === 'page');
  // The inbox is the landing route; the dashboard stays reachable at #/dashboard.
  const navRoutes = NAV_ROUTES;
  const entries = repos === null ? [] : sortRepoEntries(repos.repos);
  const detailsRef = useRef<HTMLDetailsElement>(null);

  useEffect(() => {
    if (switchError !== null) {
      detailsRef.current?.setAttribute('open', '');
    }
  }, [switchError]);

  useEffect(() => {
    const details = detailsRef.current;
    if (details === null) return;
    const closeOnOutside = (event: PointerEvent) => {
      if (!details.open) return;
      const target = event.target as Node | null;
      if (target === null || !details.contains(target)) {
        details.removeAttribute('open');
      }
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && details.open) {
        details.removeAttribute('open');
      }
    };
    document.addEventListener('pointerdown', closeOnOutside);
    document.addEventListener('keydown', closeOnEscape);
    return () => {
      document.removeEventListener('pointerdown', closeOnOutside);
      document.removeEventListener('keydown', closeOnEscape);
    };
  }, []);

  return (
    <header className="app-header">
      <div className="app-header__band">
        <div className="app-brand">
          <span className="app-brand__mark" aria-hidden="true">
            O
          </span>
          <span className="app-brand__name">ontopunk</span>
        </div>
        <details className="repo-switcher" ref={detailsRef}>
          <summary className="app-repo__name" title="Switch repository">
            {repo === null ? 'No repository open' : basename(repo)}
          </summary>
          {repo !== null && (
            <span className="app-repo__path" title={repo}>
              {repo}
            </span>
          )}
          <div
            className="repo-switcher__menu"
            onClick={(event) => {
              const target = event.target as Element | null;
              if (
                target !== null &&
                target.closest('.repo-list__item, .repo-switcher__setup-link') !== null
              ) {
                detailsRef.current?.removeAttribute('open');
              }
            }}
          >
            <p className="repo-switcher__title">Installed repositories</p>
            {reposLoading && repos === null && (
              <p className="repo-switcher__note" role="status">
                Loading repositories...
              </p>
            )}
            {reposError !== null && (
              <p className="repo-switcher__error" role="alert">
                {reposError}
              </p>
            )}
            {switchError !== null && (
              <p className="repo-switcher__error" role="alert">
                {switchError}
              </p>
            )}
            {entries.length > 0 && (
              <RepoList
                repos={entries}
                current={repo}
                onPick={onSwitchRepo}
                busy={reposLoading}
              />
            )}
            {repos !== null && entries.length === 0 && (
              <p className="repo-switcher__note">
                No repositories registered yet. Run onto init in a repository.
              </p>
            )}
            {repos !== null && repos.warning !== null && (
              <p className="repo-switcher__warning">{repos.warning}</p>
            )}
            <div className="repo-switcher__actions">
              <button
                type="button"
                className="btn btn--small"
                onClick={onReloadRepos}
                disabled={reposLoading}
              >
                Refresh list
              </button>
              <a
                className="btn btn--small repo-switcher__setup-link"
                href={routeHref({ name: 'setup' })}
              >
                Open another folder…
              </a>
            </div>
          </div>
        </details>
        <div className="readout" data-testid="memory-state" aria-label="Memory state">
          {review === null && inbox === null ? (
            <span className="readout__unavailable">Memory state unavailable</span>
          ) : (
            <>
              {inbox !== null && (
                <ReadoutItem
                  label="to certify"
                  value={inbox.counts.total}
                  tone="review"
                />
              )}
              {review !== null && (
                <>
                  <ReadoutItem label="pages" value={review.counts.pages} />
                  <ReadoutItem label="fresh" value={review.counts.fresh} />
                  <ReadoutItem
                    label="needs-review"
                    value={review.counts.needs_review}
                    tone="review"
                  />
                  <ReadoutItem label="stale" value={review.counts.stale} tone="stale" />
                  <ReadoutItem label="draft" value={review.counts.draft} />
                </>
              )}
            </>
          )}
        </div>
        <div className="app-actions">
          {cliLabel !== null && <span className="cli-badge">{cliLabel}</span>}
          <ThemeToggle />
          <button type="button" className="btn btn--small" onClick={onRefresh} disabled={busy}>
            {busy ? 'Refreshing...' : 'Refresh'}
          </button>
          <a className="btn btn--small" href={routeHref({ name: 'setup' })}>
            Repository &amp; CLI
          </a>
        </div>
      </div>
      <div className="app-header__band app-header__band--tabs">
        <nav className="app-nav" aria-label="Views">
          {navRoutes.map((item) => (
            <a
              key={item.route.name}
              className="app-nav__link"
              href={routeHref(item.route)}
              aria-current={isActive(item.route) ? 'page' : undefined}
            >
              {item.label}
            </a>
          ))}
        </nav>
      </div>
    </header>
  );
}
