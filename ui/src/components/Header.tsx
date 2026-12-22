import type { InboxPayload, ReviewPayload } from '../lib/envelopes';
import { basename } from '../lib/format';
import { NAV_ROUTES, routeHref, type Route } from '../routes';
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
}: {
  repo: string | null;
  review: ReviewPayload | null;
  inbox: InboxPayload | null;
  cliLabel: string | null;
  activeRoute: Route;
  onRefresh: () => void;
  busy?: boolean;
}) {
  const isActive = (item: Route): boolean =>
    item.name === activeRoute.name || (item.name === 'pages' && activeRoute.name === 'page');
  // The inbox is the landing route; the dashboard stays reachable at #/dashboard.
  const navRoutes = NAV_ROUTES;
  return (
    <header className="app-header">
      <div className="app-header__band">
        <div className="app-brand">
          <span className="app-brand__mark" aria-hidden="true">
            O
          </span>
          <span className="app-brand__name">ontopunk</span>
        </div>
        <div className="app-repo">
          <span className="app-repo__name">
            {repo === null ? 'No repository open' : basename(repo)}
          </span>
          {repo !== null && (
            <span className="app-repo__path" title={repo}>
              {repo}
            </span>
          )}
        </div>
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
