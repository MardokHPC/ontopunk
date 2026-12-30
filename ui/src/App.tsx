import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { OntoClientContext, type OntoClient } from './client';
import { Header } from './components/Header';
import { LoadingState } from './components/LoadingState';
import { ThemeToggle } from './components/ThemeToggle';
import { createTauriBridge, type OntoBridge, type PingResult, type SettingsUpdate } from './lib/bridge';
import {
  isInboxPayload,
  isReposPayload,
  isReviewPayload,
  type InboxPayload,
  type ReposPayload,
  type ReviewPayload,
} from './lib/envelopes';
import { basename } from './lib/format';
import { planRepoOpen } from './lib/repos';
import { firstLine, mapBridgeResult, type CallOutcome, type OntoMethod } from './lib/results';
import { parseRoute, routeHref, routeTitle, type Route } from './routes';
import { BriefScreen } from './views/Brief';
import { DashboardScreen } from './views/Dashboard';
import { GraphScreen } from './views/Graph';
import { InboxScreen } from './views/Inbox';
import { KnowledgeMapScreen } from './views/KnowledgeMap';
import { KnowledgeScreen } from './views/Knowledge';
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
  const [reposOutcome, setReposOutcome] = useState<CallOutcome | null>(null);
  const [reposLoading, setReposLoading] = useState(false);
  const [switchError, setSwitchError] = useState<string | null>(null);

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
  const cliOk = ping !== null && ping.ok;
  const cliLabel =
    ping !== null && ping.ok
      ? `${ping.version ?? 'onto'} · ${ping.source ?? 'cli'}`
      : null;

  // Fetch the installed-repositories list once the CLI answers (repo-less call).
  useEffect(() => {
    if (!cliOk) {
      setReposOutcome(null);
      setReposLoading(false);
      return;
    }
    let cancelled = false;
    setReposLoading(true);
    bridge.call('repos', {}, '').then((result) => {
      if (cancelled) return;
      setReposOutcome(mapBridgeResult(result));
      setReposLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [bridge, cliOk, refreshKey]);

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
      if (result.ok) {
        setSwitchError(null);
      }
      if (result.ok && result.repo !== null && !wasReady) {
        window.location.hash = routeHref({ name: 'inbox' });
      }
      return result;
    },
    [bridge, ready],
  );

  const openRepo = useCallback(
    async (path: string): Promise<PingResult> => {
      setSwitchError(null);
      const result = await bridge.ping({ repo: path });
      const plan = planRepoOpen(result);
      if (plan.ok && plan.route !== null && plan.hash !== null) {
        setPing(result);
        window.location.hash = plan.hash;
        setRoute(plan.route);
        setRefreshKey((value) => value + 1);
      } else {
        setSwitchError(plan.error ?? 'Could not open repository');
      }
      return result;
    },
    [bridge],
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
  const repos: ReposPayload | null =
    reposOutcome !== null &&
    reposOutcome.kind === 'ok' &&
    isReposPayload(reposOutcome.payload)
      ? reposOutcome.payload
      : null;
  let reposError: string | null = null;
  if (reposOutcome !== null && reposOutcome.kind !== 'ok') {
    if (reposOutcome.kind === 'blocked') {
      reposError = firstLine(reposOutcome.message) ?? reposOutcome.title;
    } else {
      reposError = firstLine(reposOutcome.message) ?? reposOutcome.message;
    }
  }

  const client = useMemo<OntoClient>(
    () => ({
      repo,
      cliLabel,
      bridge,
      repos,
      reposOutcome,
      reposLoading,
      reposError,
      inbox,
      inboxOutcome,
      inboxLoading,
      review,
      reviewOutcome,
      reviewLoading,
      ping,
      reloadRepos: refresh,
      openRepo,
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
      repos,
      reposOutcome,
      reposLoading,
      reposError,
      inbox,
      inboxOutcome,
      inboxLoading,
      review,
      reviewOutcome,
      reviewLoading,
      ping,
      openRepo,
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
          <SetupPanel
            ping={ping}
            onSave={saveSettings}
            repos={repos}
            reposLoading={reposLoading}
            reposError={reposError}
            currentRepo={ping?.repo ?? null}
            onOpenRepo={openRepo}
            onReloadRepos={refresh}
          />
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
    case 'knowledge':
      content = <KnowledgeScreen />;
      break;
    case 'knowledge-map':
      content = <KnowledgeMapScreen />;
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
          repos={repos}
          reposLoading={reposLoading}
          reposError={reposError}
          switchError={switchError}
          onSwitchRepo={openRepo}
          onReloadRepos={refresh}
        />
        <main
          className={
            route.name === 'knowledge-map' ? 'app-main app-main--knowledge-map' : 'app-main'
          }
          id="main-content"
          tabIndex={-1}
        >
          {content}
        </main>
      </div>
    </OntoClientContext.Provider>
  );
}
