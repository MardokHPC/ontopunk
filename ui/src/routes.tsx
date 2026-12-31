// Minimal pure hash router: no external dependency.

import type { StateName } from './lib/envelopes';
import { ALL_STATES } from './lib/format';
import { isValidName, isValidPageId } from './lib/forms';

export type Route =
  | { name: 'inbox' }
  | { name: 'dashboard' }
  | { name: 'pages'; domain?: string; state?: StateName }
  | { name: 'page'; pageId: string }
  | { name: 'review' }
  | { name: 'brief' }
  | { name: 'search'; query?: string }
  | { name: 'graph' }
  | { name: 'knowledge' }
  | { name: 'knowledge-map' }
  | { name: 'setup' };

export const NAV_ROUTES: Array<{ route: Route; label: string }> = [
  { route: { name: 'knowledge-map' }, label: 'Knowledge map' },
  { route: { name: 'knowledge' }, label: 'Knowledge' },
  { route: { name: 'inbox' }, label: 'Inbox' },
  { route: { name: 'pages' }, label: 'Pages & domains' },
  { route: { name: 'review' }, label: 'Review queue' },
  { route: { name: 'brief' }, label: 'Brief' },
  { route: { name: 'search' }, label: 'Search' },
  { route: { name: 'graph' }, label: 'Memory map' },
];

function withQuery(path: string, params: Array<[string, string | undefined]>): string {
  const search = new URLSearchParams();
  for (const [key, value] of params) {
    if (value !== undefined && value.length > 0) search.set(key, value);
  }
  const query = search.toString();
  return query.length > 0 ? `${path}?${query}` : path;
}

export function routeHref(route: Route): string {
  switch (route.name) {
    case 'inbox':
      return '#/';
    case 'dashboard':
      return '#/dashboard';
    case 'pages':
      return withQuery('#/pages', [
        ['domain', route.domain],
        ['state', route.state],
      ]);
    case 'page':
      return `#/page/${route.pageId}`;
    case 'review':
      return '#/review';
    case 'brief':
      return '#/brief';
    case 'search':
      return withQuery('#/search', [['q', route.query]]);
    case 'graph':
      return '#/graph';
    case 'knowledge':
      return '#/knowledge';
    case 'knowledge-map':
      return '#/knowledge-map';
    case 'setup':
      return '#/setup';
  }
}

function safeDecode(value: string): string {
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
}

export function parseRoute(hash: string): Route {
  const raw = hash.startsWith('#') ? hash.slice(1) : hash;
  const [pathPart, queryPart = ''] = raw.split('?', 2);
  const path = pathPart.startsWith('/') ? pathPart.slice(1) : pathPart;
  const segments = path.split('/').filter((segment) => segment.length > 0).map(safeDecode);
  const params = new URLSearchParams(queryPart);

  if (segments.length === 0) return { name: 'inbox' };
  switch (segments[0]) {
    case 'inbox':
      return { name: 'inbox' };
    case 'dashboard':
      return { name: 'dashboard' };
    case 'pages': {
      const domain = params.get('domain') ?? undefined;
      const state = params.get('state') ?? undefined;
      return {
        name: 'pages',
        domain: domain !== undefined && isValidName(domain) ? domain : undefined,
        state: state !== undefined && (ALL_STATES as readonly string[]).includes(state)
          ? (state as StateName)
          : undefined,
      };
    }
    case 'page': {
      if (segments.length === 3) {
        const pageId = `${segments[1]}/${segments[2]}`;
        if (isValidPageId(pageId)) return { name: 'page', pageId };
      }
      return { name: 'inbox' };
    }
    case 'review':
      return { name: 'review' };
    case 'brief':
      return { name: 'brief' };
    case 'search': {
      const query = params.get('q') ?? undefined;
      return { name: 'search', query: query !== undefined && query.length > 0 ? query : undefined };
    }
    case 'graph':
      return { name: 'graph' };
    case 'knowledge':
      return { name: 'knowledge' };
    case 'knowledge-map':
      return { name: 'knowledge-map' };
    case 'setup':
      return { name: 'setup' };
    default:
      return { name: 'inbox' };
  }
}

export function routeTitle(route: Route): string {
  switch (route.name) {
    case 'inbox':
      return 'Inbox';
    case 'dashboard':
      return 'Dashboard';
    case 'pages':
      return 'Pages & domains';
    case 'page':
      return `Page ${route.pageId}`;
    case 'review':
      return 'Review queue';
    case 'brief':
      return 'Brief builder';
    case 'search':
      return 'Search';
    case 'graph':
      return 'Memory map';
    case 'knowledge':
      return 'Knowledge';
    case 'knowledge-map':
      return 'Knowledge map';
    case 'setup':
      return 'Setup';
  }
}
