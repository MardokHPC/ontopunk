// React client context: bridge, open repository, refresh and review outcome.

import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { OntoBridge, PingResult, SettingsUpdate } from './lib/bridge';
import type { InboxPayload, ReposPayload, ReviewPayload } from './lib/envelopes';
import type { CallOutcome, OntoMethod } from './lib/results';
import type { Route } from './routes';

export interface OntoClient {
  repo: string;
  cliLabel: string | null;
  bridge: OntoBridge;
  repos: ReposPayload | null;
  reposOutcome: CallOutcome | null;
  reposLoading: boolean;
  reposError: string | null;
  inbox: InboxPayload | null;
  inboxOutcome: CallOutcome | null;
  inboxLoading: boolean;
  review: ReviewPayload | null;
  reviewOutcome: CallOutcome | null;
  reviewLoading: boolean;
  ping: PingResult | null;
  reloadRepos: () => void;
  openRepo: (path: string) => Promise<PingResult>;
  call: (method: OntoMethod, params?: Record<string, unknown>) => Promise<CallOutcome>;
  saveSettings: (update: SettingsUpdate) => Promise<PingResult>;
  refresh: () => void;
  refreshKey: number;
  navigate: (route: Route) => void;
  openPage: (pageId: string) => void;
}

export const OntoClientContext = createContext<OntoClient | null>(null);

export function useClient(): OntoClient {
  const client = useContext(OntoClientContext);
  if (client === null) {
    throw new Error('OntoClientContext is not available');
  }
  return client;
}

export interface OutcomeState {
  outcome: CallOutcome | null;
  loading: boolean;
  reload: () => void;
}

// Runs one bridge call and maps its result; reloads on refresh or deps change.
export function useOutcome(
  loader: () => Promise<CallOutcome>,
  deps: readonly unknown[],
): OutcomeState {
  const [outcome, setOutcome] = useState<CallOutcome | null>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    loader()
      .then((result) => {
        if (cancelled) return;
        setOutcome(result);
        setLoading(false);
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        const text = error instanceof Error ? error.message : String(error);
        setOutcome({
          kind: 'blocked',
          title: 'Unexpected error',
          message: text,
          stderr: '',
          hint: null,
          exitCode: null,
        });
        setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // The caller passes explicit deps; tick forces a reload of the same loader.
  }, [...deps, tick]);

  const reload = useCallback(() => setTick((value) => value + 1), []);
  return { outcome, loading, reload };
}
