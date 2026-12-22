import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { OntoClientContext, type OntoClient } from './client';
import { Header } from './components/Header';
import { LoadingState } from './components/LoadingState';
import { ThemeToggle } from './components/ThemeToggle';
import { createTauriBridge, type OntoBridge, type PingResult, type SettingsUpdate } from './lib/bridge';
import {
  isInboxPayload,
  isReviewPayload,
  type InboxPayload,
  type ReviewPayload,
} from './lib/envelopes';
import { basename } from './lib/format';
import { mapBridgeResult, type CallOutcome, type OntoMethod } from './lib/results';
import { parseRoute, routeHref, routeTitle, type Route } from './routes';
import { BriefScreen } from './views/Brief';
import { DashboardScreen } from './views/Dashboard';
import { GraphScreen } from './views/Graph';
import { InboxScreen } from './views/Inbox';
import { PageDetailScreen } from './views/PageDetail';
import { PagesScreen } from './views/Pages';
import { ReviewScreen } from './views/Review';
import { SearchScreen } from './views/Search';
import { SetupPanel, SetupScreen } from './views/Setup';

function readHash(): string {
  return window.location.hash.length > 0 ? window.location.hash : '#/';
}

export default function App() {
  const bridge = useMemo<OntoBridge>(() => createTauriBridge(), []);
  const [route, setRoute] = useState<Route>(() => parseRoute(readHash()));
  const [ping, setPing] = useState<PingResult | null>(null);
  const [booted, setBooted] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [reviewOutcome, setReviewOutcome] = useState<CallOutcome | null>(null);
  const [reviewLoading, setReviewLoading] = useState(false);
  const [inboxOutcome, setInboxOutcome] = useState<CallOutcome | null>(null);
  const [inboxLoading, setInboxLoading] = useState(false);

  useEffect(() => {
    const onHash = () => setRoute(parseRoute(readHash()));
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  useEffect(() => {
    let cancelled = false;
    bridge.ping().then((result) => {
      if (cancelled) return;
      setPing(result);
      setBooted(true);
    });
    return () => {
      cancelled = true;
    };
  }, [bridge]);

  const ready = ping !== null && ping.ok && ping.repo !== null;
  const repo = ready && ping !== null && ping.repo !== null ? ping.repo : '';
  const cliLabel =
    ping !== null && ping.ok
      ? `${ping.version ?? 'onto'} · ${ping.source ?? 'cli'}`
      : null;

  const call = useCallback(
    async (method: OntoMethod, params: Record<string, unknown> = {}): Promise<CallOutcome> => {
      const result = await bridge.call(method, params, repo);
      return mapBridgeResult(result);
    },
    [bridge, repo],
  );

  const refresh = useCallback(() => setRefreshKey((value) => value + 1), []);

  // Fetch the single inbox envelope and the review dashboard on repository/refresh changes.
  useEffect(() => {
    if (!ready) {
      setReviewOutcome(null);
      setInboxOutcome(null);
      return;
    }
    let cancelled = false;
    setReviewLoading(true);
    setInboxLoading(true);
    bridge.call('review', {}, repo).then((result) => {
      if (cancelled) return;
      setReviewOutcome(mapBridgeResult(result));
      setReviewLoading(false);
    });
    bridge.call('inbox', {}, repo).then((result) => {
      if (cancelled) return;
      setInboxOutcome(mapBridgeResult(result));
      setInboxLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [bridge, ready, repo, refreshKey]);

  // Document title and focus on the view h1 on every route change.
  useEffect(() => {
    if (typeof document === 'undefined') return;
    const repoName = ready && repo.length > 0 ? ` · ${basename(repo)}` : '';
    document.title = `${routeTitle(route)}${repoName} · ontopunk`;
    const heading = document.querySelector<HTMLElement>('#main-content h1');
    if (heading) {
      heading.setAttribute('tabindex', '-1');
      heading.focus({ preventScroll: true });
    }
  }, [route, ready, repo]);

  const navigate = useCallback((next: Route) => {
    window.location.hash = routeHref(next);
    setRoute(next);
  }, []);

  const openPage = useCallback((pageId: string) => {
    window.location.hash = routeHref({ name: 'page', pageId });
  }, []);

  const saveSettings = useCallback(
    async (update: SettingsUpdate): Promise<PingResult> => {
      const wasReady = ready;
      const result = await bridge.ping(update);
      setPing(result);
      if (result.ok && result.repo !== null && !wasReady) {
        window.location.hash = routeHref({ name: 'inbox' });
      }
      return result;
    },
    [bridge, ready],
  );

  const review: ReviewPayload | null =
    reviewOutcome !== null &&
    reviewOutcome.kind === 'ok' &&
    isReviewPayload(reviewOutcome.payload)
      ? reviewOutcome.payload
      : null;
  const inbox: InboxPayload | null =
    inboxOutcome !== null &&
    inboxOutcome.kind === 'ok' &&
    isInboxPayload(inboxOutcome.payload)
      ? inboxOutcome.payload
      : null;

  const client = useMemo<OntoClient>(
    () => ({
      repo,
      cliLabel,
      bridge,
      inbox,
      inboxOutcome,
      inboxLoading,
      review,
      reviewOutcome,
      reviewLoading,
      ping,
      call,
      saveSettings,
      refresh,
      refreshKey,
      navigate,
      openPage,
    }),
    [
      repo,
      cliLabel,
      bridge,
      inbox,
      inboxOutcome,
      inboxLoading,
      review,
      reviewOutcome,
      reviewLoading,
      ping,
      call,
      saveSettings,
      refresh,
      refreshKey,
      navigate,
      openPage,
    ],
  );

  if (!booted) {
    return (
      <div className="app-shell">
        <main className="app-main" id="main-content">
          <p className="eyebrow">Starting</p>
          <LoadingState label="Probing onto CLI..." />
        </main>
      </div>
    );
  }

  if (!ready) {
    return (
      <div className="setup-gate">
        <a className="skip-link" href="#main-content">
          Skip to content
        </a>
        <header className="setup-gate__banner">
          <div className="app-brand">
            <span className="app-brand__mark" aria-hidden="true">
              O
            </span>
            <span className="app-brand__name">ontopunk</span>
          </div>
          <span className="cli-badge">Setup · no repository connected yet</span>
          <div className="app-actions">
            <ThemeToggle />
          </div>
        </header>
        <main className="app-main" id="main-content" tabIndex={-1}>
          <SetupPanel ping={ping} onSave={saveSettings} />
        </main>
      </div>
    );
  }

  let content: ReactNode;
  switch (route.name) {
    case 'inbox':
      content = <InboxScreen />;
      break;
    case 'dashboard':
      content = <DashboardScreen />;
      break;
    case 'pages':
      content = <PagesScreen initialDomain={route.domain} initialState={route.state} />;
      break;
    case 'page':
      content = <PageDetailScreen pageId={route.pageId} />;
      break;
    case 'review':
      content = <ReviewScreen />;
      break;
    case 'brief':
      content = <BriefScreen />;
      break;
    case 'search':
      content = <SearchScreen initialQuery={route.query} />;
      break;
    case 'graph':
      content = <GraphScreen />;
      break;
    case 'setup':
      content = <SetupScreen />;
      break;
  }

  return (
    <OntoClientContext.Provider value={client}>
      <div className="app-shell">
        <a className="skip-link" href="#main-content">
          Skip to content
        </a>
        <Header
          repo={repo}
          review={review}
          inbox={inbox}
          cliLabel={cliLabel}
          activeRoute={route}
          onRefresh={refresh}
          busy={reviewLoading || inboxLoading}
        />
        <main className="app-main" id="main-content" tabIndex={-1}>
          {content}
        </main>
      </div>
    </OntoClientContext.Provider>
  );
}
